import test, { before, after } from "node:test";
import assert from "node:assert/strict";
import { spawn, execFileSync } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { once } from "node:events";
import { createInterface } from "node:readline";

const tmp = mkdtempSync(join(tmpdir(), "metro-test-")),
  env = {
    ...process.env,
    STORE_FILE: join(tmp, "test.sqlite"),
    PORT: "0",
    MONGODB_DB: "metro_test_" + Date.now(),
  };
let proc, base, staffPass;
async function start() {
  proc = spawn(process.execPath, ["server.mjs"], {
    env,
    stdio: ["ignore", "pipe", "inherit"],
  });
  const lines = createInterface({ input: proc.stdout });
  const [line] = await once(lines, "line");
  base = line.split(" ").at(-1);
  lines.close();
}
async function stop() {
  if (proc && proc.exitCode === null) {
    const closed = once(proc, "exit");
    proc.kill();
    await closed;
  }
}
function client() {
  let cookie = "";
  return async (action = "", body) => {
    const init = { headers: { Cookie: cookie } };
    if (action) {
      init.method = "POST";
      Object.assign(init.headers, {
        "Content-Type": "application/json",
        "X-Shop-Request": "shop",
      });
      init.body = JSON.stringify(body);
    }
    const r = await fetch(base + "/api/" + (action || "shop"), init);
    if (r.headers.get("set-cookie"))
      cookie = r.headers.get("set-cookie").split(";")[0];
    return { status: r.status, data: await r.json() };
  };
}
before(async () => {
  const out = execFileSync(
    process.execPath,
    ["admin.mjs", "staff@example.test"],
    { env, encoding: "utf8" },
  );
  staffPass = out.match(/Password: (\S+)/)[1];
  await start();
});
after(async () => {
  await stop();
  rmSync(tmp, { recursive: true, force: true });
});
test("catalogue, authenticated cart, checkout, notifications and fulfilment survive restart", async () => {
  const c = client(),
    a = client(),
    other = client();
  const first = await c();
  assert.equal(first.data.products.length, 6);
  await c("cart", { id: "monsoon-lines", qty: 2 });
  await c("register", {
    name: "Demo Reader",
    email: "reader@example.test",
    password: "example1234",
  });
  assert.equal((await c()).data.cart["monsoon-lines"], 2);
  assert.equal(
    (await c("status", { id: "none", status: "Shipped" })).status,
    403,
  );
  const form = {
    address: "Demo Lane 8",
    key: "first-order",
    method: "Cash on delivery",
    total: 138000,
  };
  assert.equal((await c("checkout", { ...form, total: 1 })).status, 409);
  const [one, two] = await Promise.all([
    c("checkout", form),
    c("checkout", form),
  ]);
  assert.equal(one.status, 200);
  assert.equal(two.status, 200);
  assert.equal(one.data.result, two.data.result);
  assert.equal((await c()).data.products[0].stock, 10);
  await other();
  assert.equal((await other()).data.orders.length, 0);
  await a();
  assert.equal(
    (await a("login", { email: "staff@example.test", password: staffPass }))
      .data.user.role,
    "admin",
  );
  assert.equal(
    (await a("status", { id: one.data.result, status: "Delivered" })).status,
    409,
  );
  await a("status", { id: one.data.result, status: "Shipped" });
  await a("status", { id: one.data.result, status: "Delivered" });
  await stop();
  await start();
  const afterRestart = (await c()).data;
  assert.equal(afterRestart.orders[0].status, "Delivered");
  assert.equal(afterRestart.outbox.length, 3);
  await c("logout", {});
  assert.equal((await c()).data.user, null);
});
test("staff catalogue updates, archival and cart stock checks", async () => {
  const a = client(),
    c = client();
  await a();
  await c();
  await a("login", { email: "staff@example.test", password: staffPass });
  const p = {
    name: "Studio proof",
    description: "A small print.",
    format: "A5",
    category: "Prints",
    art: "courtyard",
    price: 22000,
    stock: 1,
  };
  const added = (await a("product", p)).data.products.find(
    (x) => x.name === p.name,
  );
  assert.ok(added);
  assert.equal((await c("cart", { id: added.id, qty: 2 })).status, 409);
  assert.equal(
    (await a("product", { ...p, id: added.id, price: 23000 })).status,
    200,
  );
  assert.equal(
    (await a("product", { id: added.id, archive: true })).status,
    200,
  );
  assert.ok(!(await c()).data.products.some((x) => x.id === added.id));
});
test("sign-in validation and account-bound saved bag", async () => {
  const c = client();
  await c();
  await c("register", {
    name: "Buyer",
    email: "buyer@example.test",
    password: "passwordtest",
  });
  await c("cart", { id: "sun-dial", qty: 3 });
  await c("logout", {});
  assert.equal(
    (
      await c("login", {
        email: "buyer@example.test",
        password: "incorrect123",
      })
    ).status,
    401,
  );
  assert.deepEqual((await c()).data.cart, {});
  assert.equal(
    (
      await c("login", {
        email: "buyer@example.test",
        password: "passwordtest",
      })
    ).data.cart["sun-dial"],
    3,
  );
});
