
# 🛒 ShopSphere - E-Commerce Management System

ShopSphere is a full-stack e-commerce web application developed using Python, Flask, MySQL, HTML, CSS, and JavaScript.

The application provides an online shopping platform for customers and a dedicated administration panel for managing products, customers, inventory, orders, and sales analytics.

## 🚀 Key Features

### Customer Module

- User registration and login
- Secure password hashing
- Product browsing and searching
- Category-based product filtering
- Product price sorting
- Shopping cart management
- Quantity and stock validation
- Checkout and Cash on Delivery
- Order confirmation
- Order history and tracking
- Responsive user interface

### Admin Module

- Role-based admin authentication
- Interactive admin dashboard
- Add, edit, and delete products
- Inventory management
- Low-stock alerts
- Customer management
- Order management
- Order status updates
- Stock restoration on order cancellation
- Sales analytics and reporting
- Best-selling product analysis

### Security Features

- Password hashing
- CSRF protection using Flask-WTF
- Parameterized SQL queries
- Session-based authentication
- Role-based access control
- Server-side input validation
- Environment-based configuration
- Custom security error page

## 🛠️ Technology Stack

| Technology | Purpose |
|------------|---------|
| Python | Backend development |
| Flask | Web application framework |
| MySQL | Relational database |
| HTML5 | Frontend structure |
| CSS3 | Styling and responsive design |
| JavaScript | Frontend functionality |
| Chart.js | Data visualization |
| Flask-WTF | CSRF protection |
| Werkzeug | Password hashing |
| Jinja2 | Dynamic HTML templates |
| Git & GitHub | Version control |

## 🏗️ System Architecture

```text
Customer / Admin
        |
HTML, CSS, JavaScript
        |
Flask Application
        |
MySQL Connector
        |
MySQL Database
```

## 📂 Project Structure

```text
ShopSphere/
│
├── app.py
├── db.py
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
│
├── static/
│   ├── style.css
│   └── nimages/
│
└── templates/
    ├── index.html
    ├── register.html
    ├── login.html
    ├── cart.html
    ├── checkout.html
    ├── orders.html
    ├── order_success.html
    ├── admin_dashboard.html
    ├── add_product.html
    ├── edit_product.html
    ├── manage_products.html
    ├── admin_orders.html
    ├── admin_order_details.html
    ├── update_order_status.html
    ├── admin_customers.html
    ├── admin_customer_details.html
    ├── admin_analytics.html
    └── csrf_error.html
```

## 🗄️ Database Design

The application uses a MySQL relational database containing the following tables:

| Table | Description |
|-------|-------------|
| users | Customer and administrator accounts |
| products | Product and inventory information |
| cart | Customer shopping cart items |
| orders | Customer orders and shipping details |
| order_items | Individual products within orders |

## ⚙️ Installation and Setup

### 1. Download the project

Clone or download this repository and open the ShopSphere folder in VS Code.

### 2. Create a virtual environment

```bash
python -m venv venv
```

### 3. Activate the virtual environment

Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

### 4. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 5. Configure MySQL

Create a MySQL database named shopsphere.

Create the required database tables before running the application.

### 6. Configure environment variables

Create a local .env file using .env.example as a reference.

```env
DB_HOST=127.0.0.1
DB_USER=your_database_user
DB_PASSWORD=your_database_password
DB_NAME=shopsphere
DB_PORT=3306
SECRET_KEY=your_generated_secret_key
```

Generate a secure secret key using:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Never commit the actual .env file to GitHub.

### 7. Run the application

```bash
python app.py
```

Open the application in your browser:

http://127.0.0.1:5000/

## 📊 Sales Analytics

The admin analytics module provides:

- Total delivered order revenue
- Total orders
- Total units sold
- Average delivered order value
- Order completion rate
- Order cancellation rate
- Monthly sales trends
- Category-wise revenue
- Best-selling products

## 📦 Order Management Workflow

```text
Pending → Confirmed → Shipped → Delivered
   |          |
   └──────────┴──→ Cancelled
```

Eligible cancelled orders restore the purchased quantities to inventory.

## 🧪 Testing

- Authentication testing
- Product management testing
- Shopping cart testing
- Checkout validation
- Order status testing
- Database integration testing
- CSRF protection testing
- Admin authorization testing

Missing-CSRF-token rejection has been verified.
Complete end-to-end functional testing is in progress.

## 🔮 Future Enhancements

- Online payment gateway integration
- Product reviews and ratings
- Wishlist functionality
- Email order notifications
- Password reset functionality
- Cloud deployment
- REST API integration
- Automated test suite

## 🎯 Learning Outcomes

This project demonstrates practical knowledge of:

- Full-stack web development
- Python backend programming
- Relational database management
- CRUD operations
- Authentication and authorization
- Secure web application development
- Data visualization
- Inventory and order management

## 👩‍💻 Developer

**Utkarsha Sonawane**

Final-Year Computer Engineering Student

Interests: Python Development, Full-Stack Development,
Software Development, and Database Management.

## 📌 Project Purpose

This project was developed as an educational and professional
portfolio project to demonstrate full-stack development skills
and practical software engineering concepts.


## Project Screenshots

### 1. Homepage
![Homepage](screenshots/homepage.webp.png)

### 2. Product Listing
![Products](screenshots/products.webp.png)

### 3. Login Page
![Login](screenshots/login.webp.png)

### 4. Shopping Cart
![Cart](screenshots/cart.webp.png)

### 5. Order Confirmation
![Order Success](screenshots/order-success.webp.png)

### 6. Order Tracking
![Order Tracking](screenshots/order-tracking.webp.png)

### 7. Admin Dashboard
![Admin Dashboard](screenshots/admin-dashboard.webp.png)

### 8. Manage Products
![Manage Products](screenshots/manage-product.webp.png)

### 9. Manage Orders
![Manage Orders](screenshots/manage-orders.webp.png)

### 10. Manage Customers
![Manage Customers](screenshots/manage-customers.webp.png)