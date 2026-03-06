from datetime import date
from decimal import Decimal
from io import BytesIO
from flask import render_template, request, redirect, url_for, flash, send_file
from flask_login import login_user, logout_user, login_required, current_user
from .extensions import db
from .models import User, Vendor, PurchaseOrder, PurchaseOrderItem, SMTPSettings, AuditLog
from .services.audit import log_action
from .services.pdf import build_purchase_order_pdf
from .services.emailer import send_purchase_order_email


def register_routes(app):
    @app.route('/')
    def home():
        if current_user.is_authenticated:
            return redirect(url_for('dashboard'))
        return redirect(url_for('login'))

    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if request.method == 'POST':
            username = request.form['username']
            password = request.form['password']
            user = User.query.filter_by(username=username).first()
            if user and user.check_password(password) and user.is_active_user:
                login_user(user)
                log_action('login', 'User', str(user.id))
                return redirect(url_for('dashboard'))
            flash('Invalid credentials or inactive user.')
        return render_template('login.html')

    @app.route('/logout')
    @login_required
    def logout():
        log_action('logout', 'User', str(current_user.id))
        logout_user()
        return redirect(url_for('login'))

    @app.route('/dashboard')
    @login_required
    def dashboard():
        return render_template(
            'dashboard.html',
            po_count=PurchaseOrder.query.count(),
            vendor_count=Vendor.query.count(),
            user_count=User.query.count(),
        )

    @app.route('/users', methods=['GET', 'POST'])
    @login_required
    def users():
        if current_user.role != 'admin':
            flash('Admin only.')
            return redirect(url_for('dashboard'))

        if request.method == 'POST':
            user = User(
                username=request.form['username'],
                email=request.form['email'],
                role=request.form.get('role', 'user'),
            )
            user.set_password(request.form['password'])
            db.session.add(user)
            db.session.commit()
            log_action('create', 'User', str(user.id), f'username={user.username}')
            flash('User created.')
            return redirect(url_for('users'))

        return render_template('users.html', users=User.query.order_by(User.id.desc()).all())

    @app.route('/vendors', methods=['GET', 'POST'])
    @login_required
    def vendors():
        if request.method == 'POST':
            vendor = Vendor(
                name=request.form['name'],
                vendor_code=request.form['vendor_code'],
                email=request.form.get('email'),
                phone=request.form.get('phone'),
                payment_terms=request.form.get('payment_terms'),
                tax_id=request.form.get('tax_id'),
                address=request.form.get('address'),
            )
            db.session.add(vendor)
            db.session.commit()
            log_action('create', 'Vendor', str(vendor.id), f'name={vendor.name}')
            flash('Vendor added.')
            return redirect(url_for('vendors'))

        return render_template('vendors.html', vendors=Vendor.query.order_by(Vendor.id.desc()).all())

    @app.route('/purchase-orders', methods=['GET', 'POST'])
    @login_required
    def purchase_orders():
        vendors = Vendor.query.filter_by(is_active=True).all()
        if request.method == 'POST':
            po = PurchaseOrder(
                po_number=request.form['po_number'],
                order_date=date.fromisoformat(request.form['order_date']),
                vendor_id=int(request.form['vendor_id']),
                requester_id=current_user.id,
                ship_to=request.form.get('ship_to'),
                bill_to=request.form.get('bill_to'),
                bill_to_email=request.form.get('bill_to_email'),
                currency=request.form.get('currency', 'CNY'),
                quote_number=request.form.get('quote_number'),
                comments=request.form.get('comments'),
            )
            db.session.add(po)
            db.session.flush()

            descriptions = request.form.getlist('item_description[]')
            uoms = request.form.getlist('item_uom[]')
            quantities = request.form.getlist('item_quantity[]')
            prices = request.form.getlist('item_price[]')
            catalogs = request.form.getlist('item_catalog[]')

            for i, description in enumerate(descriptions):
                if not description.strip():
                    continue
                item = PurchaseOrderItem(
                    purchase_order_id=po.id,
                    description=description,
                    item_uom=uoms[i] if i < len(uoms) else 'EA',
                    quantity=Decimal(quantities[i] or '1'),
                    item_price=Decimal(prices[i] or '0'),
                    vendor_catalog_number=catalogs[i] if i < len(catalogs) else None,
                )
                db.session.add(item)

            db.session.commit()
            log_action('create', 'PurchaseOrder', str(po.id), f'po_number={po.po_number}')
            flash('Purchase order created.')
            return redirect(url_for('purchase_orders'))

        return render_template(
            'purchase_orders.html',
            vendors=vendors,
            purchase_orders=PurchaseOrder.query.order_by(PurchaseOrder.id.desc()).all(),
        )

    @app.route('/purchase-orders/<int:po_id>/pdf')
    @login_required
    def purchase_order_pdf(po_id: int):
        po = PurchaseOrder.query.get_or_404(po_id)
        pdf_bytes = build_purchase_order_pdf(po)
        log_action('export_pdf', 'PurchaseOrder', str(po.id))
        return send_file(
            BytesIO(pdf_bytes),
            mimetype='application/pdf',
            as_attachment=True,
            download_name=f'PO-{po.po_number}.pdf',
        )

    @app.route('/purchase-orders/<int:po_id>/send', methods=['POST'])
    @login_required
    def purchase_order_send(po_id: int):
        po = PurchaseOrder.query.get_or_404(po_id)
        recipient = request.form.get('recipient') or po.bill_to_email or po.vendor.email
        try:
            pdf_bytes = build_purchase_order_pdf(po)
            send_purchase_order_email(po, pdf_bytes, recipient)
            log_action('email_sent', 'PurchaseOrder', str(po.id), f'to={recipient}')
            flash('Email sent successfully.')
        except Exception as exc:  # noqa: BLE001
            log_action('email_failed', 'PurchaseOrder', str(po.id), str(exc))
            flash(f'Email failed: {exc}')
        return redirect(url_for('purchase_orders'))

    @app.route('/settings/smtp', methods=['GET', 'POST'])
    @login_required
    def smtp_settings():
        if request.method == 'POST':
            settings = SMTPSettings(
                host=request.form['host'],
                port=int(request.form['port']),
                username=request.form.get('username'),
                password=request.form.get('password'),
                sender_email=request.form['sender_email'],
                use_tls=bool(request.form.get('use_tls')),
            )
            db.session.add(settings)
            db.session.commit()
            log_action('update', 'SMTPSettings', str(settings.id), f'host={settings.host}')
            flash('SMTP settings saved.')
            return redirect(url_for('smtp_settings'))

        latest = SMTPSettings.query.order_by(SMTPSettings.id.desc()).first()
        return render_template('smtp.html', settings=latest)

    @app.route('/audit-logs')
    @login_required
    def audit_logs():
        logs = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(200).all()
        return render_template('audit_logs.html', logs=logs)
