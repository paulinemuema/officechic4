from app import app, db
from werkzeug.security import generate_password_hash, check_password_hash
from app.models import Product, CartItem, User
from flask import render_template, request, redirect, url_for, flash
from flask import session
from flask_login import login_required, current_user, logout_user
import os
from werkzeug.utils import secure_filename

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

@app.route('/profile', methods=['GET'])
@login_required
def profile():
    # Dummy data for wishlist, addresses, orders
    wishlist = []
    addresses = []
    orders = []
    return render_template('profile.html', wishlist=wishlist, addresses=addresses, orders=orders)

@app.route('/profile/avatar', methods=['POST'])
@login_required
def profile_avatar():
    avatar_file = request.files.get('avatar_file')
    if avatar_file and avatar_file.filename:
        filename = secure_filename(avatar_file.filename)
        avatar_path = os.path.join(app.static_folder, 'images', filename)
        avatar_file.save(avatar_path)
        current_user.avatar = filename
        db.session.commit()
        flash('Avatar updated.', 'success')
    return redirect(url_for('profile'))

@app.route('/profile/update', methods=['POST'])
@login_required
def profile_update():
    email = request.form.get('email')
    password = request.form.get('password')
    if email:
        current_user.email = email
    if password:
        current_user.password = generate_password_hash(password)
    db.session.commit()
    flash('Profile updated.', 'success')
    return redirect(url_for('profile'))

@app.route('/profile/delete', methods=['POST'])
@login_required
def profile_delete():
    user_id = current_user.id
    logout_user()
    from app.models import User
    User.query.filter_by(id=user_id).delete()
    db.session.commit()
    flash('Account deleted.', 'info')
    return redirect(url_for('shop'))

@app.route('/wishlist')
@login_required
def wishlist():
    wishlist = []
    return render_template('profile.html', wishlist=wishlist, addresses=[], orders=[])

@app.route('/orders')
@login_required
def orders():
    orders = []
    return render_template('profile.html', wishlist=[], addresses=[], orders=orders)

@app.route('/orders/<int:order_id>')
@login_required
def order_detail(order_id):
    order = None
    return render_template('profile.html', wishlist=[], addresses=[], orders=[order])


# Register route
@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('shop'))
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        if User.query.filter_by(username=username).first():
            flash('Username already exists.', 'danger')
            return render_template('register.html')
        if User.query.filter_by(email=email).first():
            flash('Email already registered.', 'danger')
            return render_template('register.html')
        user = User(username=username, email=email, password=generate_password_hash(password))
        db.session.add(user)
        db.session.commit()
        flash('Account created! Please log in.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')

# Daraja API credentials
DARAJA_CONSUMER_KEY ="GTWADFxIpUfDoNikNGqq1C3023evM6UH"  # Sandbox Consumer Key
DARAJA_CONSUMER_SECRET = "amFbAoUByPV2rM5A"  # Sandbox Consumer Secret
DARAJA_SHORTCODE = '174379'  # Provided shortcode
DARAJA_PASSKEY = 'bfb279f9aa9bdbcf158e97dd71a467cd2e0c893059b10f78e6b72ada1ed2c919'   # Provided passkey
DARAJA_BASE_URL = "https://sandbox.safaricom.co.ke" 

import requests
import base64
from datetime import datetime

def get_daraja_access_token():
    url = f"{DARAJA_BASE_URL}/oauth/v1/generate?grant_type=client_credentials"
    response = requests.get(url, auth=(DARAJA_CONSUMER_KEY, DARAJA_CONSUMER_SECRET))
    if response.status_code == 200:
        return response.json().get('access_token')
    return None

def initiate_stk_push(phone, amount, account_reference, transaction_desc):
    access_token = get_daraja_access_token()
    if not access_token:
        return False, 'Failed to get access token.'
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    password = base64.b64encode((DARAJA_SHORTCODE + DARAJA_PASSKEY + timestamp).encode()).decode()
    headers = {
        'Authorization': f'Bearer {access_token}',
        'Content-Type': 'application/json'
    }
    payload = {
        "BusinessShortCode": DARAJA_SHORTCODE,
        "Password": password,
        "Timestamp": timestamp,
        "TransactionType": "CustomerPayBillOnline",
        "Amount": amount,
        "PartyA": phone,
        "PartyB": DARAJA_SHORTCODE,
        "PhoneNumber": phone,
    "CallBackURL": "https://fcbb04a81a81.ngrok-free.app/mpesa/callback",  # Live ngrok HTTPS endpoint
        "AccountReference": account_reference,
        "TransactionDesc": transaction_desc
    }
    url = f"{DARAJA_BASE_URL}/mpesa/stkpush/v1/processrequest"
    response = requests.post(url, json=payload, headers=headers)
    try:
        res = response.json()
    except Exception:
        return False, f'Payment request failed. Status: {response.status_code}, Response: {response.text}'
    if response.status_code == 200:
        if res.get('ResponseCode') == '0':
            return True, 'Payment request sent. Check your phone to complete payment.'
        else:
            return False, f"Payment failed: {res.get('ResponseDescription', 'No description')}. Raw: {res}"
    return False, f"Payment request failed. Status: {response.status_code}, Raw: {res}"


# M-Pesa callback route
@app.route('/mpesa/callback', methods=['POST'])
def mpesa_callback():
    data = request.get_json()
    # You can log or process the callback data here
    print('M-Pesa Callback:', data)
    return {'ResultCode': 0, 'ResultDesc': 'Accepted'}, 200

@app.route('/product/<int:product_id>')
def product_detail(product_id):
    product = Product.query.get_or_404(product_id)
    return render_template('product_detail.html', product=product)

@app.route('/add_to_cart', methods=['POST'])
def add_to_cart():
    product_id = request.form.get('product_id')
    product = Product.query.get(product_id)
    if not product:
        flash('Product not found.', 'danger')
        return redirect(url_for('shop'))
    if current_user.is_authenticated:
        cart_item = CartItem.query.filter_by(user_id=current_user.id, product_id=product.id).first()
        if cart_item:
            cart_item.quantity += 1
        else:
            cart_item = CartItem(user_id=current_user.id, product_id=product.id, quantity=1)
            db.session.add(cart_item)
        db.session.commit()
    else:
        cart = session.get('cart', {})
        cart[product_id] = cart.get(product_id, 0) + 1
        session['cart'] = cart
    flash(f'Added {product.name} to cart.', 'success')
    return redirect(url_for('cart'))

from app import app, db
from app.models import Product, CartItem
from flask import render_template, request, redirect, url_for, flash
from flask import session
from flask_login import login_required, current_user

from flask_login import login_user
from app.models import User

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('shop'))
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password, password):
            login_user(user)
            next_page = request.args.get('next')
            return redirect(next_page) if next_page else redirect(url_for('shop'))
        else:
            flash('Invalid email or password.', 'danger')
    return render_template('login.html')

@app.route('/shop')
def shop():
    sort_by = request.args.get('sort_by', 'name')
    order = request.args.get('order', 'asc')
    category = request.args.get('category', '')
    size = request.args.get('size', '')
    color = request.args.get('color', '')
    search = request.args.get('search', '')
    query = Product.query
    if category:
        query = query.filter_by(category=category)
    if size:
        query = query.filter_by(size=size)
    if color:
        query = query.filter_by(color=color)
    if search:
        query = query.filter(Product.name.ilike(f'%{search}%'))
    if sort_by in ['name', 'price', 'category', 'size', 'color']:
        if order == 'desc':
            query = query.order_by(getattr(Product, sort_by).desc())
        else:
            query = query.order_by(getattr(Product, sort_by))
    products = query.all()
    # Get unique categories, preserving order
    raw_categories = [p.category for p in Product.query.order_by(Product.category).all() if p.category]
    seen = set()
    categories = []
    for cat in raw_categories:
        if cat not in seen:
            categories.append(cat)
            seen.add(cat)
    # Get unique sizes, preserving order
    raw_sizes = [p.size for p in Product.query.order_by(Product.size).all() if p.size]
    seen_sizes = set()
    sizes = []
    for s in raw_sizes:
        if s not in seen_sizes:
            sizes.append(s)
            seen_sizes.add(s)
    # Get unique colors, preserving order
    raw_colors = [p.color for p in Product.query.order_by(Product.color).all() if p.color]
    seen_colors = set()
    colors = []
    for c in raw_colors:
        if c not in seen_colors:
            colors.append(c)
            seen_colors.add(c)
    return render_template('shop.html', products=products, sort_by=sort_by, order=order, category=category, size=size, color=color, categories=categories, sizes=sizes, colors=colors, search=search)





@app.route('/index.html')
def index_html():
    return render_template('index.html')

@app.route('/contactus.html')
def contactus():
    return render_template('contactus.html')


@app.route('/about.html')
def about():
    return render_template('about.html')


@app.route('/')
def home():
    return render_template('index.html')

@app.route('/cart')
def cart():
    if current_user.is_authenticated:
        cart_items = CartItem.query.filter_by(user_id=current_user.id).all()
        # Attach product to each CartItem for template compatibility
        for item in cart_items:
            item.product = Product.query.get(item.product_id)
    else:
        cart = session.get('cart', {})
        cart_items = []
        for product_id, quantity in cart.items():
            product = Product.query.get(product_id)
            if product:
                class DummyCartItem:
                    pass
                item = DummyCartItem()
                item.product = product
                item.quantity = quantity
                cart_items.append(item)
    total = sum(item.product.price * item.quantity for item in cart_items)
    return render_template('cart.html', cart_items=cart_items, total=total)


# Route to delete a cart item
@app.route('/delete_cart_item', methods=['POST'])
def delete_cart_item():
    product_id = request.form.get('product_id')
    if current_user.is_authenticated:
        item = CartItem.query.filter_by(user_id=current_user.id, product_id=product_id).first()
        if item:
            db.session.delete(item)
            db.session.commit()
            flash('Item removed from cart.', 'success')
    else:
        cart = session.get('cart', {})
        if product_id in cart:
            del cart[product_id]
            session['cart'] = cart
            flash('Item removed from cart.', 'success')
    return redirect(url_for('cart'))


# Checkout route
@app.route('/checkout', methods=['GET', 'POST'])
def checkout():
    if not current_user.is_authenticated:
        flash('Please log in to proceed to checkout.', 'warning')
        return redirect(url_for('login', next=request.url))
    cart_items = CartItem.query.filter_by(user_id=current_user.id).all()
    for item in cart_items:
        item.product = Product.query.get(item.product_id)
    total = sum(item.product.price * item.quantity for item in cart_items)
    if request.method == 'POST':
        name = request.form.get('name')
        phone = request.form.get('phone')
        address = request.form.get('address')
        if not name or not phone or not address:
            flash('Please fill in all required fields.', 'danger')
            return render_template('checkout.html', cart_items=cart_items, total=total)
        # M-Pesa payment integration
        success, message = initiate_stk_push(phone, int(total), name, 'Officechic order payment')
        flash(message, 'success' if success else 'danger')
        # Optionally clear cart after checkout if payment request sent
        if success:
            if current_user.is_authenticated:
                CartItem.query.filter_by(user_id=current_user.id).delete()
                db.session.commit()
            else:
                session['cart'] = {}
            return redirect(url_for('shop'))
        return render_template('checkout.html', cart_items=cart_items, total=total)
    return render_template('checkout.html', cart_items=cart_items, total=total)

from flask import jsonify
from requests.auth import HTTPBasicAuth

@app.route('/api/mpesa_payment', methods=['POST'])
def mpesa_payment():
    if request.method == 'POST':
        amount = request.form['amount']
        phone = request.form['phone']

        # Mock response since network is unavailable
        return jsonify({
            "message": "Simulated MPESA Prompt sent (network unavailable)",
            "response": {"ResponseCode": "0", "ResponseDescription": "Success"}
        })
