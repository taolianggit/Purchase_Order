from datetime import datetime
from decimal import Decimal
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from .extensions import db


class TimestampMixin:
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class User(UserMixin, TimestampMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    role = db.Column(db.String(20), default='user', nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    is_active_user = db.Column(db.Boolean, default=True, nullable=False)

    created_purchase_orders = db.relationship('PurchaseOrder', backref='requester', lazy=True)

    def set_password(self, raw_password: str) -> None:
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        return check_password_hash(self.password_hash, raw_password)


class Vendor(TimestampMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    vendor_code = db.Column(db.String(50), unique=True, nullable=False)
    email = db.Column(db.String(200), nullable=True)
    phone = db.Column(db.String(50), nullable=True)
    payment_terms = db.Column(db.String(120), nullable=True)
    tax_id = db.Column(db.String(120), nullable=True)
    address = db.Column(db.Text, nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)


class PurchaseOrder(TimestampMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    po_number = db.Column(db.String(50), unique=True, nullable=False)
    order_date = db.Column(db.Date, nullable=False)
    vendor_id = db.Column(db.Integer, db.ForeignKey('vendor.id'), nullable=False)
    requester_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

    ship_to = db.Column(db.Text, nullable=True)
    bill_to = db.Column(db.Text, nullable=True)
    bill_to_email = db.Column(db.String(200), nullable=True)
    currency = db.Column(db.String(10), default='CNY', nullable=False)
    quote_number = db.Column(db.String(100), nullable=True)
    comments = db.Column(db.Text, nullable=True)

    vendor = db.relationship('Vendor', backref='purchase_orders')
    items = db.relationship('PurchaseOrderItem', backref='purchase_order', cascade='all, delete-orphan', lazy=True)

    @property
    def total_amount(self) -> Decimal:
        return sum((item.extended_price for item in self.items), Decimal('0.00'))


class PurchaseOrderItem(TimestampMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    purchase_order_id = db.Column(db.Integer, db.ForeignKey('purchase_order.id'), nullable=False)
    item_uom = db.Column(db.String(20), nullable=False)
    description = db.Column(db.String(500), nullable=False)
    vendor_catalog_number = db.Column(db.String(100), nullable=True)
    quantity = db.Column(db.Numeric(12, 2), nullable=False, default=1)
    item_price = db.Column(db.Numeric(12, 2), nullable=False)

    @property
    def extended_price(self) -> Decimal:
        return (self.quantity or Decimal('0')) * (self.item_price or Decimal('0'))


class SMTPSettings(TimestampMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    host = db.Column(db.String(255), nullable=False)
    port = db.Column(db.Integer, nullable=False, default=587)
    username = db.Column(db.String(255), nullable=True)
    password = db.Column(db.String(255), nullable=True)
    use_tls = db.Column(db.Boolean, default=True, nullable=False)
    sender_email = db.Column(db.String(255), nullable=False)


class AuditLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    actor = db.Column(db.String(120), nullable=False)
    action = db.Column(db.String(200), nullable=False)
    entity_type = db.Column(db.String(120), nullable=False)
    entity_id = db.Column(db.String(120), nullable=True)
    details = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
