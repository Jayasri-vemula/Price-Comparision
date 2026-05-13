from flask import Flask, render_template, request, jsonify, redirect, session
import pandas as pd
from rapidfuzz import process, fuzz
import json
import os

app = Flask(__name__)
app.secret_key = "secret123"

# ---------------- USER STORAGE ----------------
USERS_FILE = "users.json"

def load_users():
    if not os.path.exists(USERS_FILE):
        return {}
    with open(USERS_FILE, "r") as f:
        return json.load(f)

def save_users(users):
    with open(USERS_FILE, "w") as f:
        json.dump(users, f)

# ---------------- LOAD DATA ----------------
data = pd.read_csv("price_comparison_dataset_equal_price_cases.csv")
data.columns = data.columns.str.strip()

data = data[['product name','product type','product price','product website','rating (out of 5)','stock status']]

data.rename(columns={
    'product name':'product',
    'product type':'type',
    'product price':'price',
    'product website':'platform',
    'rating (out of 5)':'rating',
    'stock status':'stock'
}, inplace=True)

data['price'] = pd.to_numeric(data['price'], errors='coerce')
data['rating'] = pd.to_numeric(data['rating'], errors='coerce')

data['product'] = data['product'].fillna("").str.lower()
data['type'] = data['type'].fillna("").str.lower()

product_types = sorted(data['type'].unique())
all_products = sorted(data['product'].unique())

# ---------------- NORMALIZE ----------------
def normalize_query(q):
    q = q.strip().lower()
    if q.endswith("s"):
        q = q[:-1]
    return q

# ---------------- PROCESS PRODUCT ----------------
def process_product(product):
    df = data[data['product'] == product].copy()

    if df.empty:
        return None

    df = df.drop_duplicates(subset=['platform'])
    df = df.sort_values(by=['price','rating'], ascending=[True, False])

    best = df.iloc[0]

    return {
        "name": product.title(),
        "details": df.to_dict(orient="records"),
        "best": best.to_dict()
    }

# ---------------- SEARCH ----------------
def get_results(query):

    if not query:
        return []

    query = normalize_query(query)

    # 1. PRODUCT SEARCH
    product_matches = data[data['product'].str.contains(query, na=False)]

    if not product_matches.empty:
        products = product_matches['product'].unique()
        return [process_product(p) for p in products if process_product(p)]

    # 2. TYPE SEARCH
    type_matches = data[data['type'].str.contains(query, na=False)]

    if not type_matches.empty:
        products = type_matches['product'].unique()
        return [process_product(p) for p in products if process_product(p)]

    # 3. FUZZY PRODUCT SEARCH
    matches = process.extract(query, all_products, limit=10)
    matched_products = [m[0] for m in matches if m[1] > 60]

    if matched_products:
        return [process_product(p) for p in matched_products if process_product(p)]

    # 4. FUZZY TYPE SEARCH
    matches = process.extract(query, product_types, limit=3)

    if matches:
        corrected = matches[0][0]
        products = data[data['type'] == corrected]['product'].unique()
        return [process_product(p) for p in products if process_product(p)]

    return []

# ---------------- REGISTER ----------------
@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username").strip()
        password = request.form.get("password").strip()

        users = load_users()

        if username in users:
            return render_template("register.html", error="Username already exists!")

        users[username] = password
        save_users(users)

        return redirect("/login")

    return render_template("register.html")

# ---------------- LOGIN ----------------
@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username").strip()
        password = request.form.get("password").strip()

        users = load_users()

        if username in users and users[username] == password:
            session["user"] = username
            return redirect("/")

        # default login (optional)
        if username == "user" and password == "123":
            session["user"] = username
            return redirect("/")

        return render_template("login.html", error="Invalid credentials")

    return render_template("login.html")

# ---------------- LOGOUT ----------------
@app.route("/logout")
def logout():
    session.pop("user", None)
    return redirect("/login")

# ---------------- AUTOSUGGEST ----------------
@app.route("/suggest")
def suggest():
    q = request.args.get("q", "").lower().strip()

    if len(q) < 2:
        return jsonify([])

    q = normalize_query(q)

    suggestions = []

    for t in product_types:
        if q in t:
            suggestions.append(t)

    for p in all_products:
        if q in p:
            suggestions.append(p)

    if not suggestions:
        matches = process.extract(q, all_products, limit=5)
        suggestions = [m[0] for m in matches if m[1] > 60]

    return jsonify(list(set([s.title() for s in suggestions]))[:6])

# ---------------- MAIN ----------------
@app.route("/", methods=["GET","POST"])
def index():

    if "user" not in session:
        return redirect("/login")

    results = []
    query = ""

    if request.method == "POST":
        query = request.form.get("query", "")
        results = get_results(query)

    return render_template("index.html", results=results, query=query, user=session["user"])

# ---------------- RUN ----------------
if __name__ == "__main__":
    app.run(debug=True)