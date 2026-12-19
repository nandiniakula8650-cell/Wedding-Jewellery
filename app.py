import os
import uuid
from datetime import datetime, timezone
from functools import wraps

import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "change-this-secret-before-deployment")

AWS_REGION = os.environ.get("AWS_REGION", "ap-south-1")
dynamodb = boto3.resource("dynamodb", region_name=AWS_REGION)

# Create these four tables in DynamoDB before running the app.
users_table = dynamodb.Table(os.environ.get("USERS_TABLE", "SJ_Users"))
wishlist_table = dynamodb.Table(os.environ.get("WISHLIST_TABLE", "SJ_Wishlist"))
cart_table = dynamodb.Table(os.environ.get("CART_TABLE", "SJ_Cart"))
orders_table = dynamodb.Table(os.environ.get("ORDERS_TABLE", "SJ_Orders"))

PRODUCTS = [
    {"id":"J001","name":"Temple Gold Necklace","category":"Necklaces","price":85000,"description":"Traditional temple-inspired bridal necklace.","image":"https://images.unsplash.com/photo-1611652022419-a9419f74343d?w=700"},
    {"id":"J002","name":"Lakshmi Kasu Haram","category":"Necklaces","price":125000,"description":"Classic kasu haram design for wedding occasions.","image":"https://images.unsplash.com/photo-1599643478518-a784e5dc4c8f?w=700"},
    {"id":"J003","name":"Antique Jhumka Earrings","category":"Earrings","price":18500,"description":"Traditional antique-finish jhumka earrings.","image":"https://images.unsplash.com/photo-1630019852942-f89202989a59?w=700"},
    {"id":"J004","name":"Gold Vaddanam","category":"Waist Belts","price":95000,"description":"A traditional bridal waist belt design.","image":"https://images.unsplash.com/photo-1617038220319-276d3cfab638?w=700"},
    {"id":"J005","name":"Bangles Set","category":"Bangles","price":42000,"description":"Decorative traditional wedding bangles.","image":"https://images.unsplash.com/photo-1611591437281-460bfbe1220a?w=700"},
    {"id":"J006","name":"Maang Tikka","category":"Accessories","price":12000,"description":"A classic bridal forehead ornament.","image":"https://images.unsplash.com/photo-1617038220319-276d3cfab638?w=700"}
]

QUIZ = [
    {"q":"Which ornament is traditionally worn around the waist?","options":["Vaddanam","Jhumka","Maang Tikka"],"answer":"Vaddanam"},
    {"q":"What is a Jhumka?","options":["An anklet","A traditional earring","A waist belt"],"answer":"A traditional earring"},
    {"q":"Which design often features temple motifs and deities?","options":["Temple jewelry","Plain chain","Sports watch"],"answer":"Temple jewelry"},
]

def current_user():
    return session.get("email")

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user():
            flash("Please log in first.", "warning")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def get_product(product_id):
    return next((p for p in PRODUCTS if p["id"] == product_id), None)

def user_items(table):
    response = table.query(
        KeyConditionExpression=Key("email").eq(current_user())
    )
    return response.get("Items", [])

@app.route("/")
def home():
    return render_template("index.html", products=PRODUCTS)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or not email or len(password) < 8:
            flash("Enter all details. Password must be at least 8 characters.", "danger")
            return render_template("register.html")
        try:
            users_table.put_item(
                Item={"email": email, "name": name,
                      "password_hash": generate_password_hash(password),
                      "coupon": "", "created_at": datetime.now(timezone.utc).isoformat()},
                ConditionExpression="attribute_not_exists(email)"
            )
            flash("Registration successful. Please log in.", "success")
            return redirect(url_for("login"))
        except ClientError as e:
            if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
                flash("This email is already registered.", "warning")
            else:
                app.logger.exception("Registration failed")
                flash("Could not register. Please try again.", "danger")
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        try:
            user = users_table.get_item(Key={"email": email}).get("Item")
            if user and check_password_hash(user["password_hash"], password):
                session.clear()
                session["email"] = email
                session["name"] = user["name"]
                return redirect(url_for("dashboard"))
        except ClientError:
            app.logger.exception("Login lookup failed")
        flash("Invalid email or password.", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have logged out.", "info")
    return redirect(url_for("home"))

@app.route("/dashboard")
@login_required
def dashboard():
    user = users_table.get_item(Key={"email": current_user()}).get("Item", {})
    orders = user_items(orders_table)
    return render_template("dashboard.html", user=user, orders=orders)

@app.route("/wishlist")
@login_required
def wishlist():
    items = user_items(wishlist_table)
    return render_template("wishlist.html", items=items, get_product=get_product)

@app.route("/wishlist/add/<product_id>", methods=["POST"])
@login_required
def add_wishlist(product_id):
    product = get_product(product_id)
    if not product:
        flash("Product not found.", "danger")
    else:
        wishlist_table.put_item(Item={"email": current_user(), "product_id": product_id})
        flash("Added to wishlist.", "success")
    return redirect(request.referrer or url_for("home"))

@app.route("/wishlist/remove/<product_id>", methods=["POST"])
@login_required
def remove_wishlist(product_id):
    wishlist_table.delete_item(Key={"email": current_user(), "product_id": product_id})
    flash("Removed from wishlist.", "info")
    return redirect(url_for("wishlist"))

@app.route("/cart")
@login_required
def cart():
    items = user_items(cart_table)
    detailed, total = [], 0
    for item in items:
        p = get_product(item["product_id"])
        if p:
            qty = int(item.get("quantity", 1))
            detailed.append({"product": p, "quantity": qty, "subtotal": p["price"] * qty})
            total += p["price"] * qty
    user = users_table.get_item(Key={"email": current_user()}).get("Item", {})
    coupon = user.get("coupon", "")
    discount = round(total * 0.10) if coupon == "SRIANANDHA10" else 0
    return render_template("cart.html", items=detailed, total=total, discount=discount,
                           final_total=total-discount, coupon=coupon)

@app.route("/cart/add/<product_id>", methods=["POST"])
@login_required
def add_cart(product_id):
    if not get_product(product_id):
        flash("Product not found.", "danger")
    else:
        key = {"email": current_user(), "product_id": product_id}
        old = cart_table.get_item(Key=key).get("Item")
        qty = int(old.get("quantity", 0)) + 1 if old else 1
        cart_table.put_item(Item={**key, "quantity": qty})
        flash("Added to cart.", "success")
    return redirect(request.referrer or url_for("home"))

@app.route("/cart/remove/<product_id>", methods=["POST"])
@login_required
def remove_cart(product_id):
    cart_table.delete_item(Key={"email": current_user(), "product_id": product_id})
    flash("Removed from cart.", "info")
    return redirect(url_for("cart"))

@app.route("/quiz", methods=["GET", "POST"])
@login_required
def quiz():
    if request.method == "POST":
        score = sum(1 for i, q in enumerate(QUIZ) if request.form.get(f"q{i}") == q["answer"])
        passed = score >= 2
        coupon = ""
        if passed:
            coupon = "SRIANANDHA10"
            users_table.update_item(
                Key={"email": current_user()},
                UpdateExpression="SET coupon = :c",
                ExpressionAttributeValues={":c": coupon}
            )
        return render_template("quiz_result.html", score=score, total=len(QUIZ), passed=passed, coupon=coupon)
    return render_template("quiz.html", questions=QUIZ)

@app.route("/checkout", methods=["POST"])
@login_required
def checkout():
    items = user_items(cart_table)
    if not items:
        flash("Your cart is empty.", "warning")
        return redirect(url_for("cart"))
    total = 0
    order_items = []
    for item in items:
        p = get_product(item["product_id"])
        if p:
            qty = int(item.get("quantity", 1))
            total += p["price"] * qty
            order_items.append({"product_id": p["id"], "name": p["name"], "quantity": qty, "unit_price": p["price"]})
    user = users_table.get_item(Key={"email": current_user()}).get("Item", {})
    coupon_used = user.get("coupon", "") == "SRIANANDHA10"
    discount = round(total * 0.10) if coupon_used else 0
    order_id = str(uuid.uuid4())
    orders_table.put_item(Item={
        "email": current_user(), "order_id": order_id,
        "items": order_items, "total": total, "discount": discount,
        "amount_payable": total-discount, "status": "Demo order placed",
        "created_at": datetime.now(timezone.utc).isoformat()
    })
    for item in items:
        cart_table.delete_item(Key={"email": current_user(), "product_id": item["product_id"]})
    flash(f"Demo order placed successfully. Order ID: {order_id}", "success")
    return redirect(url_for("dashboard"))

@app.errorhandler(500)
def server_error(error):
    app.logger.exception("Server error: %s", error)
    return "Something went wrong. Check the server logs.", 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
