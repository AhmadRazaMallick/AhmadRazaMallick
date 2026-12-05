import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.*;
import java.net.*;
import java.nio.channels.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.time.*;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.concurrent.Executors;
import java.util.stream.Stream;

import static java.nio.charset.StandardCharsets.UTF_8;

/** A local telephone billing application. Run from the project directory with Java 17+. */
public class BillingServer {
    private static final List<Plan> PLANS = List.of(
        new Plan("starter", "Starter", 19900, 100, 75),
        new Plan("plus", "Plus", 34900, 300, 60),
        new Plan("max", "Max", 59900, 650, 45)
    );
    private static final int DEMO_TAX = 18;
    private final Path data;
    private final Path web = Path.of("web");

    record Plan(String code, String name, int base, int included, int rate) {
        Map<String, Object> fields() {
            return Map.of("code", code, "name", name, "base", base, "included", included, "rate", rate);
        }
    }

    record Bill(String id, String name, String phone, YearMonth month, int minutes, Plan plan, int taxPercent) {
        int additionalMinutes() { return Math.max(0, minutes - plan.included()); }
        long usage() { return (long) additionalMinutes() * plan.rate(); }
        long subtotal() { return plan.base() + usage(); }
        // All monetary values are integer paise. Round once, half up, on the tax line.
        long tax() { return (subtotal() * taxPercent + 50) / 100; }
        long total() { return subtotal() + tax(); }

        Map<String, Object> fields() {
            var result = new LinkedHashMap<String, Object>();
            result.put("id", id);
            result.put("name", name);
            result.put("phone", phone);
            result.put("month", month.toString());
            result.put("minutes", minutes);
            result.put("plan", plan.fields());
            result.put("extraMinutes", additionalMinutes());
            result.put("usage", usage());
            result.put("subtotal", subtotal());
            result.put("taxPercent", taxPercent);
            result.put("tax", tax());
            result.put("total", total());
            return result;
        }

        static Bill fromInput(Map<String, String> input) throws Problem {
            String name = input.getOrDefault("name", "").strip();
            if (name.isBlank() || name.length() > 80 || name.chars().anyMatch(Character::isISOControl))
                throw new Problem(400, "Enter a subscriber name of 1 to 80 characters.");
            String phone = input.getOrDefault("phone", "").strip();
            if (!phone.matches("[0-9]{10}")) throw new Problem(400, "Enter a 10-digit telephone number.");
            String period = input.getOrDefault("month", "");
            YearMonth month;
            try {
                if (!period.matches("[0-9]{4}-[0-9]{2}") || period.startsWith("0000"))
                    throw new DateTimeParseException("Invalid month", period, 0);
                month = YearMonth.parse(period);
            } catch (DateTimeParseException e) {
                throw new Problem(400, "Choose a valid billing month.");
            }
            String rawMinutes = input.getOrDefault("minutes", "");
            if (!rawMinutes.matches("[0-9]{1,6}") || Integer.parseInt(rawMinutes) > 100000)
                throw new Problem(400, "Enter whole call minutes between 0 and 100,000.");
            Plan plan = PLANS.stream().filter(p -> p.code().equals(input.get("plan"))).findFirst()
                .orElseThrow(() -> new Problem(400, "Choose one of the listed plans."));
            String id = UUID.nameUUIDFromBytes((phone + "/" + month).getBytes(UTF_8)).toString();
            return new Bill(id, name, phone, month, Integer.parseInt(rawMinutes), plan, DEMO_TAX);
        }

        Properties snapshot() {
            var properties = new Properties();
            properties.setProperty("name", name);
            properties.setProperty("phone", phone);
            properties.setProperty("month", month.toString());
            properties.setProperty("minutes", Integer.toString(minutes));
            properties.setProperty("planCode", plan.code());
            properties.setProperty("planName", plan.name());
            properties.setProperty("base", Integer.toString(plan.base()));
            properties.setProperty("included", Integer.toString(plan.included()));
            properties.setProperty("rate", Integer.toString(plan.rate()));
            properties.setProperty("taxPercent", Integer.toString(taxPercent));
            return properties;
        }

        static Bill read(Path file) throws IOException {
            var p = new Properties();
            try (var reader = Files.newBufferedReader(file, UTF_8)) { p.load(reader); }
            var plan = new Plan(p.getProperty("planCode"), p.getProperty("planName"),
                Integer.parseInt(p.getProperty("base")), Integer.parseInt(p.getProperty("included")),
                Integer.parseInt(p.getProperty("rate")));
            String filename = file.getFileName().toString();
            return new Bill(filename.substring(0, filename.length() - ".properties".length()),
                p.getProperty("name"), p.getProperty("phone"), YearMonth.parse(p.getProperty("month")),
                Integer.parseInt(p.getProperty("minutes")), plan, Integer.parseInt(p.getProperty("taxPercent")));
        }
    }

    static class Problem extends Exception {
        final int status;
        Problem(int status, String message) { super(message); this.status = status; }
    }

    BillingServer(Path data) { this.data = data; }

    synchronized void save(Bill bill) throws IOException, Problem {
        Path dest = data.resolve(bill.id() + ".properties");
        if (Files.exists(dest)) throw new Problem(409, "This telephone number already has a bill for that month. Open it in Saved bills.");
        Path temporary = Files.createTempFile(data, ".bill-", ".tmp");
        try {
            try (var writer = Files.newBufferedWriter(temporary, UTF_8)) {
                bill.snapshot().store(writer, "Telephone billing statement");
            }
            try {
                Files.move(temporary, dest, StandardCopyOption.ATOMIC_MOVE);
            } catch (AtomicMoveNotSupportedException e) {
                Files.move(temporary, dest);
            }
        } finally { Files.deleteIfExists(temporary); }
    }

    synchronized List<Bill> allBills() throws IOException {
        var bills = new ArrayList<Bill>();
        try (Stream<Path> files = Files.list(data)) {
            for (Path f : files.filter(p -> p.getFileName().toString().endsWith(".properties")).toList())
                bills.add(Bill.read(f));
        }
        bills.sort(Comparator.comparing(Bill::month).reversed()
            .thenComparing(Bill::name, String.CASE_INSENSITIVE_ORDER).thenComparing(Bill::id));
        return bills;
    }

    static Map<String, String> form(HttpExchange exchange) throws IOException, Problem {
        if (!"Linebook".equals(exchange.getRequestHeaders().getFirst("X-Billing-Client")))
            throw new Problem(403, "Submit the form from the billing application.");
        String type = exchange.getRequestHeaders().getFirst("Content-Type");
        if (type == null || !type.split(";", 2)[0].strip().equalsIgnoreCase("application/x-www-form-urlencoded"))
            throw new Problem(415, "Use a URL-encoded billing form.");
        byte[] body = exchange.getRequestBody().readNBytes(8193);
        if (body.length > 8192) throw new Problem(413, "The form is too large.");
        var result = new HashMap<String, String>();
        try {
            for (String pair : new String(body, UTF_8).split("&")) {
                String[] parts = pair.split("=", 2);
                if (parts.length != 2) continue;
                String key = URLDecoder.decode(parts[0], UTF_8);
                if (result.put(key, URLDecoder.decode(parts[1], UTF_8)) != null)
                    throw new Problem(400, "A form field was submitted twice.");
            }
        } catch (IllegalArgumentException e) { throw new Problem(400, "Invalid form encoding."); }
        return result;
    }

    static void requireMethod(HttpExchange exchange, String allowed) throws Problem {
        if (!exchange.getRequestMethod().equals(allowed)) {
            exchange.getResponseHeaders().set("Allow", allowed);
            throw new Problem(405, "Method not allowed.");
        }
    }

    void route(HttpExchange exchange) throws IOException, Problem {
        String host = exchange.getRequestHeaders().getFirst("Host");
        int port = exchange.getLocalAddress().getPort();
        String suffix = ":" + port;
        if (!Set.of("127.0.0.1" + suffix, "localhost" + suffix).contains(Objects.toString(host, ""))
                && !(port == 80 && ("localhost".equals(host) || "127.0.0.1".equals(host))))
            throw new Problem(403, "Open the local address printed by the server.");
        String path = exchange.getRequestURI().getPath();
        switch (path) {
            case "/", "/app.js", "/style.css" -> {
                requireMethod(exchange, "GET");
                String asset = path.equals("/") ? "index.html" : path.substring(1);
                String mime = switch (asset) {
                    case "app.js" -> "text/javascript";
                    case "style.css" -> "text/css";
                    default -> "text/html";
                };
                send(exchange, 200, mime, Files.readAllBytes(web.resolve(asset)));
            }
            case "/favicon.ico" -> { requireMethod(exchange, "GET"); exchange.sendResponseHeaders(204, -1); }
            case "/api/plans" -> {
                requireMethod(exchange, "GET");
                json(exchange, 200, Map.of("taxPercent", DEMO_TAX, "plans", PLANS.stream().map(Plan::fields).toList()));
            }
            case "/api/estimate" -> {
                requireMethod(exchange, "POST");
                json(exchange, 200, Bill.fromInput(form(exchange)).fields());
            }
            case "/api/bills" -> {
                if (exchange.getRequestMethod().equals("GET")) {
                    json(exchange, 200, allBills().stream().map(Bill::fields).toList());
                } else if (exchange.getRequestMethod().equals("POST")) {
                    Bill bill = Bill.fromInput(form(exchange));
                    save(bill);
                    exchange.getResponseHeaders().set("Location", "/api/bills/" + bill.id());
                    json(exchange, 201, bill.fields());
                } else {
                    exchange.getResponseHeaders().set("Allow", "GET, POST");
                    throw new Problem(405, "Method not allowed.");
                }
            }
            default -> {
                if (!path.matches("/api/bills/[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}"))
                    throw new Problem(404, "Page not found.");
                requireMethod(exchange, "GET");
                Path file = data.resolve(path.substring("/api/bills/".length()) + ".properties");
                if (!Files.isRegularFile(file)) throw new Problem(404, "The requested bill was not found.");
                json(exchange, 200, Bill.read(file).fields());
            }
        }
    }

    static String quote(String value) {
        var out = new StringBuilder("\"");
        for (char c : value.toCharArray()) {
            switch (c) {
                case '\\' -> out.append("\\\\");
                case '"' -> out.append("\\\"");
                default -> {
                    if (c < 32) out.append(String.format("\\u%04x", (int)c));
                    else out.append(c);
                }
            }
        }
        return out.append('"').toString();
    }

    static String encode(Object value) {
        if (value instanceof String s) return quote(s);
        if (value instanceof Number n) return n.toString();
        if (value instanceof Map<?, ?> map) {
            var parts = new StringJoiner(",", "{", "}");
            map.forEach((k, v) -> parts.add(quote(k.toString()) + ":" + encode(v)));
            return parts.toString();
        }
        if (value instanceof Collection<?> items) {
            var parts = new StringJoiner(",", "[", "]");
            items.forEach(item -> parts.add(encode(item)));
            return parts.toString();
        }
        throw new IllegalArgumentException("Unsupported JSON value");
    }

    static void send(HttpExchange x, int status, String mime, byte[] bytes) throws IOException {
        x.getResponseHeaders().set("Content-Type", mime + "; charset=utf-8");
        x.sendResponseHeaders(status, bytes.length);
        try (var out = x.getResponseBody()) { out.write(bytes); }
    }

    static void json(HttpExchange x, int status, Object value) throws IOException {
        send(x, status, "application/json", encode(value).getBytes(StandardCharsets.UTF_8));
    }

    void handle(HttpExchange x) throws IOException {
        x.getResponseHeaders().set("Cache-Control", "no-store");
        x.getResponseHeaders().set("X-Content-Type-Options", "nosniff");
        x.getResponseHeaders().set("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'");
        try {
            route(x);
        } catch (Problem e) {
            json(x, e.status, Map.of("error", e.getMessage()));
        } catch (Exception e) {
            System.err.println("Could not complete request: " + e.getClass().getSimpleName());
            if (x.getResponseCode() == -1) json(x, 500, Map.of("error", "Could not read or write billing data. Check the server terminal and data folder."));
        } finally { x.close(); }
    }

    public static void main(String[] args) throws Exception {
        if (args.length > 2) throw new IllegalArgumentException("Usage: java BillingServer.java [port] [data-directory]");
        int port = args.length > 0 ? Integer.parseInt(args[0]) : 8080;
        Path data = Path.of(args.length > 1 ? args[1] : "data");
        var app = new BillingServer(data);
        if (!Files.isRegularFile(app.web.resolve("index.html")))
            throw new IOException("Start the application from the folder containing BillingServer.java and web/.");
        Files.createDirectories(data);
        // One process owns a data directory. Its workers serialize the duplicate check and final rename.
        var channel = FileChannel.open(data.resolve(".server.lock"), StandardOpenOption.CREATE, StandardOpenOption.WRITE);
        var lock = channel.tryLock();
        if (lock == null) { channel.close(); throw new IOException("This data folder is already open in another billing server."); }
        var server = HttpServer.create(new InetSocketAddress("127.0.0.1", port), 0);
        var workers = Executors.newFixedThreadPool(4);
        server.setExecutor(workers);
        server.createContext("/", app::handle);
        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            server.stop(0);
            workers.shutdown();
            try { lock.release(); channel.close(); } catch (IOException ignored) { }
        }));
        server.start();
        System.out.println("Telephone Billing System: http://127.0.0.1:" + server.getAddress().getPort());
    }
}
