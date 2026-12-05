import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { randomUUID } from "node:crypto";
import { openStore, artworks } from "./store.mjs";
import {
  token,
  session,
  newSession,
  actor,
  state,
  edit,
  identity,
  string,
  passwordRecord,
  verify,
  switchUser,
  fail,
} from "./domain.mjs";

const db = await openStore(),
  port = Number(process.env.PORT ?? 4173);
const files = new Map([
  ["/", ["index.html", "text/html"]],
  ["/build/shop.js", ["build/shop.js", "text/javascript"]],
  ["/build/shop.css", ["build/shop.css", "text/css"]],
  ...artworks.map((a) => [
    "/art/" + a + ".webp",
    ["art/" + a + ".webp", "image/webp"],
  ]),
]);
function cookie(res, t) {
  res.setHeader(
    "Set-Cookie",
    "mb_session=" + t + "; HttpOnly; SameSite=Strict; Path=/; Max-Age=2592000",
  );
}
function json(res, status, payload) {
  res.writeHead(status, { "Content-Type": "application/json; charset=utf-8" });
  res.end(JSON.stringify(payload));
}
async function body(req) {
  if (
    req.headers["x-shop-request"] !== "shop" ||
    req.headers["content-type"]?.split(";")[0] !== "application/json"
  )
    fail("Open the shop to submit this form.", 403);
  let size = 0;
  const chunks = [];
  for await (const chunk of req) {
    size += chunk.length;
    if (size > 16384) fail("Form is too large.", 413);
    chunks.push(chunk);
  }
  try {
    const v = JSON.parse(Buffer.concat(chunks));
    if (!v || typeof v !== "object" || Array.isArray(v)) throw Error();
    return v;
  } catch {
    fail("Invalid form.");
  }
}
const server = createServer(async (req, res) => {
  res.setHeader("X-Content-Type-Options", "nosniff");
  res.setHeader("Cache-Control", "no-store");
  res.setHeader(
    "Content-Security-Policy",
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
  );
  try {
    const host = req.headers.host;
    if (
      !["localhost", "127.0.0.1"].some(
        (h) =>
          host === h + ":" + server.address().port ||
          (server.address().port === 80 && host === h),
      )
    )
      fail("Open the local shop address.", 403);
    const path = new URL(req.url, "http://localhost").pathname;
    if (req.method === "GET" && files.has(path)) {
      const [file, mime] = files.get(path);
      const bytes = await readFile(
        new URL("./public/" + file, import.meta.url),
      );
      res.writeHead(200, { "Content-Type": mime });
      return res.end(bytes);
    }
    if (req.method === "GET" && path === "/favicon.ico") {
      res.writeHead(204);
      return res.end();
    }
    let t = /\bmb_session=([0-9a-f]{64})\b/.exec(req.headers.cookie || "")?.[1];
    if (req.method === "GET" && path === "/api/shop") {
      let data = await db.read();
      if (!session(data, t)) {
        t = token();
        await db.change((d) => newSession(d, t));
        cookie(res, t);
        data = await db.read();
      }
      return json(res, 200, state(data, t));
    }
    if (req.method !== "POST" || !path.startsWith("/api/"))
      fail("Page not found.", 404);
    const b = await body(req),
      action = path.slice(5);
    let result;
    if (["register", "login", "logout"].includes(action)) {
      const next = token();
      const data = await db.read();
      actor(data, t);
      let email, name, record, user;
      if (action !== "logout") {
        email = identity(b.email);
        if (action === "register") {
          name = string(b.name, "name", 80);
          record = await passwordRecord(b.password);
        } else {
          user = data.users.find((u) => u.email === email);
          if (!(await verify(user, b.password)))
            fail("Email or password is incorrect.", 401);
        }
      }
      await db.change((d) => {
        let current;
        if (action === "register") {
          if (d.users.some((u) => u.email === email))
            fail("This email is already registered.", 409);
          current = {
            id: randomUUID(),
            email,
            name,
            role: "customer",
            cart: {},
            ...record,
          };
          d.users.push(current);
        } else if (user) {
          current = d.users.find((u) => u.id === user.id);
        }
        switchUser(d, t, next, current);
      });
      t = next;
      cookie(res, t);
    } else result = await db.change((d) => edit(d, t, action, b));
    json(res, 200, { ...state(await db.read(), t), result });
  } catch (e) {
    if (!e.status) console.error(e.message);
    json(res, e.status || 500, {
      error: e.status ? e.message : "The shop could not complete this request.",
    });
  }
});
server.listen(port, "127.0.0.1", () =>
  console.log("Metro Bazaar: http://127.0.0.1:" + server.address().port),
);
for (const signal of ["SIGINT", "SIGTERM"])
  process.once(signal, () =>
    server.close(async () => {
      await db.close();
      process.exit(0);
    }),
  );
