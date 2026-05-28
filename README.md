# ArogyaMart - Cloud Secure Grocery E-Commerce Platform

## Project Overview

ArogyaMart is a secure cloud-based grocery e-commerce application developed using Flask and MySQL with DevSecOps security practices and AWS cloud deployment.

The application provides secure authentication, role-based authorization, product management, shopping cart functionality, and cloud monitoring integration.

---

# Features

## User Features

* User Registration
* Secure Login Authentication
* Product Search
* Add to Cart
* Logout Functionality
* Responsive User Interface

## Admin Features

* Add Products
* Edit Products
* Delete Products
* Manage Product Inventory
* Secure Admin Dashboard

---

# Technology Stack

## Frontend

* HTML5
* CSS3
* Jinja2 Templates

## Backend

* Python Flask

## Database

* MySQL

## Security

* bcrypt Password Hashing
* JWT Authentication
* SQL Injection Prevention
* XSS Protection
* Security Headers
* Role-Based Access Control

## Cloud & DevOps

* AWS EC2
* AWS RDS
* AWS CloudWatch
* Docker
* Nginx
* GitHub

---

# Security Implementations

## 1. bcrypt Password Hashing

Passwords are securely hashed using bcrypt before storing in the database.

Example:

```python
hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())
```

---

## 2. JWT Authentication

JWT tokens are generated after successful login and used for secure API authentication.

---

## 3. SQL Injection Prevention

Parameterized queries are used throughout the application.

Example:

```python
sql = "SELECT * FROM users WHERE username=%s AND password=%s"
cursor.execute(sql, values)
```

---

## 4. XSS Protection

Jinja templates automatically escape HTML content to prevent script injection attacks.

---

## 5. Security Headers

The application uses:

* X-Frame-Options
* X-Content-Type-Options
* X-XSS-Protection
* Content-Security-Policy

---

## 6. Role-Based Access Control

* Admin users can manage products
* Normal users can browse products and manage cart
* Unauthorized admin access is restricted

---

# Project Structure

```text
cloud-secure-ecommerce-app/
├── app.py
├── requirements.txt
├── Dockerfile
├── .env
├── .gitignore
├── README.md
├── hash.py
├── nginx/
│   └── nginx.conf
├── backup/
│   └── backup.sh
├── screenshots/
├── static/
│   ├── style.css
│   └── images/
└── templates/
    ├── index.html
    ├── products.html
    ├── login.html
    ├── register.html
    ├── admin.html
    ├── edit_product.html
    └── cart.html
```

---

# Installation Steps

## Clone Repository

```bash
git clone <repository-url>
cd cloud-secure-ecommerce-app
```

---

## Install Dependencies

```bash
pip install -r requirements.txt
```

---

## Configure Environment Variables

Create `.env` file:

```env
SECRET_KEY=your_secret_key_here
JWT_SECRET_KEY=your_jwt_secret_here
DB_HOST=localhost
DB_USER=root
DB_PASSWORD=your_db_password_here
DB_NAME=ecommerce_db
AWS_ACCESS_KEY=your_aws_access_key
AWS_SECRET_KEY=your_aws_secret_key
AWS_BUCKET=your_s3_bucket_name
AWS_REGION=ap-south-1
PEXELS_API_KEY=your_pexels_api_key_here
```

---

## Run Application

```bash
python app.py
```

Application runs on:

```text
http://127.0.0.1:5000
```

---

# AWS Deployment

The application can be deployed using:

* AWS EC2 for Flask hosting
* AWS RDS for MySQL database
* AWS S3 for product image storage
* AWS CloudWatch for monitoring and logs

---

# Monitoring

AWS CloudWatch is used for:

* EC2 monitoring
* CPU utilization tracking
* Log monitoring
* Alert configuration

---

# Future Enhancements

* Online Payment Gateway
* Email Notifications
* Multi-Vendor Support
* Kubernetes Deployment
* CI/CD Automation Pipeline

---

# Author

Albert S.P

DevSecOps Secure Cloud E-Commerce Project 
