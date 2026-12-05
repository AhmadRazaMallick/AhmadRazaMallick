import {
  randomBytes,
  createHash,
  randomUUID,
  scrypt as derive,
  timingSafeEqual,
} from "node:crypto";
import { promisify } from "node:util";
import { artworks, categories } from "./store.mjs";
const scrypt = promisify(derive);
export function fail(message, status = 400) {
  throw Object.assign(new Error(message), { status });
}
export function string(v, label, max = 120) {
  if (typeof v !== "string" || !v.trim() || v.trim().length > max)
    fail("Check " + label + ".");
  return v.trim();
}
export function integer(v, min, max, label) {
  if (!Number.isSafeInteger(v) || v < min || v > max)
    fail("Check " + label + ".");
  return v;
}
export function identity(value) {
  const email = string(value, "email address", 160).toLowerCase();
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email))
    fail("Enter a valid email address.");
  return email;
}
export async function passwordRecord(
  password,
  salt = randomBytes(16).toString("hex"),
) {
  if (
    typeof password !== "string" ||
    password.length < 8 ||
    password.length > 128
  )
    fail("Use a password of 8 to 128 characters.");
  return { salt, hash: (await scrypt(password, salt, 64)).toString("hex") };
}
export async function verify(user, password) {
  const guess = await passwordRecord(password, user?.salt || "1".repeat(32));
  return (
    !!user &&
    timingSafeEqual(
      Buffer.from(guess.hash, "hex"),
      Buffer.from(user.hash, "hex"),
    )
  );
}
export const token = () => randomBytes(32).toString("hex");
const digest = (t) =>
  createHash("sha256")
    .update(t || "")
    .digest("hex");
export function session(db, t) {
  return db.sessions.find((s) => s.key === digest(t) && s.until > Date.now());
}
export function newSession(db, t, uid = null) {
  db.sessions = db.sessions.filter((s) => s.until > Date.now());
  const s = {
    key: digest(t),
    until: Date.now() + 30 * 86400000,
    uid,
    cart: {},
  };
  db.sessions.push(s);
  return s;
}
export function actor(db, t) {
  const s = session(db, t);
  if (!s) fail("Session expired. Reload the page.", 401);
  const user = db.users.find((u) => u.id === s.uid);
  return { s, user, cart: user?.cart || s.cart };
}
export function state(db, t) {
  const { user, cart } = actor(db, t);
  const admin = user?.role === "admin";
  return {
    products: db.products.filter((p) => p.active || admin),
    categories,
    artworks,
    cart,
    user: user
      ? { id: user.id, name: user.name, email: user.email, role: user.role }
      : null,
    orders: user
      ? db.orders
          .filter((o) => admin || o.uid === user.id)
          .slice()
          .reverse()
      : [],
    outbox: user
      ? db.outbox
          .filter((n) => n.uid === user.id)
          .slice()
          .reverse()
      : [],
  };
}
function customer(user) {
  if (!user) fail("Sign in to place your order.", 401);
}
export function edit(db, t, action, b) {
  const { s, user, cart } = actor(db, t);
  if (action === "cart") {
    const p = db.products.find((p) => p.id === b.id);
    const qty = integer(b.qty, 0, 99, "quantity");
    if (qty && (!p?.active || p.stock < qty))
      fail("That quantity is unavailable.", 409);
    if (typeof b.id !== "string" || (!p && !Object.hasOwn(cart, b.id)))
      fail("Unknown item.");
    if (qty) cart[p.id] = qty;
    else delete cart[b.id];
  } else if (action === "checkout") {
    customer(user);
    const key = string(b.key, "checkout reference", 64);
    const previous = db.orders.find((o) => o.uid === user.id && o.key === key);
    if (previous) return previous.id;
    const address = string(b.address, "delivery address", 300);
    if (!["Cash on delivery", "Demo prepaid"].includes(b.method))
      fail("Choose a payment method.");
    const lines = Object.entries(cart).map(([id, qty]) => {
      const p = db.products.find((p) => p.id === id);
      if (!p?.active || qty > p.stock)
        fail("Stock changed. Review your bag.", 409);
      return { id, name: p.name, qty, price: p.price };
    });
    if (!lines.length) fail("Your bag is empty.");
    const total = lines.reduce((v, l) => v + l.qty * l.price, 0);
    if (total !== b.total) fail("Prices changed. Review your bag.", 409);
    const id = randomUUID(),
      date = new Date().toISOString();
    for (const l of lines)
      db.products.find((p) => p.id === l.id).stock -= l.qty;
    db.orders.push({
      id,
      key,
      uid: user.id,
      name: user.name,
      address,
      method: b.method,
      date,
      lines,
      total,
      status: "Pending",
    });
    db.outbox.push({ uid: user.id, id, date, subject: "Order confirmed" });
    user.cart = {};
    return id;
  } else if (action === "product" || action === "status") {
    if (user?.role !== "admin") fail("Staff access required.", 403);
    if (action === "status") {
      const o = db.orders.find((o) => o.id === b.id);
      if (!o) fail("Unknown order.", 404);
      if ({ Pending: "Shipped", Shipped: "Delivered" }[o.status] !== b.status)
        fail("Invalid fulfilment step.", 409);
      o.status = b.status;
      db.outbox.push({
        uid: o.uid,
        id: o.id,
        date: new Date().toISOString(),
        subject: "Order " + o.status.toLowerCase(),
      });
    } else {
      const p = b.id ? db.products.find((p) => p.id === b.id) : null;
      if (b.id && !p) fail("Unknown product.", 404);
      if (p && b.archive === true) {
        p.active = false;
        return;
      }
      const { category, art } = b;
      if (!categories.includes(category) || !artworks.includes(art))
        fail("Choose a listed category and design.");
      const fields = {
        name: string(b.name, "product name", 80),
        description: string(b.description, "description", 500),
        format: string(b.format, "format", 60),
        price: integer(b.price, 1, 10000000, "price"),
        stock: integer(b.stock, 0, 100000, "stock"),
        category,
        art,
        active: true,
      };
      if (p) Object.assign(p, fields);
      else db.products.push({ id: randomUUID(), ...fields });
    }
  } else fail("Unknown action.", 404);
}
export function switchUser(db, oldToken, newToken, user) {
  const { s } = actor(db, oldToken);
  if (!s.uid && user)
    for (const [id, qty] of Object.entries(s.cart)) {
      const p = db.products.find((p) => p.id === id && p.active);
      if (p?.stock)
        user.cart[id] = Math.min(99, p.stock, (user.cart[id] || 0) + qty);
    }
  db.sessions = db.sessions.filter((x) => x !== s);
  newSession(db, newToken, user?.id);
}
