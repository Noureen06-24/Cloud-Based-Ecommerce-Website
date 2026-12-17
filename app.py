from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
from functools import wraps

app = Flask(__name__)
app.secret_key = "replace-with-a-long-random-secret-before-deployment"
DB = "ecommerce.db"

def connect():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with connect() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL, password TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY, name TEXT NOT NULL, description TEXT, price REAL NOT NULL, image TEXT);
        CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, total REAL NOT NULL, status TEXT DEFAULT 'Placed', created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS order_items(id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL, product_id INTEGER NOT NULL, quantity INTEGER NOT NULL, price REAL NOT NULL);
        """)
        if con.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 0:
            products = [
                ("Wireless Headphones", "Comfortable Bluetooth headphones.", 1499, "https://images.unsplash.com/photo-1505740420928-5e560c06d30e"),
                ("Smart Watch", "Fitness and notification tracking.", 2299, "https://images.unsplash.com/photo-1523275335684-37898b6baf30"),
                ("Backpack", "Everyday backpack.", 999, "https://images.unsplash.com/photo-1553062407-98eeb64c6a62"),
                ("Running Shoes", "Lightweight daily running shoes.", 1899, "https://images.unsplash.com/photo-1542291026-7eec264c27ff")
            ]
            con.executemany("INSERT INTO products(name,description,price,image) VALUES(?,?,?,?)", products)

def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in first.")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapped

@app.context_processor
def inject_user():
    return {"current_user": session.get("user_name")}

@app.route("/")
def home():
    q = request.args.get("q", "").strip()
    with connect() as con:
        products = con.execute(
            "SELECT * FROM products WHERE name LIKE ? OR description LIKE ? ORDER BY id DESC",
            (f"%{q}%", f"%{q}%")
        ).fetchall()
    return render_template("index.html", products=products, q=q)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name, email, password = request.form["name"].strip(), request.form["email"].strip().lower(), request.form["password"]
        if not name or len(password) < 6:
            flash("Enter your name and a password with at least 6 characters.")
            return redirect(url_for("register"))
        try:
            with connect() as con:
                con.execute("INSERT INTO users(name,email,password) VALUES(?,?,?)",
                            (name, email, generate_password_hash(password)))
            flash("Account created. Please log in.")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("This email is already registered.")
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        with connect() as con:
            user = con.execute("SELECT * FROM users WHERE email=?",
                               (request.form["email"].strip().lower(),)).fetchone()
        if user and check_password_hash(user["password"], request.form["password"]):
            session["user_id"], session["user_name"] = user["id"], user["name"]
            return redirect(url_for("home"))
        flash("Invalid email or password.")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))

@app.route("/add-to-cart/<int:pid>", methods=["POST"])
def add_to_cart(pid):
    with connect() as con:
        exists = con.execute("SELECT id FROM products WHERE id=?", (pid,)).fetchone()
    if not exists:
        flash("Product not found.")
        return redirect(url_for("home"))
    cart = session.get("cart", {})
    cart[str(pid)] = cart.get(str(pid), 0) + 1
    session["cart"] = cart
    flash("Product added to cart.")
    return redirect(url_for("cart"))

@app.route("/cart")
def cart():
    items, total = [], 0
    with connect() as con:
        for pid, qty in session.get("cart", {}).items():
            product = con.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
            if product:
                subtotal = product["price"] * qty
                items.append({"product": product, "quantity": qty, "subtotal": subtotal})
                total += subtotal
    return render_template("cart.html", items=items, total=total)

@app.route("/update-cart/<int:pid>", methods=["POST"])
def update_cart(pid):
    try:
        qty = int(request.form.get("quantity", 1))
    except ValueError:
        qty = 1
    cart = session.get("cart", {})
    if qty <= 0:
        cart.pop(str(pid), None)
    else:
        cart[str(pid)] = min(qty, 20)
    session["cart"] = cart
    return redirect(url_for("cart"))

@app.route("/checkout", methods=["POST"])
@login_required
def checkout():
    cart = session.get("cart", {})
    if not cart:
        flash("Your cart is empty.")
        return redirect(url_for("cart"))
    with connect() as con:
        selected, total = [], 0
        for pid, qty in cart.items():
            product = con.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
            if product:
                selected.append((product, qty))
                total += product["price"] * qty
        if not selected:
            flash("Your cart is empty.")
            return redirect(url_for("cart"))
        cur = con.execute("INSERT INTO orders(user_id,total) VALUES(?,?)", (session["user_id"], total))
        order_id = cur.lastrowid
        for product, qty in selected:
            con.execute("INSERT INTO order_items(order_id,product_id,quantity,price) VALUES(?,?,?,?)",
                        (order_id, product["id"], qty, product["price"]))
    session["cart"] = {}
    flash(f"Order #{order_id} placed. Demo checkout only; no payment was processed.")
    return redirect(url_for("orders"))

@app.route("/orders")
@login_required
def orders():
    with connect() as con:
        orders = con.execute("SELECT * FROM orders WHERE user_id=? ORDER BY created_at DESC",
                             (session["user_id"],)).fetchall()
        details = {}
        for order in orders:
            details[order["id"]] = con.execute("""
                SELECT p.name, oi.quantity, oi.price FROM order_items oi
                JOIN products p ON p.id=oi.product_id WHERE oi.order_id=?
            """, (order["id"],)).fetchall()
    return render_template("orders.html", orders=orders, details=details)

# Initialize database when the app starts
init_db()

if __name__ == "__main__":
    app.run(debug=True)
