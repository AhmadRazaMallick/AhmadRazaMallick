"use strict";

const byId = id => document.getElementById(id);
const form = byId("bill-form");
const field = name => form.elements.namedItem(name);
const moneyFormat = new Intl.NumberFormat("en-IN", {style: "currency", currency: "INR"});
const money = paise => moneyFormat.format(paise / 100);
const months = "January February March April May June July August September October November December".split(" ");
const period = value => months[Number(value.slice(5)) - 1] + " " + value.slice(0, 4);
const now = new Date();
field("month").value = now.getFullYear() + "-" + String(now.getMonth() + 1).padStart(2, "0");

let tariffs = [];
let taxPercent;
let savedBills = [];
let estimateKey = null;
let viewRevision = 0;
let calculationRevision = 0;

function el(tag, text, className) {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (className) node.className = className;
    return node;
}

function message(text = "", error = false) {
    const box = byId("message");
    box.textContent = text;
    box.hidden = !text;
    box.classList.toggle("error", error);
}

async function api(path, fields) {
    const options = fields ? {
        method: "POST", body: fields,
        headers: {"X-Billing-Client": "Linebook"}
    } : {};
    const response = await fetch(path, options);
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Unable to complete the request.");
    return data;
}

function tariffNote() {
    const plan = tariffs.find(p => p.code === field("plan").value);
    if (plan) byId("plan-details").textContent = money(plan.base) + " monthly · " + plan.included +
        " minutes included · " + money(plan.rate) + " per additional minute · " + taxPercent + "% demo tax.";
}

function statement(container, bill) {
    const name = el("p", bill.name, "who");
    const meta = el("p", bill.phone + " · " + period(bill.month), "meta");
    const dl = el("dl");
    const lines = [
        [bill.plan.name + " monthly fee", money(bill.plan.base)],
        ["Call usage", bill.minutes + " min"],
        ["Included allowance", bill.plan.included + " min"],
        ["Additional usage (" + bill.extraMinutes + " × " + money(bill.plan.rate) + ")", money(bill.usage)],
        ["Subtotal", money(bill.subtotal)],
        ["Demo tax (" + bill.taxPercent + "%)", money(bill.tax)],
        ["Total due", money(bill.total)]
    ];
    for (const [label, value] of lines) {
        const row = el("div", undefined, label === "Total due" ? "line total" : "line");
        row.append(el("dt", label), el("dd", value));
        dl.append(row);
    }
    container.replaceChildren(name, meta, dl);
}

function invalidatePreview() {
    calculationRevision++;
    estimateKey = null;
    byId("save").disabled = true;
    byId("preview").replaceChildren(el("p", "Calculate the bill to preview the itemised charges.", "empty-preview"));
    message();
    tariffNote();
}

function formData() { return new URLSearchParams(new FormData(form)); }

async function calculate(event) {
    event.preventDefault();
    const revision = ++calculationRevision;
    const data = formData();
    estimateKey = null;
    byId("save").disabled = true;
    message();
    try {
        const estimate = await api("/api/estimate", data);
        if (revision !== calculationRevision || data.toString() !== formData().toString()) return;
        statement(byId("preview"), estimate);
        estimateKey = data.toString();
        byId("save").disabled = false;
        message("Bill calculated. Review the statement before saving.");
    } catch (error) { if (revision === calculationRevision) message(error.message, true); }
}

function renderRegister() {
    const needle = byId("filter").value.trim().toLowerCase();
    const register = byId("register");
    register.replaceChildren();
    const matches = savedBills.filter(b =>
        [b.name, b.phone, b.month, period(b.month)].some(v => v.toLowerCase().includes(needle)));
    if (!matches.length) {
        register.append(el("p", savedBills.length ? "No bills match your search." : "No saved bills yet. Calculate and save your first statement."));
        return;
    }
    for (const bill of matches) {
        const link = el("a", undefined, "bill-row");
        link.href = "#bill/" + bill.id;
        const person = el("span");
        person.append(el("strong", bill.name), el("small", bill.phone));
        link.append(person, el("span", period(bill.month), "period"), el("strong", money(bill.total)));
        register.append(link);
    }
}

let justSaved = "";
async function navigate() {
    const hash = location.hash.slice(1);
    const revision = ++viewRevision;
    const invoice = hash.startsWith("bill/");
    const ledger = hash === "ledger";
    byId("new-view").hidden = ledger || invoice;
    byId("ledger-view").hidden = !ledger;
    byId("invoice-view").hidden = !invoice;
    byId("new-link").setAttribute("aria-current", ledger || invoice ? "false" : "page");
    byId("ledger-link").setAttribute("aria-current", ledger || invoice ? "page" : "false");
    message();
    try {
        if (ledger) {
            byId("register").textContent = "Loading bills…";
            const bills = await api("/api/bills");
            if (revision !== viewRevision) return;
            savedBills = bills;
            renderRegister();
        } else if (invoice) {
            byId("invoice").textContent = "Loading statement…";
            byId("print").disabled = true;
            const id = hash.slice(5);
            const bill = await api("/api/bills/" + encodeURIComponent(id));
            if (revision !== viewRevision) return;
            statement(byId("invoice"), bill);
            byId("print").disabled = false;
            if (justSaved === id) { message("Bill saved."); justSaved = ""; }
        }
    } catch (error) {
        if (revision !== viewRevision) return;
        (invoice ? byId("invoice") : byId("register")).textContent = "";
        message(error.message, true);
    }
}

form.addEventListener("input", invalidatePreview);
form.addEventListener("submit", calculate);
byId("example").addEventListener("click", () => {
    field("name").value = "Demo Subscriber";
    field("phone").value = "0000000123";
    field("plan").value = "starter";
    field("minutes").value = "145";
    invalidatePreview();
    form.requestSubmit();
});
byId("save").addEventListener("click", async () => {
    const data = formData();
    const submitted = data.toString();
    if (submitted !== estimateKey) return;
    byId("save").disabled = true;
    try {
        const bill = await api("/api/bills", data);
        if (submitted !== estimateKey || byId("new-view").hidden) {
            if (!byId("ledger-view").hidden) await navigate();
            message("Bill saved for " + bill.name + " for " + period(bill.month) + ".");
            return;
        }
        justSaved = bill.id;
        form.reset();
        field("month").value = now.getFullYear() + "-" + String(now.getMonth() + 1).padStart(2, "0");
        invalidatePreview();
        location.hash = "bill/" + bill.id;
    } catch (error) {
        if (submitted === estimateKey) {
            message(error.message, true);
            byId("save").disabled = false;
        }
    }
});
byId("filter").addEventListener("input", renderRegister);
byId("print").addEventListener("click", () => window.print());
window.addEventListener("hashchange", navigate);

async function start() {
    byId("example").disabled = byId("calculate").disabled = true;
    try {
        const catalog = await api("/api/plans");
        tariffs = catalog.plans;
        taxPercent = catalog.taxPercent;
        for (const item of tariffs) field("plan").add(new Option(item.name, item.code));
        tariffNote();
        byId("example").disabled = byId("calculate").disabled = false;
        await navigate();
    } catch (error) { message(error.message, true); }
}
start();
