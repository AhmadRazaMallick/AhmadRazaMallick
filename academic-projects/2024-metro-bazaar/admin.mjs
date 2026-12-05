import { randomUUID, randomBytes } from "node:crypto";
import { identity, passwordRecord } from "./domain.mjs";
import { openStore } from "./store.mjs";
const email = identity(process.argv[2] || ""),
  password = randomBytes(15).toString("base64url");
const credentials = await passwordRecord(password),
  db = await openStore();
try {
  await db.change((data) => {
    if (data.users.some((u) => u.email === email))
      throw Error(
        "That email is already registered. Choose a new staff address.",
      );
    data.users.push({
      id: randomUUID(),
      name: "Shop manager",
      email,
      role: "admin",
      cart: {},
      ...credentials,
    });
  });
  console.log("Staff account: " + email + "\nPassword: " + password);
} finally {
  await db.close();
}
