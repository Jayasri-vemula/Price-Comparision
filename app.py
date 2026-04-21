from flask import Flask, render_template, request, jsonify
import pandas as pd
from rapidfuzz import process
import os

app = Flask(__name__)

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


# ---------------- NORMALIZE ----------------
def normalize_query(q):
    q = q.strip().lower()
    if q.endswith("s"):
        q = q[:-1]
    return q


# ---------------- PROCESS PRODUCT ----------------
def process_product(product):
    df = data[data['product'] == product].copy()

    df = df.drop_duplicates(subset=['platform'])
    df = df.sort_values(by=['price','rating'], ascending=[True, False])

    best = df.iloc[0]

    return {
        "name": product.title(),
        "details": df.to_dict(orient="records"),
        "best": best.to_dict()
    }


# ---------------- MAIN SEARCH ----------------
def get_results(query):

    if not query:
        return []

    query = normalize_query(query)

    # 🔥 DIRECT CATEGORY MATCH
    for t in product_types:
        if query in t:
            products = data[data['type'] == t]['product'].unique()
            return [process_product(p) for p in products]

    # 🔥 FUZZY CATEGORY MATCH
    matches = process.extract(query, product_types, limit=1, score_cutoff=50)

    if matches:
        corrected = matches[0][0]
        products = data[data['type'] == corrected]['product'].unique()
        return [process_product(p) for p in products]

    return []


# ---------------- AUTOSUGGEST ----------------
@app.route("/suggest")
def suggest():
    q = request.args.get("q", "").lower().strip()

    if len(q) < 3:
        return jsonify([])

    q = normalize_query(q)

    suggestions = []

    for t in product_types:
        if q in t:
            suggestions.append(t)

    if not suggestions:
        matches = process.extract(q, product_types, limit=1, score_cutoff=50)
        for m in matches:
            suggestions.append(m[0])

    return jsonify([s.title() for s in suggestions])


# ---------------- MAIN ROUTE ----------------
@app.route("/", methods=["GET","POST"])
def index():
    results = []
    query = ""

    if request.method == "POST":
        query = request.form.get("query", "")
        results = get_results(query)

    return render_template("index.html", results=results, query=query)


# ---------------- RUN (DEPLOYMENT FIX) ----------------
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)