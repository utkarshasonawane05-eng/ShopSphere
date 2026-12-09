
import os
import re
from functools import wraps
from dotenv import load_dotenv
from flask_wtf.csrf import CSRFProtect
from flask_wtf.csrf import CSRFError, validate_csrf
from wtforms.validators import ValidationError

from flask import (
    Flask, render_template, request,
    redirect, url_for, session, flash, abort
)

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from mysql.connector import Error
from db import get_db_connection

load_dotenv()

app = Flask(__name__)
# ==========================================
# CSRF SECURITY CONFIGURATION
# ==========================================

app.config["WTF_CSRF_ENABLED"] = True

app.config["WTF_CSRF_TIME_LIMIT"] = 3600

csrf = CSRFProtect(app)

app.secret_key = os.environ["SECRET_KEY"]

app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"


# ==========================================
# DATABASE CONNECTION
# ==========================================

def connect_db():
    connection = get_db_connection()

    if connection is None:
        raise Error("Database connection failed")

    connection.autocommit = False

    return connection


# ==========================================
# HOMEPAGE, SEARCH AND FILTER
# ==========================================

@app.route("/")
def home():

    search = request.args.get("search", "").strip()
    category = request.args.get("category", "").strip()
    sort = request.args.get("sort", "").strip()

    connection = connect_db()
    cursor = connection.cursor(dictionary=True)

    try:
        query = "SELECT * FROM products WHERE 1=1"
        params = []

        if search:
            query += """
                AND (name LIKE %s OR description LIKE %s)
            """

            params.extend([
                f"%{search}%",
                f"%{search}%"
            ])

        if category:
            query += " AND category = %s"
            params.append(category)

        if sort == "price_low":
            query += " ORDER BY price ASC"

        elif sort == "price_high":
            query += " ORDER BY price DESC"

        elif sort == "name":
            query += " ORDER BY name ASC"

        else:
            query += " ORDER BY id DESC"

        cursor.execute(query, tuple(params))
        products = cursor.fetchall()

        cursor.execute("""
            SELECT DISTINCT category
            FROM products
            WHERE category IS NOT NULL
            ORDER BY category
        """)

        categories = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "index.html",
        products=products,
        categories=categories,
        search=search,
        selected_category=category,
        selected_sort=sort
    )


# ==========================================
# USER REGISTRATION
# ==========================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get(
            "confirm_password", ""
        )

        if not all([name, email, password, confirm_password]):
            return render_template(
                "register.html",
                error="All fields are required!"
            )

        if len(name) > 100 or len(email) > 150 or "@" not in email:
            return render_template(
                "register.html",
                error="Please enter a valid name and email!"
            )

        if password != confirm_password:
            return render_template(
                "register.html",
                error="Passwords do not match!"
            )

        if len(password) < 8:
            return render_template(
                "register.html",
                error="Password must contain at least 8 characters!"
            )

        password_hash = generate_password_hash(password)

        connection = None
        cursor = None

        try:
            connection = connect_db()
            cursor = connection.cursor()

            cursor.execute(
                "SELECT id FROM users WHERE email = %s",
                (email,)
            )

            if cursor.fetchone():
                return render_template(
                    "register.html",
                    error="Email already registered!"
                )

            cursor.execute(
                """
                INSERT INTO users
                (name, email, password_hash, role)
                VALUES (%s, %s, %s, %s)
                """,
                (name, email, password_hash, "customer")
            )

            connection.commit()

            return render_template(
                "register.html",
                success="Account created successfully!"
            )

        except Error as e:

            if connection:
                connection.rollback()

            message = "Registration failed!"

            if e.errno == 1062:
                message = "Email already registered!"

            return render_template(
                "register.html",
                error=message
            )

        finally:

            if cursor:
                cursor.close()

            if connection:
                connection.close()

    return render_template("register.html")


# ==========================================
# USER LOGIN
# ==========================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            return render_template(
                "login.html",
                error="All fields are required!"
            )

        connection = None
        cursor = None

        try:
            connection = connect_db()
            cursor = connection.cursor(dictionary=True)

            cursor.execute(
                "SELECT * FROM users WHERE email = %s",
                (email,)
            )

            user = cursor.fetchone()

            if user and check_password_hash(
                user["password_hash"], password
            ):

                session.clear()

                session["user_id"] = user["id"]
                session["user_name"] = user["name"]
                session["user_email"] = user["email"]
                session["user_role"] = user["role"]

                # Temporary login debugging
                app.logger.warning(
                    "Login successful: user ID=%r, role=%r",
                    user["id"],
                    user["role"]
                )

                # Redirect admin to dashboard
                if user["role"] == "admin":
                    return redirect(
                        url_for("admin_dashboard")
                    )

                # Redirect customer to homepage
                return redirect(url_for("home"))

            return render_template(
                "login.html",
                error="Invalid email or password!"
            )

        except Error:

            app.logger.exception("Login database error")

            return render_template(
                "login.html",
                error="Login failed. Please try again!"
            )

        finally:

            if cursor:
                cursor.close()

            if connection:
                connection.close()

    return render_template("login.html")


# ==========================================
# USER LOGOUT
# ==========================================

@app.route("/logout", methods=["POST"])
def logout():

    session.clear()

    return redirect(url_for("login"))


# ==========================================
# ADD TO CART
# ==========================================

@app.route("/add_to_cart/<int:product_id>", methods=["POST"])
def add_to_cart(product_id):

    if not session.get("user_id"):
        return redirect(url_for("login"))

    user_id = session["user_id"]

    connection = None
    cursor = None

    try:
        connection = connect_db()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT stock FROM products
            WHERE id = %s FOR UPDATE
            """,
            (product_id,)
        )

        product = cursor.fetchone()

        if not product:
            flash("Product not found!", "error")
            return redirect(url_for("home"))

        cursor.execute(
            """
            SELECT id, quantity
            FROM cart
            WHERE user_id = %s AND product_id = %s
            FOR UPDATE
            """,
            (user_id, product_id)
        )

        cart_item = cursor.fetchone()

        current_quantity = (
            cart_item["quantity"] if cart_item else 0
        )

        if current_quantity + 1 > product["stock"]:
            flash("Not enough stock available!", "error")
            return redirect(url_for("home"))

        if cart_item:

            cursor.execute(
                """
                UPDATE cart
                SET quantity = quantity + 1
                WHERE id = %s AND user_id = %s
                """,
                (cart_item["id"], user_id)
            )

        else:

            cursor.execute(
                """
                INSERT INTO cart
                (user_id, product_id, quantity)
                VALUES (%s, %s, %s)
                """,
                (user_id, product_id, 1)
            )

        connection.commit()

        flash("Product added to cart!", "success")

    except Error:

        if connection:
            connection.rollback()

        flash("Unable to add product to cart!", "error")

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()

    return redirect(url_for("home"))


# ==========================================
# FETCH CART ITEMS
# ==========================================

def get_cart_items(cursor, user_id, lock=False):

    query = """
        SELECT
            cart.id AS cart_id,
            cart.product_id,
            cart.quantity,
            products.name,
            products.description,
            products.price,
            products.image,
            products.stock,
            (products.price * cart.quantity) AS subtotal

        FROM cart

        JOIN products
        ON cart.product_id = products.id

        WHERE cart.user_id = %s

        ORDER BY cart.product_id
    """

    if lock:
        query += " FOR UPDATE"

    cursor.execute(query, (user_id,))

    return cursor.fetchall()


# ==========================================
# VIEW SHOPPING CART
# ==========================================

@app.route("/cart")
def view_cart():

    if not session.get("user_id"):
        return redirect(url_for("login"))

    connection = connect_db()
    cursor = connection.cursor(dictionary=True)

    try:
        cart_items = get_cart_items(
            cursor,
            session["user_id"]
        )

        total = sum(
            item["subtotal"] for item in cart_items
        )

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "cart.html",
        cart_items=cart_items,
        total=total
    )


# ==========================================
# UPDATE CART QUANTITY
# ==========================================

@app.route("/update_cart/<int:cart_id>", methods=["POST"])
def update_cart(cart_id):

    if not session.get("user_id"):
        return redirect(url_for("login"))

    quantity = request.form.get("quantity", type=int)

    if quantity is None or quantity < 1:
        flash("Invalid quantity!", "error")
        return redirect(url_for("view_cart"))

    connection = None
    cursor = None

    try:
        connection = connect_db()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT products.stock
            FROM cart

            JOIN products
            ON cart.product_id = products.id

            WHERE cart.id = %s AND cart.user_id = %s

            FOR UPDATE
            """,
            (cart_id, session["user_id"])
        )

        item = cursor.fetchone()

        if not item:
            flash("Cart item not found!", "error")

        elif quantity > item["stock"]:
            flash(
                "Quantity exceeds available stock!",
                "error"
            )

        else:

            cursor.execute(
                """
                UPDATE cart
                SET quantity = %s
                WHERE id = %s AND user_id = %s
                """,
                (quantity, cart_id, session["user_id"])
            )

            connection.commit()

            flash("Cart updated successfully!", "success")

    except Error:

        if connection:
            connection.rollback()

        flash("Unable to update cart!", "error")

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()

    return redirect(url_for("view_cart"))


# ==========================================
# REMOVE PRODUCT FROM CART
# ==========================================

@app.route("/remove_from_cart/<int:cart_id>", methods=["POST"])
def remove_from_cart(cart_id):

    if not session.get("user_id"):
        return redirect(url_for("login"))

    connection = None
    cursor = None

    try:
        connection = connect_db()
        cursor = connection.cursor()

        cursor.execute(
            """
            DELETE FROM cart
            WHERE id = %s AND user_id = %s
            """,
            (cart_id, session["user_id"])
        )

        removed = cursor.rowcount

        connection.commit()

        if removed:
            flash("Product removed from cart!", "success")

        else:
            flash("Cart item not found!", "error")

    except Error:

        if connection:
            connection.rollback()

        flash("Unable to remove product!", "error")

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()

    return redirect(url_for("view_cart"))


# ==========================================
# CHECKOUT AND PLACE ORDER
# ==========================================

@app.route("/checkout", methods=["GET", "POST"])
def checkout():

    if not session.get("user_id"):
        return redirect(url_for("login"))

    user_id = session["user_id"]

    connection = None
    cursor = None

    try:
        connection = connect_db()
        cursor = connection.cursor(dictionary=True)

        cart_items = get_cart_items(
            cursor,
            user_id,
            lock=(request.method == "POST")
        )

        if not cart_items:
            flash("Your cart is empty!", "error")
            return redirect(url_for("view_cart"))

        total = sum(
            item["subtotal"] for item in cart_items
        )

        if request.method == "POST":

            customer_name = request.form.get(
                "customer_name", ""
            ).strip()

            phone = request.form.get(
                "phone", ""
            ).strip()

            shipping_address = request.form.get(
                "shipping_address", ""
            ).strip()

            city = request.form.get(
                "city", ""
            ).strip()

            state = request.form.get(
                "state", ""
            ).strip()

            pincode = request.form.get(
                "pincode", ""
            ).strip()

            payment_method = "Cash on Delivery"

            if not all([
                customer_name,
                phone,
                shipping_address,
                city,
                state,
                pincode
            ]):

                flash(
                    "Please fill all delivery details!",
                    "error"
                )

                return redirect(url_for("checkout"))

            if (
                len(customer_name) > 100
                or len(city) > 100
                or len(state) > 100
                or len(shipping_address) > 1000
            ):

                flash(
                    "Delivery details are too long!",
                    "error"
                )

                return redirect(url_for("checkout"))

            if not re.fullmatch(r"[6-9][0-9]{9}", phone):

                flash(
                    "Enter a valid 10-digit mobile number!",
                    "error"
                )

                return redirect(url_for("checkout"))

            if not re.fullmatch(r"[1-9][0-9]{5}", pincode):

                flash(
                    "Enter a valid 6-digit PIN code!",
                    "error"
                )

                return redirect(url_for("checkout"))

            # Validate product stock

            for item in cart_items:

                if item["quantity"] > item["stock"]:

                    flash(
                        f"Insufficient stock for {item['name']}!",
                        "error"
                    )

                    return redirect(url_for("view_cart"))

            # Create order

            cursor.execute(
                """
                INSERT INTO orders
                (
                    user_id,
                    total_amount,
                    shipping_address,
                    status,
                    customer_name,
                    phone,
                    city,
                    state,
                    pincode,
                    payment_method
                )
                VALUES
                (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    user_id,
                    total,
                    shipping_address,
                    "Pending",
                    customer_name,
                    phone,
                    city,
                    state,
                    pincode,
                    payment_method
                )
            )

            order_id = cursor.lastrowid

            # Save order items and reduce stock

            for item in cart_items:

                cursor.execute(
                    """
                    INSERT INTO order_items
                    (order_id, product_id, quantity, price)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (
                        order_id,
                        item["product_id"],
                        item["quantity"],
                        item["price"]
                    )
                )

                cursor.execute(
                    """
                    UPDATE products
                    SET stock = stock - %s
                    WHERE id = %s AND stock >= %s
                    """,
                    (
                        item["quantity"],
                        item["product_id"],
                        item["quantity"]
                    )
                )

                if cursor.rowcount != 1:

                    connection.rollback()

                    flash(
                        "Product stock has changed!",
                        "error"
                    )

                    return redirect(url_for("view_cart"))

            # Clear purchased cart items

            for item in cart_items:

                cursor.execute(
                    """
                    DELETE FROM cart
                    WHERE id = %s AND user_id = %s
                    """,
                    (item["cart_id"], user_id)
                )

            # Save complete transaction

            connection.commit()

            return redirect(
                url_for(
                    "order_success",
                    order_id=order_id
                )
            )

        return render_template(
            "checkout.html",
            cart_items=cart_items,
            total=total
        )

    except Error:

        if connection:
            connection.rollback()

        app.logger.exception("Checkout failed")

        flash(
            "Unable to complete your order. Please try again!",
            "error"
        )

        return redirect(url_for("view_cart"))

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()


# ==========================================
# ORDER SUCCESS
# ==========================================

@app.route("/order_success/<int:order_id>")
def order_success(order_id):

    if not session.get("user_id"):
        return redirect(url_for("login"))

    connection = connect_db()
    cursor = connection.cursor(dictionary=True)

    try:

        cursor.execute(
            """
            SELECT *
            FROM orders
            WHERE id = %s AND user_id = %s
            """,
            (order_id, session["user_id"])
        )

        order = cursor.fetchone()

    finally:
        cursor.close()
        connection.close()

    if not order:
        abort(404)

    return render_template(
        "order_success.html",
        order=order
    )


# ==========================================
# MY ORDERS
# ==========================================

@app.route("/orders")
def my_orders():

    if not session.get("user_id"):
        return redirect(url_for("login"))

    connection = connect_db()
    cursor = connection.cursor(dictionary=True)

    try:

        cursor.execute(
            """
            SELECT *
            FROM orders
            WHERE user_id = %s
            ORDER BY order_date DESC, id DESC
            """,
            (session["user_id"],)
        )

        orders = cursor.fetchall()

        for order in orders:

            cursor.execute(
                """
                SELECT
                    order_items.quantity,
                    order_items.price,
                    products.name,
                    products.image,
                    (
                        order_items.quantity *
                        order_items.price
                    ) AS subtotal

                FROM order_items

                LEFT JOIN products
                ON order_items.product_id = products.id

                WHERE order_items.order_id = %s
                """,
                (order["id"],)
            )

            order["items"] = cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

    return render_template(
        "orders.html",
        orders=orders
    )


# ==========================================
# ADMIN AUTHENTICATION AND ACCESS PROTECTION
# ==========================================

def admin_required(function):

    @wraps(function)
    def decorated_function(*args, **kwargs):

        # Temporary session debugging

        app.logger.warning(
            "Session user ID: %r",
            session.get("user_id")
        )

        app.logger.warning(
            "Session role: %r",
            session.get("user_role")
        )

        if not session.get("user_id"):

            app.logger.warning("No active login session")

            return redirect(url_for("login"))

        connection = connect_db()

        try:

            cursor = connection.cursor(dictionary=True)

            try:

                # Verify active database connection

                cursor.execute("""
                    SELECT
                        DATABASE() AS db,
                        @@hostname AS server,
                        @@port AS port
                """)

                database_info = cursor.fetchone()

                app.logger.warning(
                    "Database connection: %r",
                    database_info
                )

                # Verify actual user role from MySQL

                cursor.execute(
                    """
                    SELECT id, role
                    FROM users
                    WHERE id = %s
                    """,
                    (session["user_id"],)
                )

                user = cursor.fetchone()

                app.logger.warning(
                    "Database user: %r",
                    user
                )

            finally:
                cursor.close()

        finally:
            connection.close()

        # Prevent unauthorized access

        if not user or user["role"] != "admin":

            app.logger.warning(
                "ADMIN ACCESS DENIED"
            )

            abort(403)

        app.logger.warning(
            "ADMIN ACCESS GRANTED"
        )

        return function(*args, **kwargs)

    return decorated_function


# ==========================================
# ADMIN DASHBOARD
# ==========================================

@app.route("/admin")
@admin_required
def admin_dashboard():

    connection = connect_db()

    try:

        cursor = connection.cursor(dictionary=True)

        try:

            # Total products

            cursor.execute("""
                SELECT COUNT(*) AS total
                FROM products
            """)

            total_products = cursor.fetchone()["total"]

            # Total customers

            cursor.execute("""
                SELECT COUNT(*) AS total
                FROM users
                WHERE role = 'customer'
            """)

            total_customers = cursor.fetchone()["total"]

            # Total orders

            cursor.execute("""
                SELECT COUNT(*) AS total
                FROM orders
            """)

            total_orders = cursor.fetchone()["total"]

            # Total revenue from delivered orders

            cursor.execute("""
                SELECT COALESCE(SUM(total_amount), 0) AS total
                FROM orders
                WHERE status = 'Delivered'
            """)

            total_revenue = cursor.fetchone()["total"]

            # Pending orders

            cursor.execute("""
                SELECT COUNT(*) AS total
                FROM orders
                WHERE status = 'Pending'
            """)

            pending_orders = cursor.fetchone()["total"]

            # Total available stock

            cursor.execute("""
                SELECT COALESCE(SUM(stock), 0) AS total
                FROM products
            """)

            total_stock = cursor.fetchone()["total"]

            # Low-stock products

            cursor.execute("""
                SELECT id, name, stock, category
                FROM products
                WHERE stock <= 10
                ORDER BY stock ASC, id ASC
            """)

            low_stock_products = cursor.fetchall()

            # Recent orders

            cursor.execute("""
                SELECT
                    orders.id,
                    orders.customer_name,
                    orders.total_amount,
                    orders.status,
                    orders.payment_method,
                    orders.order_date,
                    users.email

                FROM orders

                JOIN users
                ON orders.user_id = users.id

                ORDER BY
                    orders.order_date DESC,
                    orders.id DESC

                LIMIT 10
            """)

            recent_orders = cursor.fetchall()

            # Order status statistics

            cursor.execute("""
                SELECT status, COUNT(*) AS total
                FROM orders
                GROUP BY status
            """)

            order_statistics = cursor.fetchall()

        finally:
            cursor.close()

    finally:
        connection.close()

    return render_template(
        "admin_dashboard.html",
        total_products=total_products,
        total_customers=total_customers,
        total_orders=total_orders,
        total_revenue=total_revenue,
        pending_orders=pending_orders,
        total_stock=total_stock,
        low_stock_products=low_stock_products,
        recent_orders=recent_orders,
        order_statistics=order_statistics
    )


# ==========================================
# RUN FLASK APPLICATION
# ==========================================


# ==========================================
# ADMIN - ADD NEW PRODUCT
# ==========================================

@app.route("/admin/add_product", methods=["GET", "POST"])
@admin_required
def add_product():

    from decimal import Decimal, InvalidOperation

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()
        price_input = request.form.get("price", "").strip()
        stock_input = request.form.get("stock", "").strip()
        category = request.form.get("category", "").strip()
        image = request.form.get("image", "").strip()

        # Validate required fields

        if not all([
            name, description, price_input,
            stock_input, category, image
        ]):

            flash("All fields are required!", "error")
            return redirect(url_for("add_product"))

        # Validate price and stock

        try:

            price = Decimal(price_input)
            stock = int(stock_input)

            if not price.is_finite():
                raise ValueError

            if price <= 0 or price > Decimal("99999999.99"):
                raise ValueError

            if price != price.quantize(Decimal("0.01")):
                raise ValueError

            if stock < 0 or stock > 2147483647:
                raise ValueError

        except (ValueError, InvalidOperation):

            flash("Enter valid price and stock!", "error")
            return redirect(url_for("add_product"))

        # Validate image filename

        if not re.fullmatch(
            r"[A-Za-z0-9_-]+\.(jpg|jpeg|png|webp)",
            image,
            re.IGNORECASE
        ):

            flash("Invalid image filename!", "error")
            return redirect(url_for("add_product"))

        image_path = os.path.join(
            app.static_folder,
            "nimages",
            image
        )

        if not os.path.isfile(image_path):

            flash(
                "Image not found in static/nimages!",
                "error"
            )

            return redirect(url_for("add_product"))

        connection = None
        cursor = None

        try:

            connection = connect_db()
            cursor = connection.cursor()

            cursor.execute(
                """
                INSERT INTO products
                (
                    name,
                    description,
                    price,
                    stock,
                    category,
                    image
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    name,
                    description,
                    price,
                    stock,
                    category,
                    image
                )
            )

            connection.commit()

            flash(
                "Product added successfully!",
                "success"
            )

            return redirect(url_for("add_product"))

        except Error:

            if connection:
                connection.rollback()

            app.logger.exception("Add product failed")

            flash("Unable to add product!", "error")

        finally:

            if cursor:
                cursor.close()

            if connection:
                connection.close()

    return render_template("add_product.html")



# ==========================================
# ADMIN - MANAGE PRODUCTS
# ==========================================

@app.route("/admin/products")
@admin_required
def manage_products():

    connection = None
    cursor = None

    try:

        connection = connect_db()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT
                id,
                name,
                description,
                price,
                stock,
                category,
                image
            FROM products
            ORDER BY id DESC
        """)

        products = cursor.fetchall()

        return render_template(
            "manage_products.html",
            products=products
        )

    except Error:

        app.logger.exception("Unable to fetch products")

        flash(
            "Unable to load products. Please try again!",
            "error"
        )

        return redirect(url_for("admin_dashboard"))

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()

# ==========================================
# ADMIN - EDIT PRODUCT
# ==========================================

@app.route(
    "/admin/edit_product/<int:product_id>",
    methods=["GET", "POST"]
)
@admin_required
def edit_product(product_id):

    from decimal import Decimal, InvalidOperation

    connection = None
    cursor = None

    try:

        connection = connect_db()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            "SELECT * FROM products WHERE id = %s",
            (product_id,)
        )

        product = cursor.fetchone()

        if not product:

            flash("Product not found!", "error")

            return redirect(
                url_for("manage_products")
            )

        if request.method == "POST":

            name = request.form.get(
                "name", ""
            ).strip()

            description = request.form.get(
                "description", ""
            ).strip()

            price_input = request.form.get(
                "price", ""
            ).strip()

            stock_input = request.form.get(
                "stock", ""
            ).strip()

            category = request.form.get(
                "category", ""
            ).strip()

            image = request.form.get(
                "image", ""
            ).strip()

            # Validate required fields

            if not all([
                name,
                description,
                price_input,
                stock_input,
                category,
                image
            ]):

                flash(
                    "All fields are required!",
                    "error"
                )

                return redirect(
                    url_for(
                        "edit_product",
                        product_id=product_id
                    )
                )

            # Validate price and stock

            try:

                price = Decimal(price_input)
                stock = int(stock_input)

                if not price.is_finite():
                    raise ValueError

                if price <= 0:
                    raise ValueError

                if price > Decimal("99999999.99"):
                    raise ValueError

                if price != price.quantize(
                    Decimal("0.01")
                ):
                    raise ValueError

                if stock < 0 or stock > 2147483647:
                    raise ValueError

            except (ValueError, InvalidOperation):

                flash(
                    "Enter valid price and stock!",
                    "error"
                )

                return redirect(
                    url_for(
                        "edit_product",
                        product_id=product_id
                    )
                )

            # Validate image filename

            if not re.fullmatch(
                r"[A-Za-z0-9_-]+\.(jpg|jpeg|png|webp)",
                image,
                re.IGNORECASE
            ):

                flash(
                    "Invalid image filename!",
                    "error"
                )

                return redirect(
                    url_for(
                        "edit_product",
                        product_id=product_id
                    )
                )

            image_path = os.path.join(
                app.static_folder,
                "nimages",
                image
            )

            if not os.path.isfile(image_path):

                flash(
                    "Image not found in static/nimages!",
                    "error"
                )

                return redirect(
                    url_for(
                        "edit_product",
                        product_id=product_id
                    )
                )

            # Update product in MySQL

            cursor.execute(
                """
                UPDATE products
                SET
                    name = %s,
                    description = %s,
                    price = %s,
                    stock = %s,
                    category = %s,
                    image = %s
                WHERE id = %s
                """,
                (
                    name,
                    description,
                    price,
                    stock,
                    category,
                    image,
                    product_id
                )
            )

            connection.commit()

            flash(
                "Product updated successfully!",
                "success"
            )

            return redirect(
                url_for("manage_products")
            )

        return render_template(
            "edit_product.html",
            product=product
        )

    except Error:

        if connection:
            connection.rollback()

        app.logger.exception(
            "Unable to update product"
        )

        flash(
            "Unable to update product!",
            "error"
        )

        return redirect(
            url_for("manage_products")
        )

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()
            
            

# ==========================================
# ADMIN - DELETE PRODUCT
# ==========================================

@app.route(
    "/admin/delete_product/<int:product_id>",
    methods=["POST"]
)
@admin_required
def delete_product(product_id):

    connection = None
    cursor = None

    try:

        connection = connect_db()
        cursor = connection.cursor(dictionary=True)

        # Check whether product exists

        cursor.execute(
            """
            SELECT id, name
            FROM products
            WHERE id = %s
            FOR UPDATE
            """,
            (product_id,)
        )

        product = cursor.fetchone()

        if not product:

            flash("Product not found!", "error")

            return redirect(
                url_for("manage_products")
            )

        # Protect existing customer orders

        cursor.execute(
            """
            SELECT COUNT(*) AS total
            FROM order_items
            WHERE product_id = %s
            """,
            (product_id,)
        )

        order_count = cursor.fetchone()["total"]

        if order_count > 0:

            flash(
                "Cannot delete this product because "
                "it is associated with existing orders!",
                "error"
            )

            return redirect(
                url_for("manage_products")
            )

        # Remove product from shopping carts

        cursor.execute(
            """
            DELETE FROM cart
            WHERE product_id = %s
            """,
            (product_id,)
        )

        # Delete product from database

        cursor.execute(
            """
            DELETE FROM products
            WHERE id = %s
            """,
            (product_id,)
        )

        connection.commit()

        flash(
            "Product deleted successfully!",
            "success"
        )

    except Error:

        if connection:
            connection.rollback()

        app.logger.exception(
            "Unable to delete product"
        )

        flash(
            "Unable to delete product!",
            "error"
        )

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()

    return redirect(
        url_for("manage_products")
    )


# ==========================================
# ADMIN - MANAGE CUSTOMER ORDERS
# ==========================================

@app.route("/admin/orders")
@admin_required
def admin_orders():

    connection = None
    cursor = None

    try:

        connection = connect_db()
        cursor = connection.cursor(dictionary=True)

        # Fetch all customer orders

        cursor.execute("""
            SELECT
                orders.id,
                orders.user_id,
                orders.customer_name,
                orders.phone,
                orders.shipping_address,
                orders.city,
                orders.state,
                orders.pincode,
                orders.total_amount,
                orders.payment_method,
                orders.status,
                orders.order_date,
                users.email

            FROM orders

            JOIN users
            ON orders.user_id = users.id

            ORDER BY
                orders.order_date DESC,
                orders.id DESC
        """)

        orders = cursor.fetchall()

        # Total orders

        total_orders = len(orders)

        # Initialize order statistics

        pending_orders = 0
        confirmed_orders = 0
        shipped_orders = 0
        delivered_orders = 0
        cancelled_orders = 0

        # Calculate order statistics

        for order in orders:

            if order["status"] == "Pending":

                pending_orders += 1

            elif order["status"] == "Confirmed":

                confirmed_orders += 1

            elif order["status"] == "Shipped":

                shipped_orders += 1

            elif order["status"] == "Delivered":

                delivered_orders += 1

            elif order["status"] == "Cancelled":

                cancelled_orders += 1

        return render_template(
            "admin_orders.html",
            orders=orders,
            total_orders=total_orders,
            pending_orders=pending_orders,
            confirmed_orders=confirmed_orders,
            shipped_orders=shipped_orders,
            delivered_orders=delivered_orders,
            cancelled_orders=cancelled_orders
        )

    except Error:

        app.logger.exception(
            "Unable to fetch customer orders"
        )

        flash(
            "Unable to load customer orders!",
            "error"
        )

        return redirect(
            url_for("admin_dashboard")
        )

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()


# ==========================================
# ADMIN - VIEW ORDER DETAILS
# ==========================================

@app.route("/admin/orders/<int:order_id>")
@admin_required
def admin_order_details(order_id):

    connection = None
    cursor = None

    try:

        connection = connect_db()
        cursor = connection.cursor(dictionary=True)

        # Fetch customer order information

        cursor.execute(
            """
            SELECT
                orders.*,
                users.email

            FROM orders

            JOIN users
            ON orders.user_id = users.id

            WHERE orders.id = %s
            """,
            (order_id,)
        )

        order = cursor.fetchone()

        # Check whether order exists

        if not order:

            flash(
                "Order not found!",
                "error"
            )

            return redirect(
                url_for("admin_orders")
            )

        # Fetch purchased products

        cursor.execute(
            """
            SELECT
                order_items.id,
                order_items.product_id,
                order_items.quantity,
                order_items.price,
                products.name,
                products.image,

                (
                    order_items.quantity *
                    order_items.price
                ) AS subtotal

            FROM order_items

            LEFT JOIN products
            ON order_items.product_id = products.id

            WHERE order_items.order_id = %s

            ORDER BY order_items.id
            """,
            (order_id,)
        )

        order_items = cursor.fetchall()

        # Display order details page

        return render_template(
            "admin_order_details.html",
            order=order,
            order_items=order_items
        )

    except Error:

        app.logger.exception(
            "Unable to fetch order details"
        )

        flash(
            "Unable to load order details!",
            "error"
        )

        return redirect(
            url_for("admin_orders")
        )

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()

# ==========================================
# ADMIN - UPDATE ORDER STATUS
# ==========================================

@app.route(
    "/admin/orders/update/<int:order_id>",
    methods=["GET", "POST"]
)
@admin_required
def update_order_status(order_id):
    


    connection = None
    cursor = None

    # Allowed order status transitions

    allowed_transitions = {
        "Pending": ["Confirmed", "Cancelled"],
        "Confirmed": ["Shipped", "Cancelled"],
        "Shipped": ["Delivered"],
        "Delivered": [],
        "Cancelled": []
    }

    # Protect this route during the staged CSRF migration.
    # Global validation will be enabled after all forms are audited.
    if request.method == "POST":
        try:
            validate_csrf(request.form.get("csrf_token"))
        except ValidationError as error:
            raise CSRFError(str(error)) from error

    try:

        connection = connect_db()

        cursor = connection.cursor(
            dictionary=True
        )

        # Fetch order information

        query = """
            SELECT
                orders.*,
                users.email

            FROM orders

            JOIN users
            ON orders.user_id = users.id

            WHERE orders.id = %s
        """

        # Lock order during status update

        if request.method == "POST":

            query += " FOR UPDATE"

        cursor.execute(
            query,
            (order_id,)
        )

        order = cursor.fetchone()

        # Check whether order exists

        if not order:

            flash(
                "Order not found!",
                "error"
            )

            return redirect(
                url_for("admin_orders")
            )

        current_status = order["status"]

        allowed_statuses = (
            allowed_transitions.get(
                current_status, []
            )
        )

        # Process status update

        if request.method == "POST":

            new_status = request.form.get(
                "status", ""
            ).strip()

            # Validate status transition

            if new_status not in allowed_statuses:

                connection.rollback()

                flash(
                    "Invalid order status change!",
                    "error"
                )

                return redirect(
                    url_for(
                        "update_order_status",
                        order_id=order_id
                    )
                )

            # Restore stock if order is cancelled

            if new_status == "Cancelled":

                cursor.execute(
                    """
                    SELECT
                        product_id,
                        quantity

                    FROM order_items

                    WHERE order_id = %s

                    ORDER BY product_id

                    FOR UPDATE
                    """,
                    (order_id,)
                )

                purchased_items = cursor.fetchall()

                if not purchased_items:

                    connection.rollback()

                    flash(
                        "Order items not found!",
                        "error"
                    )

                    return redirect(
                        url_for("admin_orders")
                    )

                for item in purchased_items:

                    cursor.execute(
                        """
                        UPDATE products

                        SET stock = stock + %s

                        WHERE id = %s
                        """,
                        (
                            item["quantity"],
                            item["product_id"]
                        )
                    )

                    if cursor.rowcount != 1:

                        connection.rollback()

                        flash(
                            "Unable to restore product stock!",
                            "error"
                        )

                        return redirect(
                            url_for("admin_orders")
                        )

            # Update order status

            cursor.execute(
                """
                UPDATE orders

                SET status = %s

                WHERE id = %s
                AND status = %s
                """,
                (
                    new_status,
                    order_id,
                    current_status
                )
            )

            if cursor.rowcount != 1:

                connection.rollback()

                flash(
                    "Order status could not be updated!",
                    "error"
                )

                return redirect(
                    url_for("admin_orders")
                )

            # Save all database changes

            connection.commit()

            if new_status == "Cancelled":

                flash(
                    "Order cancelled successfully! "
                    "Product stock has been restored.",
                    "success"
                )

            else:

                flash(
                    f"Order #{order_id} updated "
                    f"to {new_status} successfully!",
                    "success"
                )

            return redirect(
                url_for("admin_orders")
            )

        # Display update status page

        return render_template(
            "update_order_status.html",
            order=order,
            allowed_statuses=allowed_statuses
        )

    except Error:

        if connection:

            connection.rollback()

        app.logger.exception(
            "Unable to update order status"
        )

        flash(
            "Unable to update order status. "
            "Please try again!",
            "error"
        )

        return redirect(
            url_for("admin_orders")
        )

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()



# ==========================================
# ADMIN - CUSTOMER MANAGEMENT
# ==========================================

@app.route("/admin/customers")
@admin_required
def admin_customers():

    connection = None
    cursor = None

    try:

        connection = connect_db()

        cursor = connection.cursor(
            dictionary=True
        )

        # Get customer search input

        search = request.args.get(
            "search", ""
        ).strip()

        # Fetch customer statistics

        cursor.execute(
            """
            SELECT

                COUNT(*) AS total_customers,

                COALESCE(
                    SUM(
                        CASE WHEN EXISTS (
                            SELECT 1
                            FROM orders
                            WHERE orders.user_id = users.id
                        )
                        THEN 1 ELSE 0 END
                    ), 0
                ) AS active_customers

            FROM users

            WHERE role = 'customer'
            """
        )

        statistics = cursor.fetchone()

        total_customers = (
            statistics["total_customers"]
        )

        active_customers = (
            statistics["active_customers"]
        )

        inactive_customers = (
            total_customers - active_customers
        )

        # Calculate delivered order value

        cursor.execute(
            """
            SELECT
                COALESCE(
                    SUM(orders.total_amount), 0
                ) AS total_revenue

            FROM orders

            JOIN users
            ON orders.user_id = users.id

            WHERE users.role = 'customer'
            AND orders.status = 'Delivered'
            """
        )

        revenue = cursor.fetchone()

        total_customer_revenue = (
            revenue["total_revenue"]
        )

        # Fetch registered customers

        query = """
            SELECT

                users.id,
                users.name,
                users.email,
                users.created_at,

                COUNT(orders.id) AS total_orders,

                COALESCE(
                    SUM(
                        CASE
                            WHEN orders.status = 'Delivered'
                            THEN 1
                            ELSE 0
                        END
                    ), 0
                ) AS delivered_orders,

                COALESCE(
                    SUM(
                        CASE
                            WHEN orders.status = 'Delivered'
                            THEN orders.total_amount
                            ELSE 0
                        END
                    ), 0
                ) AS total_spent

            FROM users

            LEFT JOIN orders
            ON users.id = orders.user_id

            WHERE users.role = 'customer'
        """

        parameters = []

        # Search customers by name or email

        if search:

            query += """
                AND (
                    users.name LIKE %s
                    OR users.email LIKE %s
                )
            """

            search_value = f"%{search}%"

            parameters.extend(
                [search_value, search_value]
            )

        # Group customer purchase information

        query += """
            GROUP BY
                users.id,
                users.name,
                users.email,
                users.created_at

            ORDER BY
                users.created_at DESC,
                users.id DESC
        """

        cursor.execute(
            query,
            tuple(parameters)
        )

        customers = cursor.fetchall()

        # Display customer management page

        return render_template(
            "admin_customers.html",

            customers=customers,

            total_customers=total_customers,

            active_customers=active_customers,

            inactive_customers=inactive_customers,

            total_customer_revenue=total_customer_revenue,

            search=search
        )

    except Error:

        app.logger.exception(
            "Unable to fetch customer information"
        )

        flash(
            "Unable to load customer information!",
            "error"
        )

        return redirect(
            url_for("admin_dashboard")
        )

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()


# ==========================================
# ADMIN - INDIVIDUAL CUSTOMER DETAILS
# ==========================================

@app.route("/admin/customers/<int:customer_id>")
@admin_required
def admin_customer_details(customer_id):

    connection = None
    cursor = None

    try:

        connection = connect_db()

        cursor = connection.cursor(
            dictionary=True
        )

        # Fetch customer profile

        cursor.execute(
            """
            SELECT
                id,
                name,
                email,
                role,
                created_at

            FROM users

            WHERE id = %s
            AND role = 'customer'
            """,
            (customer_id,)
        )

        customer = cursor.fetchone()

        # Check whether customer exists

        if not customer:

            flash(
                "Customer not found!",
                "error"
            )

            return redirect(
                url_for("admin_customers")
            )

        # Fetch customer order history

        cursor.execute(
            """
            SELECT
                id,
                user_id,
                customer_name,
                phone,
                shipping_address,
                city,
                state,
                pincode,
                total_amount,
                payment_method,
                status,
                order_date

            FROM orders

            WHERE user_id = %s

            ORDER BY
                order_date DESC,
                id DESC
            """,
            (customer_id,)
        )

        orders = cursor.fetchall()

        # Initialize customer statistics

        from decimal import Decimal

        total_orders = len(orders)

        total_spent = Decimal("0.00")

        pending_orders = 0

        confirmed_orders = 0

        shipped_orders = 0

        delivered_orders = 0

        cancelled_orders = 0

        # Calculate customer statistics

        for order in orders:

            if order["status"] == "Pending":

                pending_orders += 1

            elif order["status"] == "Confirmed":

                confirmed_orders += 1

            elif order["status"] == "Shipped":

                shipped_orders += 1

            elif order["status"] == "Delivered":

                delivered_orders += 1

                total_spent += order["total_amount"]

            elif order["status"] == "Cancelled":

                cancelled_orders += 1

        # Display customer details page

        return render_template(
            "admin_customer_details.html",

            customer=customer,

            orders=orders,

            total_orders=total_orders,

            total_spent=total_spent,

            pending_orders=pending_orders,

            confirmed_orders=confirmed_orders,

            shipped_orders=shipped_orders,

            delivered_orders=delivered_orders,

            cancelled_orders=cancelled_orders
        )

    except Error:

        app.logger.exception(
            "Unable to fetch customer details"
        )

        flash(
            "Unable to load customer details!",
            "error"
        )

        return redirect(
            url_for("admin_customers")
        )

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()

# ==========================================
# ADMIN - ADVANCED SALES ANALYTICS
# ==========================================

@app.route("/admin/analytics")
@admin_required
def admin_analytics():

    from datetime import date

    connection = None
    cursor = None

    try:

        connection = connect_db()

        cursor = connection.cursor(
            dictionary=True
        )

        # ==================================
        # 1. ORDER AND REVENUE STATISTICS
        # ==================================

        cursor.execute(
            """
            SELECT

                COUNT(*) AS total_orders,

                COALESCE(
                    SUM(
                        CASE
                            WHEN status = 'Delivered'
                            THEN total_amount
                            ELSE 0
                        END
                    ), 0
                ) AS total_revenue,

                COALESCE(
                    SUM(
                        CASE
                            WHEN status = 'Delivered'
                            THEN 1
                            ELSE 0
                        END
                    ), 0
                ) AS delivered_orders,

                COALESCE(
                    SUM(
                        CASE
                            WHEN status = 'Cancelled'
                            THEN 1
                            ELSE 0
                        END
                    ), 0
                ) AS cancelled_orders

            FROM orders
            """
        )

        statistics = cursor.fetchone()

        total_orders = int(
            statistics["total_orders"]
        )

        total_revenue = float(
            statistics["total_revenue"]
        )

        delivered_orders = int(
            statistics["delivered_orders"]
        )

        cancelled_orders = int(
            statistics["cancelled_orders"]
        )

        # Average delivered order value

        average_order_value = (
            total_revenue / delivered_orders
            if delivered_orders > 0
            else 0
        )

        # Order completion rate

        completion_rate = (
            delivered_orders / total_orders * 100
            if total_orders > 0
            else 0
        )

        # Order cancellation rate

        cancellation_rate = (
            cancelled_orders / total_orders * 100
            if total_orders > 0
            else 0
        )

        # ==================================
        # 2. TOTAL UNITS SOLD
        # ==================================

        cursor.execute(
            """
            SELECT

                COALESCE(
                    SUM(order_items.quantity), 0
                ) AS total_units_sold

            FROM order_items

            JOIN orders
            ON order_items.order_id = orders.id

            WHERE orders.status = 'Delivered'
            """
        )

        units_result = cursor.fetchone()

        total_units_sold = int(
            units_result["total_units_sold"]
        )

        # ==================================
        # 3. MONTHLY SALES - LAST 12 MONTHS
        # ==================================

        today = date.today()

        month_list = []

        for offset in range(11, -1, -1):

            month_number = (
                today.year * 12
                + today.month - 1
                - offset
            )

            year = month_number // 12

            month = month_number % 12 + 1

            month_list.append(
                date(year, month, 1)
            )

        start_date = month_list[0]

        next_month_number = (
            today.year * 12 + today.month
        )

        end_date = date(
            next_month_number // 12,
            next_month_number % 12 + 1,
            1
        )

        cursor.execute(
            """
            SELECT

                DATE_FORMAT(
                    order_date, '%Y-%m'
                ) AS sales_month,

                COALESCE(
                    SUM(total_amount), 0
                ) AS revenue

            FROM orders

            WHERE status = 'Delivered'

            AND order_date >= %s

            AND order_date < %s

            GROUP BY
                DATE_FORMAT(order_date, '%Y-%m')

            ORDER BY sales_month
            """,
            (start_date, end_date)
        )

        monthly_sales = cursor.fetchall()

        monthly_sales_map = {
            item["sales_month"]: float(item["revenue"])
            for item in monthly_sales
        }

        monthly_labels = []

        monthly_revenue = []

        for month_date in month_list:

            month_key = month_date.strftime(
                "%Y-%m"
            )

            monthly_labels.append(
                month_date.strftime("%b %Y")
            )

            monthly_revenue.append(
                monthly_sales_map.get(
                    month_key, 0
                )
            )

        # ==================================
        # 4. ORDER STATUS DISTRIBUTION
        # ==================================

        cursor.execute(
            """
            SELECT
                status,
                COUNT(*) AS total

            FROM orders

            GROUP BY status
            """
        )

        order_statistics = cursor.fetchall()

        status_map = {
            item["status"]: int(item["total"])
            for item in order_statistics
        }

        status_labels = [
            "Pending",
            "Confirmed",
            "Shipped",
            "Delivered",
            "Cancelled"
        ]

        status_values = [
            status_map.get(status, 0)
            for status in status_labels
        ]

        # ==================================
        # 5. CATEGORY-WISE SALES
        # ==================================

        cursor.execute(
            """
            SELECT

                products.category,

                COALESCE(
                    SUM(
                        order_items.quantity
                        * order_items.price
                    ), 0
                ) AS total_sales

            FROM order_items

            JOIN orders
            ON order_items.order_id = orders.id

            JOIN products
            ON order_items.product_id = products.id

            WHERE orders.status = 'Delivered'

            GROUP BY products.category

            ORDER BY total_sales DESC
            """
        )

        category_sales = cursor.fetchall()

        category_labels = [
            item["category"]
            for item in category_sales
        ]

        category_revenue = [
            float(item["total_sales"])
            for item in category_sales
        ]

        # ==================================
        # 6. TOP 5 BEST-SELLING PRODUCTS
        # ==================================

        cursor.execute(
            """
            SELECT

                products.id,

                products.name,

                products.category,

                products.image,

                SUM(
                    order_items.quantity
                ) AS units_sold,

                SUM(
                    order_items.quantity
                    * order_items.price
                ) AS total_sales

            FROM order_items

            JOIN orders
            ON order_items.order_id = orders.id

            JOIN products
            ON order_items.product_id = products.id

            WHERE orders.status = 'Delivered'

            GROUP BY

                products.id,

                products.name,

                products.category,

                products.image

            ORDER BY

                units_sold DESC,

                total_sales DESC,

                products.id ASC

            LIMIT 5
            """
        )

        best_products = cursor.fetchall()

        product_labels = [
            product["name"]
            for product in best_products
        ]

        product_units = [
            int(product["units_sold"])
            for product in best_products
        ]

        # ==================================
        # 7. DISPLAY ANALYTICS DASHBOARD
        # ==================================

        return render_template(
            "admin_analytics.html",

            total_revenue=total_revenue,

            total_orders=total_orders,

            total_units_sold=total_units_sold,

            average_order_value=average_order_value,

            completion_rate=completion_rate,

            cancellation_rate=cancellation_rate,

            monthly_labels=monthly_labels,

            monthly_revenue=monthly_revenue,

            status_labels=status_labels,

            status_values=status_values,

            category_labels=category_labels,

            category_revenue=category_revenue,

            product_labels=product_labels,

            product_units=product_units,

            best_products=best_products
        )

    except Error:

        app.logger.exception(
            "Unable to load sales analytics"
        )

        flash(
            "Unable to load sales analytics!",
            "error"
        )

        return redirect(
            url_for("admin_dashboard")
        )

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()

# ==========================================
# CSRF ERROR HANDLER
# ==========================================

@app.errorhandler(CSRFError)
def handle_csrf_error(error):

    return render_template(
        "csrf_error.html"
    ), 400

# ==========================================
# RUN FLASK APPLICATION
# ==========================================

if __name__ == "__main__":
    app.run(debug=False)