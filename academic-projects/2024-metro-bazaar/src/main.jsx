import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import "bootstrap/dist/css/bootstrap.min.css";
import "./shop.css";

const money = (p) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(p / 100);
const picture = (p) => "/art/" + p.art + ".webp";
const href = (s) => "#" + s;
const go = (s) => {
  location.hash = s;
};
const values = (f) => Object.fromEntries(new FormData(f));
function Field({ label, ...props }) {
  return (
    <label className="field">
      {label}
      <input className="form-control" required {...props} />
    </label>
  );
}
function Art({ p }) {
  return (
    <div className={"mat art-" + p.art}>
      <img src={picture(p)} alt={p.name + " cover artwork"} />
    </div>
  );
}
function Card({ p }) {
  return (
    <a href={href("item/" + p.id)} className="product">
      <Art p={p} />
      <small>
        {p.category} · {p.format}
      </small>
      <div className="product-title">
        <h3>{p.name}</h3>
        <strong>{money(p.price)}</strong>
      </div>
    </a>
  );
}

function Catalogue({ products }) {
  const [q, search] = useState(""),
    [section, select] = useState("All"),
    [sort, order] = useState("Featured"),
    [inStock, stock] = useState(false);
  const found = products.filter(
    (p) =>
      p.active &&
      (section === "All" || p.category === section) &&
      (!inStock || p.stock > 0) &&
      [p.name, p.format, p.category, p.description]
        .join(" ")
        .toLowerCase()
        .includes(q.toLowerCase()),
  );
  if (sort !== "Featured")
    found.sort((a, b) =>
      sort === "Price: low to high" ? a.price - b.price : b.price - a.price,
    );
  return (
    <>
      <div className="hero">
        <div>
          <p className="eyebrow">Metro Bazaar / Paper shop</p>
          <h1>Paper &amp; print</h1>
          <p>Art prints, notebooks and postcards for the desk and the wall.</p>
          <a
            className="cta"
            href="#collection"
            onClick={(e) => {
              e.preventDefault();
              document.querySelector("#collection").scrollIntoView();
            }}
          >
            Browse collection ↓
          </a>
        </div>
        <div
          className="hero-art"
          aria-label="Monsoon Lines and Courtyard artwork"
        >
          <img src="/art/courtyard.webp" alt="Courtyard arch design" />
          <img src="/art/monsoon-lines.webp" alt="Monsoon Lines wave design" />
        </div>
      </div>
      <section id="collection">
        <h2>The collection</h2>
        <div className="filters">
          <label>
            Search
            <input
              className="form-control"
              type="search"
              value={q}
              placeholder="Search the collection"
              onChange={(e) => search(e.target.value)}
            />
          </label>
          <label>
            Category
            <select
              className="form-select"
              value={section}
              onChange={(e) => select(e.target.value)}
            >
              {["All", "Prints", "Notebooks", "Postcards"].map((x) => (
                <option key={x}>{x}</option>
              ))}
            </select>
          </label>
          <label>
            Sort
            <select
              className="form-select"
              value={sort}
              onChange={(e) => order(e.target.value)}
            >
              {["Featured", "Price: low to high", "Price: high to low"].map(
                (x) => (
                  <option key={x}>{x}</option>
                ),
              )}
            </select>
          </label>
          <label className="tick">
            <input
              type="checkbox"
              checked={inStock}
              onChange={(e) => stock(e.target.checked)}
            />{" "}
            In stock only
          </label>
        </div>
        <div className="cards">
          {found.map((p) => (
            <Card key={p.id} p={p} />
          ))}
        </div>
        {!found.length && <p>No items match your filters.</p>}
      </section>
    </>
  );
}
function Item({ p, all, cart, post }) {
  const [qty, set] = useState(1);
  if (!p) return <h1>Item unavailable</h1>;
  return (
    <>
      <a href="#shop">← Collection</a>
      <div className="split detail">
        <Art p={p} />
        <div>
          <p className="eyebrow">
            {p.category} / {p.format}
          </p>
          <h1>{p.name}</h1>
          <p className="price">{money(p.price)}</p>
          <p>{p.description}</p>
          <p>{p.stock} in stock</p>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              if (
                await post("cart", { id: p.id, qty: (cart[p.id] || 0) + qty })
              )
                go("bag");
            }}
          >
            <Field
              label="Quantity"
              type="number"
              min="1"
              max={Math.min(99, p.stock)}
              value={qty}
              onChange={(e) => set(+e.target.value)}
            />
            <button disabled={p.stock <= 0}>Add to bag</button>
          </form>
        </div>
      </div>
      {all.some(
        (x) => x.id !== p.id && x.active && x.category === p.category,
      ) && (
        <section>
          <h2>More {p.category.toLowerCase()}</h2>
          <div className="cards">
            {all
              .filter(
                (x) => x.id !== p.id && x.active && x.category === p.category,
              )
              .map((x) => (
                <Card p={x} key={x.id} />
              ))}
          </div>
        </section>
      )}
    </>
  );
}
function Bag({ shop, post }) {
  const cart = Object.entries(shop.cart),
    lines = cart.map(([id, qty]) => ({
      id,
      qty,
      p: shop.products.find((p) => p.id === id),
    }));
  const total = lines.reduce((s, l) => s + (l.p?.price || 0) * l.qty, 0);
  const [key] = useState(() => crypto.randomUUID());
  if (!cart.length)
    return (
      <>
        <h1>Your bag</h1>
        <p>Your bag is empty.</p>
        <a href="#shop">Browse the collection →</a>
      </>
    );
  return (
    <>
      <h1>Your bag</h1>
      <div className="split">
        <div>
          {lines.map(({ id, qty, p }) => (
            <div className="bagrow" key={id}>
              {p && <img src={picture(p)} alt="" />}
              <div>
                <h3>{p?.name || "Unavailable item"}</h3>
                <p>{p ? money(p.price) : "Remove to continue"}</p>
                <div className="stepper">
                  <button
                    aria-label={"Decrease " + (p?.name || "item")}
                    onClick={() => post("cart", { id, qty: qty - 1 })}
                  >
                    −
                  </button>
                  <span>{qty}</span>
                  <button
                    disabled={!p || qty >= Math.min(99, p.stock)}
                    aria-label={"Increase " + p?.name}
                    onClick={() => post("cart", { id, qty: qty + 1 })}
                  >
                    +
                  </button>
                  <button
                    className="textbtn"
                    onClick={() => post("cart", { id, qty: 0 })}
                  >
                    Remove
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
        <aside className="paper">
          <h2>Checkout</h2>
          <p className="total">
            Order total <strong>{money(total)}</strong>
          </p>
          {!shop.user ? (
            <>
              <p>Sign in to save your delivery details with the order.</p>
              <a className="cta" href="#account/bag">
                Sign in to checkout
              </a>
            </>
          ) : (
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                const r = await post("checkout", {
                  ...values(e.currentTarget),
                  key,
                  total,
                });
                if (r) go("receipt/" + r.result);
              }}
            >
              <Field
                label="Delivery address"
                name="address"
                placeholder="Use a fictional address for the demo"
                maxLength="300"
              />
              <label className="field">
                Payment method
                <select name="method" className="form-select">
                  <option>Cash on delivery</option>
                  <option>Demo prepaid</option>
                </select>
              </label>
              <small>Demo checkout. No payment is collected.</small>
              <button>Place demo order</button>
            </form>
          )}
        </aside>
      </div>
    </>
  );
}
function Account({ post, next }) {
  const [signup, mode] = useState(false);
  return (
    <div className="paper narrow">
      <h1>{signup ? "Create an account" : "Sign in"}</h1>
      <form
        key={String(signup)}
        onSubmit={async (e) => {
          e.preventDefault();
          if (
            await post(signup ? "register" : "login", values(e.currentTarget))
          )
            go(next === "bag" ? "bag" : "orders");
        }}
      >
        {signup && <Field label="Name" name="name" maxLength="80" />}
        <Field
          label="Email"
          type="email"
          name="email"
          autoComplete="username"
        />
        <Field
          label="Password"
          type="password"
          name="password"
          minLength="8"
          maxLength="128"
          autoComplete={signup ? "new-password" : "current-password"}
        />
        <button>{signup ? "Register" : "Sign in"}</button>
      </form>
      <button className="textbtn" onClick={() => mode(!signup)}>
        {signup ? "Already registered? Sign in" : "Create an account"}
      </button>
    </div>
  );
}
function Receipt({ o }) {
  if (!o) return <h1>Order unavailable</h1>;
  return (
    <article className="paper receipt">
      <p className="eyebrow">Metro Bazaar / Order receipt</p>
      <h1>Order confirmation</h1>
      <p>
        Order {o.id.slice(0, 8).toUpperCase()} · {o.status}
      </p>
      <dl>
        {o.lines.map((l) => (
          <div key={l.id}>
            <dt>
              {l.name} × {l.qty}
            </dt>
            <dd>{money(l.qty * l.price)}</dd>
          </div>
        ))}
      </dl>
      <p className="total">
        Order total <strong>{money(o.total)}</strong>
      </p>
      <p>
        {o.name}
        <br />
        {o.address}
      </p>
      <p>{o.method} · Demonstration order</p>
      <a href="#orders">View orders →</a>
    </article>
  );
}
function Orders({ shop, post, staff = false }) {
  const orders = staff
    ? shop.orders
    : shop.orders.filter((o) => o.uid === shop.user.id);
  return (
    <>
      <div className="topline">
        <h1>{staff ? "Fulfilment" : "My orders"}</h1>
        {!staff && (
          <button
            className="textbtn"
            onClick={async () => {
              if (await post("logout", {})) go("shop");
            }}
          >
            Sign out
          </button>
        )}
      </div>
      {!orders.length && <p>No orders yet.</p>}
      {orders.map((o) => (
        <div key={o.id} className="order">
          <div>
            <a href={href("receipt/" + o.id)}>
              Order {o.id.slice(0, 8).toUpperCase()}
            </a>
            <p>
              {o.name} · {o.status} · {new Date(o.date).toLocaleDateString()}
            </p>
          </div>
          <strong>{money(o.total)}</strong>
          {staff && o.status !== "Delivered" && (
            <button
              onClick={() =>
                post("status", {
                  id: o.id,
                  status: o.status === "Pending" ? "Shipped" : "Delivered",
                })
              }
            >
              {o.status === "Pending" ? "Mark shipped" : "Mark delivered"}
            </button>
          )}
        </div>
      ))}
      {!staff && shop.outbox.length > 0 && (
        <section>
          <h2>Order notifications</h2>
          {shop.outbox.map((n, i) => (
            <p key={i}>
              {n.subject} · {n.id.slice(0, 8).toUpperCase()}
            </p>
          ))}
        </section>
      )}
    </>
  );
}
function Staff({ shop, post }) {
  const [current, select] = useState(null);
  const p = current || {};
  return (
    <>
      <h1>Shop management</h1>
      <div className="split">
        <section>
          <h2>Catalogue</h2>
          <button onClick={() => select({})}>New product</button>
          {shop.products.map((p) => (
            <div className="order" key={p.id}>
              <div>
                {p.name}
                <small>{p.active ? p.stock + " in stock" : "Archived"}</small>
              </div>
              <button className="textbtn" onClick={() => select(p)}>
                Edit {p.name}
              </button>
            </div>
          ))}
        </section>
        {current && (
          <div className="paper">
            <h2>{p.id ? "Edit product" : "New product"}</h2>
            <form
              key={p.id || "new"}
              onSubmit={async (e) => {
                e.preventDefault();
                const f = values(e.currentTarget);
                if (
                  await post("product", {
                    ...f,
                    id: p.id,
                    price: Math.round(Number(f.price) * 100),
                    stock: Number(f.stock),
                  })
                )
                  select(null);
              }}
            >
              <Field label="Product name" name="name" defaultValue={p.name} />
              <Field
                label="Description"
                name="description"
                defaultValue={p.description}
                maxLength="500"
              />
              <Field label="Format" name="format" defaultValue={p.format} />
              <label>
                Category
                <select
                  className="form-select"
                  name="category"
                  defaultValue={p.category}
                >
                  {shop.categories.map((x) => (
                    <option key={x}>{x}</option>
                  ))}
                </select>
              </label>
              <label>
                Cover design
                <select className="form-select" name="art" defaultValue={p.art}>
                  {shop.artworks.map((x) => (
                    <option key={x}>{x}</option>
                  ))}
                </select>
              </label>
              <Field
                label="Price in rupees"
                type="number"
                min=".01"
                max="100000"
                step=".01"
                name="price"
                defaultValue={p.price / 100 || ""}
              />
              <Field
                label="Stock"
                type="number"
                min="0"
                max="100000"
                name="stock"
                defaultValue={p.stock ?? 0}
              />
              <button>Save product</button>
            </form>
            {p.id && p.active && (
              <button
                className="textbtn"
                onClick={async () => {
                  if (await post("product", { id: p.id, archive: true }))
                    select(null);
                }}
              >
                Archive product
              </button>
            )}
          </div>
        )}
      </div>
      <Orders shop={shop} post={post} staff />
    </>
  );
}
function App() {
  const [shop, setShop] = useState(null),
    [route, nav] = useState(location.hash.slice(1) || "shop"),
    [error, alert] = useState(""),
    [busy, working] = useState(false);
  useEffect(() => {
    fetch("/api/shop")
      .then(async (r) => {
        if (!r.ok) throw Error("Shop unavailable.");
        setShop(await r.json());
      })
      .catch((e) => alert(e.message));
    const change = () => {
      nav(location.hash.slice(1) || "shop");
      alert("");
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", change);
    return () => window.removeEventListener("hashchange", change);
  }, []);
  async function post(action, fields) {
    if (busy) return;
    working(true);
    alert("");
    try {
      const r = await fetch("/api/" + action, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Shop-Request": "shop",
        },
        body: JSON.stringify(fields),
      });
      const data = await r.json();
      if (!r.ok) {
        const fresh = await fetch("/api/shop");
        if (fresh.ok) setShop(await fresh.json());
        throw Error(data.error);
      }
      setShop(data);
      return data;
    } catch (e) {
      alert(e.message);
    } finally {
      working(false);
    }
  }
  const [view, id] = route.split("/");
  let page;
  if (shop) {
    switch (view) {
      case "shop":
        page = <Catalogue products={shop.products} />;
        break;
      case "item":
        page = (
          <Item
            key={id}
            p={shop.products.find((p) => p.id === id && p.active)}
            all={shop.products}
            cart={shop.cart}
            post={post}
          />
        );
        break;
      case "bag":
        page = <Bag shop={shop} post={post} />;
        break;
      case "account":
      case "orders":
        page = shop.user ? (
          <Orders shop={shop} post={post} />
        ) : (
          <Account post={post} next={id} />
        );
        break;
      case "receipt":
        page = <Receipt o={shop.orders.find((o) => o.id === id)} />;
        break;
      case "staff":
        page =
          shop.user?.role === "admin" ? (
            <Staff shop={shop} post={post} />
          ) : (
            <p>Staff access required.</p>
          );
        break;
      default:
        page = <a href="#shop">Return to the collection</a>;
    }
  }
  return (
    <>
      <header>
        <div className="shell navbar">
          <a className="brand" href="#shop">
            <b>M</b>Metro Bazaar
          </a>
          <nav aria-label="Main navigation">
            <a href="#shop">Shop</a>
            {shop?.user?.role === "admin" && <a href="#staff">Staff</a>}
            <a href="#orders">{shop?.user ? "My orders" : "Sign in"}</a>
            <a className="baglink" href="#bag">
              Bag ({Object.values(shop?.cart || {}).reduce((s, n) => s + n, 0)})
            </a>
          </nav>
        </div>
      </header>
      <main className="shell">
        {error && (
          <p className="notice" role="alert">
            {error}
          </p>
        )}
        {shop ? page : <p>Loading shop…</p>}
      </main>
      <footer className="shell">
        Metro Bazaar · Paper &amp; print{" "}
        <span>Academic storefront · Demo orders</span>
      </footer>
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);
