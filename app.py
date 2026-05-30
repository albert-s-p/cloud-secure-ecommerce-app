from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
import mysql.connector
import bcrypt
import os
import boto3
from botocore.exceptions import NoCredentialsError
from werkzeug.utils import secure_filename
from dotenv import load_dotenv
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY')

# ── JWT Configuration ─────────────────────────────────────────────────
app.config['JWT_SECRET_KEY']           = os.getenv('JWT_SECRET_KEY')
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = False
jwt = JWTManager(app)

# ── Rate Limiter ──────────────────────────────────────────────────────
limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=["200 per day", "50 per hour"]
)

# ── Security Headers ──────────────────────────────────────────────────
@app.after_request
def add_security_headers(response):
    response.headers['X-Frame-Options']        = 'DENY'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-XSS-Protection']       = '1; mode=block'
    response.headers['Referrer-Policy']        = 'strict-origin-when-cross-origin'
    return response

# ── S3 Configuration ──────────────────────────────────────────────────
AWS_ACCESS_KEY = os.getenv('AWS_ACCESS_KEY')
AWS_SECRET_KEY = os.getenv('AWS_SECRET_KEY')
AWS_BUCKET     = os.getenv('AWS_BUCKET')
AWS_REGION     = os.getenv('AWS_REGION')

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def upload_to_s3(file, filename):
    try:
        s3 = boto3.client(
            's3',
            region_name           = AWS_REGION,
            aws_access_key_id     = AWS_ACCESS_KEY,
            aws_secret_access_key = AWS_SECRET_KEY
        )
        s3.upload_fileobj(
            file,
            AWS_BUCKET,
            filename,
            ExtraArgs={'ContentType': file.content_type}
        )
        url = f"https://{AWS_BUCKET}.s3.{AWS_REGION}.amazonaws.com/{filename}"
        return url
    except NoCredentialsError:
        return None
    except Exception as e:
        print(f"S3 upload error: {str(e)}")
        return None

# ── Database connection ───────────────────────────────────────────────
def get_db():
    return mysql.connector.connect(
        host     = os.getenv('DB_HOST'),
        user     = os.getenv('DB_USER'),
        password = os.getenv('DB_PASSWORD'),
        database = os.getenv('DB_NAME')
    )

# ── Home ──────────────────────────────────────────────────────────────
@app.route('/')
def home():
    return render_template('index.html')

# ── Login ─────────────────────────────────────────────────────────────
@app.route('/login', methods=['GET', 'POST'])
@limiter.limit("5 per minute")
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        db  = None
        cur = None
        try:
            db  = get_db()
            cur = db.cursor(dictionary=True, buffered=True)
            cur.execute("SELECT * FROM users WHERE username = %s", (username,))
            user = cur.fetchone()

            if user and bcrypt.checkpw(password.encode('utf-8'), user['password'].encode('utf-8')):
                session['user_id']  = user['id']
                session['username'] = user['username']
                session['role']     = user['role']
                token = create_access_token(identity={
                    'user_id'  : user['id'],
                    'username' : user['username'],
                    'role'     : user['role']
                })
                session['jwt_token'] = token
                flash(f"Welcome, {user['username']}!", 'success')
                if user['role'] == 'admin':
                    return redirect(url_for('admin'))
                return redirect(url_for('products'))
            else:
                flash('Invalid username or password!', 'danger')

        except Exception as e:
            flash(f'Error: {str(e)}', 'danger')
        finally:
            if cur: cur.close()
            if db:  db.close()

    return render_template('login.html')

# ── Logout ────────────────────────────────────────────────────────────
@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully!', 'info')
    return redirect(url_for('home'))

# ── Register ──────────────────────────────────────────────────────────
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email    = request.form['email']
        password = request.form['password']
        confirm  = request.form['confirm_password']

        if password != confirm:
            flash('Passwords do not match!', 'danger')
            return redirect(url_for('register'))

        hashed = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())

        db  = None
        cur = None
        try:
            db  = get_db()
            cur = db.cursor(buffered=True)

            cur.execute("SELECT id FROM users WHERE username = %s", (username,))
            if cur.fetchone():
                flash('Username already taken!', 'danger')
                return redirect(url_for('register'))

            cur.execute("SELECT id FROM users WHERE email = %s", (email,))
            if cur.fetchone():
                flash('Email already registered!', 'danger')
                return redirect(url_for('register'))

            cur.execute(
                "INSERT INTO users (username, email, password, role) VALUES (%s, %s, %s, %s)",
                (username, email, hashed.decode('utf-8'), 'user')
            )
            db.commit()
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login'))

        except Exception as e:
            flash(f'Error: {str(e)}', 'danger')
        finally:
            if cur: cur.close()
            if db:  db.close()

    return render_template('register.html')

# ── Products ──────────────────────────────────────────────────────────
@app.route('/products')
def products():
    if 'username' not in session:
        flash('Please login to view products!', 'danger')
        return redirect(url_for('login'))

    search = request.args.get('search')

    db  = None
    cur = None
    try:
        db  = get_db()
        cur = db.cursor(buffered=True)

        if search:
            cur.execute(
                "SELECT * FROM products WHERE product_name LIKE %s ORDER BY id ASC",
                ("%" + search + "%",)
            )
        else:
            cur.execute("SELECT * FROM products ORDER BY id ASC")

        all_products = cur.fetchall()

    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')
        all_products = []
    finally:
        if cur: cur.close()
        if db:  db.close()

    return render_template('products.html', products=all_products)

# ── Admin Dashboard ───────────────────────────────────────────────────
@app.route('/admin', methods=['GET', 'POST'])
def admin():
    if session.get('role') != 'admin':
        flash('Access denied! Admins only.', 'danger')
        return redirect(url_for('home'))

    if request.method == 'POST':
        product_name = request.form['product_name']
        price        = request.form['price']
        description  = request.form['description']
        category     = request.form.get('category', '')
        image_url    = None

        image_file = request.files.get('image')
        if image_file and image_file.filename != '' and allowed_file(image_file.filename):
            filename  = secure_filename(image_file.filename)
            image_url = upload_to_s3(image_file, filename)
            if image_url:
                flash('Image uploaded to S3!', 'info')
            else:
                flash('Image upload failed — product saved without image.', 'danger')

        db  = None
        cur = None
        try:
            db  = get_db()
            cur = db.cursor(buffered=True)
            cur.execute(
                "INSERT INTO products (product_name, price, description, category, image) VALUES (%s, %s, %s, %s, %s)",
                (product_name, price, description, category, image_url)
            )
            db.commit()
            flash('Product added successfully!', 'success')

        except Exception as e:
            flash(f'Error: {str(e)}', 'danger')
        finally:
            if cur: cur.close()
            if db:  db.close()

        return redirect(url_for('admin'))

    db  = None
    cur = None
    try:
        db  = get_db()
        cur = db.cursor(dictionary=True, buffered=True)

        cur.execute("SELECT COUNT(*) AS total FROM users")
        user_count = cur.fetchone()['total']

        cur.execute("SELECT COUNT(*) AS total FROM products")
        product_count = cur.fetchone()['total']

        cur.execute("SELECT * FROM users ORDER BY id ASC")
        recent_users = cur.fetchall()

        cur.execute("SELECT * FROM products ORDER BY id ASC")
        all_products = cur.fetchall()

    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')
        user_count, product_count, recent_users, all_products = 0, 0, [], []
    finally:
        if cur: cur.close()
        if db:  db.close()

    return render_template('admin.html',
                           user_count=user_count,
                           product_count=product_count,
                           recent_users=recent_users,
                           all_products=all_products)

# ── JWT Protected API ─────────────────────────────────────────────────
@app.route('/api/products')
@jwt_required()
def api_products():
    current_user = get_jwt_identity()
    db  = None
    cur = None
    try:
        db  = get_db()
        cur = db.cursor(dictionary=True, buffered=True)
        cur.execute("SELECT * FROM products ORDER BY id ASC")
        all_products = cur.fetchall()
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        if cur: cur.close()
        if db:  db.close()

    return jsonify({
        'user'     : current_user['username'],
        'role'     : current_user['role'],
        'products' : all_products
    })

# ── JWT API Login ─────────────────────────────────────────────────────
@app.route('/api/login', methods=['POST'])
@limiter.limit("5 per minute")
def api_login():
    data     = request.get_json()
    username = data.get('username')
    password = data.get('password')

    db  = None
    cur = None
    try:
        db  = get_db()
        cur = db.cursor(dictionary=True, buffered=True)
        cur.execute("SELECT * FROM users WHERE username = %s", (username,))
        user = cur.fetchone()

        if user and bcrypt.checkpw(password.encode('utf-8'), user['password'].encode('utf-8')):
            token = create_access_token(identity={
                'user_id'  : user['id'],
                'username' : user['username'],
                'role'     : user['role']
            })
            return jsonify({'token': token, 'role': user['role']}), 200
        else:
            return jsonify({'error': 'Invalid credentials'}), 401

    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        if cur: cur.close()
        if db:  db.close()

# ── Add to Cart ───────────────────────────────────────────────────────
@app.route('/add_to_cart/<int:product_id>')
def add_to_cart(product_id):
    if 'user_id' not in session:
        flash('Please login to add to cart!', 'danger')
        return redirect(url_for('login'))

    db  = None
    cur = None
    try:
        db  = get_db()
        cur = db.cursor(buffered=True)

        cur.execute("SELECT id FROM products WHERE id = %s", (product_id,))
        if not cur.fetchone():
            flash('Product not found!', 'danger')
            return redirect(url_for('products'))

        cur.execute(
            "SELECT id, quantity FROM cart WHERE user_id = %s AND product_id = %s",
            (session['user_id'], product_id)
        )
        existing = cur.fetchone()

        if existing:
            cur.execute(
                "UPDATE cart SET quantity = quantity + 1 WHERE id = %s",
                (existing[0],)
            )
        else:
            cur.execute(
                "INSERT INTO cart (user_id, product_id, quantity) VALUES (%s, %s, 1)",
                (session['user_id'], product_id)
            )

        db.commit()
        flash('Product added to cart!', 'success')

    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')
    finally:
        if cur: cur.close()
        if db:  db.close()

    return redirect(url_for('products'))

# ── View Cart ─────────────────────────────────────────────────────────
@app.route('/cart')
def cart():
    if 'user_id' not in session:
        flash('Please login to view cart!', 'danger')
        return redirect(url_for('login'))

    db  = None
    cur = None
    try:
        db  = get_db()
        cur = db.cursor(dictionary=True, buffered=True)
        cur.execute("""
            SELECT cart.id           AS cart_id,
                   cart.quantity,
                   products.id       AS product_id,
                   products.product_name,
                   products.price,
                   products.description,
                   (products.price * cart.quantity) AS subtotal
            FROM cart
            JOIN products ON cart.product_id = products.id
            WHERE cart.user_id = %s
            ORDER BY cart.added_at ASC
        """, (session['user_id'],))

        cart_items  = cur.fetchall()
        total_price = sum(item['subtotal'] for item in cart_items)
        total_items = sum(item['quantity'] for item in cart_items)

    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')
        cart_items, total_price, total_items = [], 0, 0
    finally:
        if cur: cur.close()
        if db:  db.close()

    return render_template('cart.html',
                           cart_items=cart_items,
                           total_price=total_price,
                           total_items=total_items)

# ── Remove from Cart ──────────────────────────────────────────────────
@app.route('/remove_from_cart/<int:cart_id>')
def remove_from_cart(cart_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    db  = None
    cur = None
    try:
        db  = get_db()
        cur = db.cursor(buffered=True)
        cur.execute(
            "DELETE FROM cart WHERE id = %s AND user_id = %s",
            (cart_id, session['user_id'])
        )
        db.commit()
        flash('Item removed from cart!', 'info')

    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')
    finally:
        if cur: cur.close()
        if db:  db.close()

    return redirect(url_for('cart'))

# ── Update Cart Quantity ──────────────────────────────────────────────
@app.route('/update_cart/<int:cart_id>/<action>')
def update_cart(cart_id, action):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    db  = None
    cur = None
    try:
        db  = get_db()
        cur = db.cursor(buffered=True)

        if action == 'increase':
            cur.execute(
                "UPDATE cart SET quantity = quantity + 1 WHERE id = %s AND user_id = %s",
                (cart_id, session['user_id'])
            )
        elif action == 'decrease':
            cur.execute(
                "SELECT quantity FROM cart WHERE id = %s AND user_id = %s",
                (cart_id, session['user_id'])
            )
            row = cur.fetchone()
            if row and row[0] <= 1:
                cur.execute(
                    "DELETE FROM cart WHERE id = %s AND user_id = %s",
                    (cart_id, session['user_id'])
                )
            else:
                cur.execute(
                    "UPDATE cart SET quantity = quantity - 1 WHERE id = %s AND user_id = %s",
                    (cart_id, session['user_id'])
                )
        db.commit()

    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')
    finally:
        if cur: cur.close()
        if db:  db.close()

    return redirect(url_for('cart'))

# ── Clear Cart ────────────────────────────────────────────────────────
@app.route('/clear_cart')
def clear_cart():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    db  = None
    cur = None
    try:
        db  = get_db()
        cur = db.cursor(buffered=True)
        cur.execute(
            "DELETE FROM cart WHERE user_id = %s",
            (session['user_id'],)
        )
        db.commit()
        flash('Cart cleared!', 'info')

    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')
    finally:
        if cur: cur.close()
        if db:  db.close()

    return redirect(url_for('cart'))

# ── Delete Product ────────────────────────────────────────────────────
@app.route('/delete_product/<int:product_id>')
def delete_product(product_id):
    if session.get('role') != 'admin':
        flash('Access denied! Admins only.', 'danger')
        return redirect(url_for('home'))

    db  = None
    cur = None
    try:
        db  = get_db()
        cur = db.cursor(buffered=True)
        cur.execute("DELETE FROM cart WHERE product_id = %s", (product_id,))
        cur.execute("DELETE FROM products WHERE id = %s", (product_id,))
        db.commit()
        flash('Product deleted successfully!', 'success')

    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')
    finally:
        if cur: cur.close()
        if db:  db.close()

    return redirect(url_for('admin'))

# ── Edit Product ──────────────────────────────────────────────────────
@app.route('/edit_product/<int:product_id>')
def edit_product(product_id):
    if session.get('role') != 'admin':
        flash('Access denied! Admins only.', 'danger')
        return redirect(url_for('home'))

    db  = None
    cur = None
    try:
        db  = get_db()
        cur = db.cursor(dictionary=True, buffered=True)
        cur.execute("SELECT * FROM products WHERE id = %s", (product_id,))
        product = cur.fetchone()

        if not product:
            flash('Product not found!', 'danger')
            return redirect(url_for('admin'))

    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')
        return redirect(url_for('admin'))
    finally:
        if cur: cur.close()
        if db:  db.close()

    return render_template('edit_product.html', product=product)

# ── Update Product ────────────────────────────────────────────────────
@app.route('/update_product/<int:product_id>', methods=['POST'])
def update_product(product_id):
    if session.get('role') != 'admin':
        flash('Access denied! Admins only.', 'danger')
        return redirect(url_for('home'))

    product_name = request.form['product_name']
    price        = request.form['price']
    description  = request.form['description']
    category     = request.form.get('category', '')
    image_url    = request.form.get('existing_image', None)

    image_file = request.files.get('image')
    if image_file and image_file.filename != '' and allowed_file(image_file.filename):
        filename  = secure_filename(image_file.filename)
        new_url   = upload_to_s3(image_file, filename)
        if new_url:
            image_url = new_url
            flash('Image updated in S3!', 'info')

    db  = None
    cur = None
    try:
        db  = get_db()
        cur = db.cursor(buffered=True)
        cur.execute("""
            UPDATE products
            SET product_name = %s,
                price        = %s,
                description  = %s,
                category     = %s,
                image        = %s
            WHERE id = %s
        """, (product_name, price, description, category, image_url, product_id))
        db.commit()
        flash('Product updated successfully!', 'success')

    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')
    finally:
        if cur: cur.close()
        if db:  db.close()

    return redirect(url_for('admin'))

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)