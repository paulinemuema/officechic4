from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from app import db
from app.models import Product

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

# View single product route
@admin_bp.route('/view_product/<int:product_id>')
def view_product(product_id):
    prod = Product.query.get(product_id)
    if not prod:
        flash('Product not found.', 'danger')
        return redirect(url_for('admin.dashboard'))
    return render_template('admin/view_product.html', product=prod)

@admin_bp.route('/')
def dashboard():
    categories = db.session.query(Product.category).distinct().all()
    return render_template('admin/dashboard.html', categories=[c[0] for c in categories])

@admin_bp.route('/add_category', methods=['POST'])
def add_category():
    category = request.form.get('category')
    if category:
        # Add a dummy product to create the category (or use a Category model)
        prod = Product(name='Temp', description='', price=0, image='', category=category, size='', color='')
        db.session.add(prod)
        db.session.commit()
        flash(f'Category "{category}" added.', 'success')
    return redirect(url_for('admin.dashboard'))

@admin_bp.route('/delete_category/<category>', methods=['POST'])
def delete_category(category):
    Product.query.filter_by(category=category).delete()
    db.session.commit()
    flash(f'Category "{category}" deleted.', 'success')
    return redirect(url_for('admin.dashboard'))

@admin_bp.route('/category/<category>')
def manage_category(category):
    products = Product.query.filter_by(category=category).all()
    return render_template('admin/manage_category.html', category=category, products=products)

import os
from werkzeug.utils import secure_filename

@admin_bp.route('/category/<category>/add_product', methods=['POST'])
def add_product(category):
    name = request.form.get('name')
    description = request.form.get('description')
    price = request.form.get('price')
    size = request.form.get('size')
    color = request.form.get('color')
    image_file = request.files.get('image_file')
    image_filename = ''
    if image_file and image_file.filename:
        filename = secure_filename(image_file.filename)
        image_path = os.path.join(current_app.static_folder, 'images', filename)
        image_file.save(image_path)
        image_filename = filename
    else:
        image_filename = request.form.get('image') or ''
    prod = Product(name=name, description=description, price=price, image=image_filename, category=category, size=size, color=color)
    db.session.add(prod)
    db.session.commit()
    flash('Product added.', 'success')
    return redirect(url_for('admin.manage_category', category=category))


# Edit product route
@admin_bp.route('/edit_product/<int:product_id>', methods=['GET', 'POST'])
def edit_product(product_id):
    prod = Product.query.get(product_id)
    if not prod:
        flash('Product not found.', 'danger')
        return redirect(url_for('admin.dashboard'))
    if request.method == 'POST':
        prod.name = request.form.get('name')
        prod.description = request.form.get('description')
        prod.price = request.form.get('price')
        prod.size = request.form.get('size')
        prod.color = request.form.get('color')
        image_file = request.files.get('image_file')
        if image_file and image_file.filename:
            filename = secure_filename(image_file.filename)
            image_path = os.path.join(current_app.static_folder, 'images', filename)
            image_file.save(image_path)
            prod.image = filename
        else:
            image_text = request.form.get('image')
            if image_text:
                prod.image = image_text
        db.session.commit()
        flash('Product updated.', 'success')
        return redirect(url_for('admin.manage_category', category=prod.category))
    return render_template('admin/edit_product.html', product=prod)

@admin_bp.route('/delete_product/<int:product_id>', methods=['POST'])
def delete_product(product_id):
    prod = Product.query.get(product_id)
    if prod:
        category = prod.category
        db.session.delete(prod)
        db.session.commit()
        flash('Product deleted.', 'success')
        return redirect(url_for('admin.manage_category', category=category))
    flash('Product not found.', 'danger')
    return redirect(url_for('admin.dashboard'))
