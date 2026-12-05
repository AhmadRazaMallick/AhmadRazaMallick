import { DatabaseSync } from "node:sqlite";
import { mkdirSync } from "node:fs";
import { dirname } from "node:path";

export const artworks = [
  "monsoon-lines",
  "courtyard",
  "sun-dial",
  "after-rain",
  "night-garden",
  "switchback",
];
export const categories = ["Prints", "Notebooks", "Postcards"];
export function seed() {
  const items = [
    [
      "Monsoon Lines",
      "Prints",
      "A3 print",
      690,
      "A terracotta sun meets a field of deep green waves. Printed on warm, matte paper.",
    ],
    [
      "Courtyard",
      "Notebooks",
      "A5 notebook",
      340,
      "A softcover notebook with nested arches and 96 plain pages.",
    ],
    [
      "Sun Dial",
      "Postcards",
      "Set of 6",
      220,
      "Six heavyweight postcards with a radial sun motif and space for a handwritten note.",
    ],
    [
      "After Rain",
      "Prints",
      "A3 print",
      650,
      "Layered hills in slate and clay, finished with a narrow printed margin.",
    ],
    [
      "Night Garden",
      "Notebooks",
      "A5 notebook",
      390,
      "A botanical cover in forest green with 96 dotted pages.",
    ],
    [
      "Switchback",
      "Postcards",
      "Set of 6",
      250,
      "A set of six ridgeline postcards in navy and rust.",
    ],
  ];
  return {
    products: items.map(([name, category, format, rupees, description], i) => ({
      id: artworks[i],
      art: artworks[i],
      name,
      category,
      format,
      price: rupees * 100,
      stock: 12 + i,
      description,
      active: true,
    })),
    users: [],
    sessions: [],
    orders: [],
    outbox: [],
  };
}

// A small academic catalogue fits in one versioned record. A stock change,
// order and confirmation are committed together or discarded together.
export async function openStore(env = process.env) {
  if (env.MONGODB_URI) {
    const { MongoClient } = await import("mongodb");
    const client = await new MongoClient(env.MONGODB_URI).connect();
    const coll = client.db(env.MONGODB_DB || "metro_bazaar").collection("shop");
    await coll.updateOne(
      { _id: "main" },
      { $setOnInsert: { revision: 0, data: seed() } },
      { upsert: true },
    );
    return {
      read: async () => (await coll.findOne({ _id: "main" })).data,
      async change(fn) {
        for (let i = 0; i < 20; i++) {
          const { revision, data } = await coll.findOne({ _id: "main" });
          const result = fn(data);
          const write = await coll.updateOne(
            { _id: "main", revision },
            { $set: { data }, $inc: { revision: 1 } },
          );
          if (write.modifiedCount) return result;
        }
        throw Object.assign(new Error("The shop is busy. Please retry."), {
          status: 503,
        });
      },
      close: () => client.close(),
    };
  }
  const file = env.STORE_FILE || "data/shop.sqlite";
  if (file !== ":memory:") mkdirSync(dirname(file), { recursive: true });
  const db = new DatabaseSync(file);
  db.exec(
    "PRAGMA busy_timeout=5000; CREATE TABLE IF NOT EXISTS shop(id INTEGER PRIMARY KEY, data TEXT NOT NULL)",
  );
  db.prepare("INSERT OR IGNORE INTO shop VALUES (1, ?)").run(
    JSON.stringify(seed()),
  );
  const read = () =>
    JSON.parse(db.prepare("SELECT data FROM shop WHERE id=1").get().data);
  return {
    read,
    change(fn) {
      db.exec("BEGIN IMMEDIATE");
      try {
        const data = read(),
          result = fn(data);
        db.prepare("UPDATE shop SET data=? WHERE id=1").run(
          JSON.stringify(data),
        );
        db.exec("COMMIT");
        return result;
      } catch (err) {
        db.exec("ROLLBACK");
        throw err;
      }
    },
    close: () => db.close(),
  };
}
