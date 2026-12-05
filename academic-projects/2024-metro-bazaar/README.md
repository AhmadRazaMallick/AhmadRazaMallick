# Metro Bazaar · E-commerce Storefront

**Internship project date — 30 May 2024**  
**Report title — Front-End Web Development for E-commerce Web Application**

This portfolio implementation follows the shopping and order-management workflows described in the Metro Bazaar internship report. The demonstration catalogue is a paper shop with six original cover designs sold as prints, notebooks and postcards. Prices are in Indian rupees.

## Run on your laptop

Install Node.js 22.13 or later. Open a terminal in `academic-projects/2024-metro-bazaar` and run:

```sh
npm install
npm start
```

Open **http://127.0.0.1:4173**. The first start builds the React interface and creates a local SQLite database in `data/`. Keep the terminal open while using the app. Press **Ctrl+C** to stop it. Subsequent runs only need `npm start`.

## Try a purchase

1. Search for **Monsoon** or filter by **Prints**. Open **Monsoon Lines** to see its design, format, price, stock and related products.
2. Select quantity **2** and add the item to your bag. The total is **₹1,380.00**. You can adjust quantities or remove a line.
3. Choose **Sign in to checkout → Create an account**. Use fictional details for this local demo. The guest bag carries over to the new account.
4. Enter a sample delivery address and choose **Cash on delivery** or **Demo prepaid**. Select **Place demo order** to open the itemised receipt.
5. Open **My orders** to see the order and its notifications. Signing back in restores your account’s saved bag and order history.

Both payment choices simulate checkout. Order confirmations and shipment updates appear in the account’s local message list. The project does not charge cards, send email or transmit delivery addresses to a carrier.

## Staff catalogue and fulfilment

From the same folder, create a staff account using a new email address:

```sh
npm run admin -- manager@example.test
```

Use the password printed in the terminal to sign in, then open **Staff**. A manager can create a product, select its cover artwork, edit its price and stock, archive it, and advance an order from **Pending → Shipped → Delivered**. Each transition produces a customer notification. Archived products disappear from the public catalogue, while previous receipts retain the prices and names recorded at checkout.

## Storage and implementation

| Layer | Implementation |
| --- | --- |
| Interface | React, Bootstrap, custom CSS and locally bundled artwork. The storefront adapts to desktop and narrow screens. |
| Application | Node.js JSON endpoints for accounts, sessions, cart updates, checkout and staff actions. |
| Persistence | SQLite by default. Set `MONGODB_URI` to use MongoDB. Both modes save the same domain model. |
| Order integrity | The server calculates totals in paise, checks inventory, records the receipt and reduces stock in one atomic change. A checkout reference makes retries safe. |
| Accounts | Salted scrypt password hashes, HTTP-only session cookies and server-checked staff permissions. |

For MongoDB on Windows PowerShell, set the following **before** starting the server or creating the staff account. Use the same settings in each terminal.

```powershell
$env:MONGODB_URI = "mongodb://127.0.0.1:27017"
$env:MONGODB_DB = "metro_bazaar"
npm start
```

On macOS or Linux, use `export MONGODB_URI=mongodb://127.0.0.1:27017` and `export MONGODB_DB=metro_bazaar`. Start your MongoDB server first. The small demo store uses one versioned MongoDB document so competing updates retry without partially saving an order. MongoDB’s document-size limit bounds this design. The app binds to loopback for local use.

## Verification

Run `npm test` for the API tests. They check saved bags, role permissions, catalogue edits, checkout totals, repeated submissions, stock changes, order history after restart and fulfilment notifications. With `MONGODB_URI` set, the suite uses a dedicated test database. The browser check exercises a complete purchase and staff update on the running interface.

```sh
npm run build
python -m pip install playwright==1.55.0
python -m playwright install chromium
python tests/browser.py
```
