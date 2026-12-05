# Telephone Billing System

**Academic project year: 2022.** This repository contains a runnable reconstruction of the college project, prepared for publication in December 2026.

Linebook is a Java web application that turns a subscriber’s monthly call minutes into an itemised telephone bill. It applies a plan allowance, charges for extra minutes, calculates a sample tax and keeps an issued statement available for lookup or printing.

## Example output

### Monthly bill calculation

The Starter plan includes 100 minutes. Entering 145 minutes adds ₹33.75 in usage charges and brings the total to **₹274.65** after the sample tax.

![Linebook showing the sample subscriber, 145 call minutes and the itemised total of ₹274.65](screenshots/bill-calculation.png)

### Saved statement

After saving, the September 2022 bill opens as a statement that can be printed or reopened from **Saved bills**.

![Saved September 2022 telephone statement with the Print bill button and itemised charges](screenshots/saved-statement.png)

## Run on your laptop

Install a **JDK 17 or later**. Open a terminal inside `academic-projects/2022-telephone-billing-system` and run the following command on Windows, macOS or Linux.

```text
java BillingServer.java
```

Open **http://127.0.0.1:8080**. Leave the terminal open while using the app. Press **Ctrl+C** to stop it. The JDK compiles the Java source on launch. All application assets are included.

If port 8080 is busy, use another port. The optional second argument selects a different data directory.

```text
java BillingServer.java 8082 data
```

## Try a complete billing cycle

1. Select **Use example** to calculate a bill for a fictional subscriber on the Starter plan. The example uses the displayed billing month and 145 call minutes.
2. Review the statement. The 100 included minutes leave 45 chargeable minutes. The usage charge is ₹33.75. The subtotal is ₹232.75. The sample tax rounds to ₹41.90 and the **total is ₹274.65**.
3. Select **Save bill**, then **Print bill**. The print dialog can also save the statement as a PDF.
4. Open **Saved bills** and search by name, telephone number or billing month. Restarting the app with the same data folder restores the register.

To enter your own example, fill in **New bill** and select **Calculate bill**. Changing a field requires a fresh calculation before saving. The app accepts one statement per 10-digit telephone number and calendar month.

## Sample tariffs

| Plan | Monthly fee | Included call minutes | Each additional minute |
| --- | ---: | ---: | ---: |
| Starter | ₹199.00 | 100 | ₹0.75 |
| Plus | ₹349.00 | 300 | ₹0.60 |
| Max | ₹599.00 | 650 | ₹0.45 |

The demonstration applies an 18% sample tax to the subtotal. All monetary calculations use integer paise with half-up rounding on the tax line. The tariff values are fictional.

## Implementation

| Component | Responsibility |
| --- | --- |
| `BillingServer.java` | Serves the local HTTP application, validates input, calculates charges and saves statements. |
| `web/` | HTML, CSS and JavaScript for entry, preview, search and print. |
| `data/` | Created on first run. Each saved statement records subscriber details, usage and the tariff values used when issued. |
| `tests/test_billing.py` | Starts the real Java server on a temporary port and exercises its HTTP interface. |

Data stays in the selected local directory. The server binds to loopback and is intended for a single local operator. Use fictional subscriber details for demonstrations. The default data directory is excluded from Git.

## Run the tests

With the JDK and Python 3.10+ installed, run from the project directory. The tests use a separate temporary data directory.

```text
python -m unittest discover -s tests -v
```

On Windows, `py -3` can replace `python`. On macOS or Linux, use `python3` when needed. The suite covers all three tariffs, allowance boundaries, rounding, invalid input, simultaneous duplicate submissions, separate billing months and reopening a saved bill after restarting the server.
