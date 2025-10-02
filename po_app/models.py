from __future__ import annotations

from datetime import datetime

from flask_login import UserMixin
from sqlalchemy import Enum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from . import db, login_manager


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, onupdate=datetime.utcnow
    )


class User(db.Model, UserMixin, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(unique=True, nullable=False)
    email: Mapped[str | None]
    password_hash: Mapped[str | None]
    is_admin: Mapped[bool] = mapped_column(default=False)
    is_active: Mapped[bool] = mapped_column(default=True)
    auth_source: Mapped[str] = mapped_column(default="ldap")

    purchase_orders: Mapped[list["PurchaseOrder"]] = relationship(back_populates="user")

    def get_id(self) -> str:
        return str(self.id)


@login_manager.user_loader
def load_user(user_id: str) -> User | None:
    return db.session.get(User, int(user_id))


class LdapConfig(db.Model, TimestampMixin):
    __tablename__ = "ldap_config"

    id: Mapped[int] = mapped_column(primary_key=True)
    server_uri: Mapped[str] = mapped_column(default="ldap://localhost:389")
    bind_dn: Mapped[str | None]
    bind_password: Mapped[str | None]
    user_search_base: Mapped[str | None]
    user_search_filter: Mapped[str] = mapped_column(
        default="(uid={username})", nullable=False
    )
    email_attribute: Mapped[str] = mapped_column(default="mail", nullable=False)


class Vendor(db.Model, TimestampMixin):
    __tablename__ = "vendors"

    id: Mapped[int] = mapped_column(primary_key=True)
    english_name: Mapped[str] = mapped_column(nullable=False)
    chinese_name: Mapped[str | None]
    address: Mapped[str | None]
    bank_info: Mapped[str | None]
    contact_info: Mapped[str | None]
    note: Mapped[str | None]
    status: Mapped[str] = mapped_column(
        Enum("pending", "approved", "rejected", name="vendor_status"),
        default="pending",
        nullable=False,
    )
    created_by_id: Mapped[int | None] = mapped_column(db.ForeignKey("users.id"))
    approved_by_id: Mapped[int | None] = mapped_column(db.ForeignKey("users.id"))
    approved_at: Mapped[datetime | None]
    rejection_reason: Mapped[str | None]

    created_by: Mapped[User | None] = relationship(foreign_keys=[created_by_id])
    approved_by: Mapped[User | None] = relationship(foreign_keys=[approved_by_id])

    purchase_orders: Mapped[list["PurchaseOrder"]] = relationship(back_populates="vendor")


class Address(db.Model, TimestampMixin):
    __tablename__ = "addresses"

    id: Mapped[int] = mapped_column(primary_key=True)
    label: Mapped[str] = mapped_column(nullable=False)
    address: Mapped[str] = mapped_column(nullable=False)
    address_type: Mapped[str] = mapped_column(
        Enum("ship", "bill", name="address_type"), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(default=True)

    ship_orders: Mapped[list["PurchaseOrder"]] = relationship(
        back_populates="ship_to",
        foreign_keys="PurchaseOrder.ship_to_id",
    )
    bill_orders: Mapped[list["PurchaseOrder"]] = relationship(
        back_populates="bill_to",
        foreign_keys="PurchaseOrder.bill_to_id",
    )


class PurchaseOrderNumberSequence(db.Model):
    __tablename__ = "po_number_sequence"

    id: Mapped[int] = mapped_column(primary_key=True, default=1)
    next_number: Mapped[int] = mapped_column(default=20000, nullable=False)


class PurchaseOrder(db.Model, TimestampMixin):
    __tablename__ = "purchase_orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[int] = mapped_column(unique=True, nullable=False)
    vendor_id: Mapped[int] = mapped_column(db.ForeignKey("vendors.id"), nullable=False)
    ship_to_id: Mapped[int] = mapped_column(db.ForeignKey("addresses.id"))
    bill_to_id: Mapped[int] = mapped_column(db.ForeignKey("addresses.id"))
    user_id: Mapped[int] = mapped_column(db.ForeignKey("users.id"), nullable=False)
    order_date: Mapped[datetime] = mapped_column(default=datetime.utcnow)
    payment_terms: Mapped[str | None]
    study_project: Mapped[str | None]
    notes: Mapped[str | None]

    vendor: Mapped[Vendor] = relationship(back_populates="purchase_orders")
    ship_to: Mapped[Address | None] = relationship(
        foreign_keys=[ship_to_id], back_populates="ship_orders"
    )
    bill_to: Mapped[Address | None] = relationship(
        foreign_keys=[bill_to_id], back_populates="bill_orders"
    )
    user: Mapped[User] = relationship(back_populates="purchase_orders")
    items: Mapped[list["PurchaseOrderItem"]] = relationship(
        back_populates="purchase_order", cascade="all, delete-orphan"
    )
    deletion_requests: Mapped[list["PurchaseOrderDeletionRequest"]] = relationship(
        back_populates="purchase_order", cascade="all, delete-orphan"
    )

    @property
    def total_amount(self) -> float:
        return sum(item.total_price for item in self.items)


class PurchaseOrderItem(db.Model, TimestampMixin):
    __tablename__ = "purchase_order_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    purchase_order_id: Mapped[int] = mapped_column(
        db.ForeignKey("purchase_orders.id"), nullable=False
    )
    description: Mapped[str] = mapped_column(nullable=False)
    uom: Mapped[str | None]
    quantity: Mapped[float] = mapped_column(default=1)
    unit_price: Mapped[float] = mapped_column(nullable=False)
    currency: Mapped[str] = mapped_column(default="CNY")

    purchase_order: Mapped[PurchaseOrder] = relationship(back_populates="items")

    @property
    def total_price(self) -> float:
        return float(self.quantity) * float(self.unit_price)


class PurchaseOrderDeletionRequest(db.Model, TimestampMixin):
    __tablename__ = "purchase_order_deletion_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    purchase_order_id: Mapped[int] = mapped_column(
        db.ForeignKey("purchase_orders.id"), nullable=False
    )
    requested_by_id: Mapped[int] = mapped_column(db.ForeignKey("users.id"), nullable=False)
    status: Mapped[str] = mapped_column(
        Enum("pending", "approved", "rejected", name="po_deletion_status"),
        default="pending",
        nullable=False,
    )
    reason: Mapped[str | None]
    reviewed_by_id: Mapped[int | None] = mapped_column(db.ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None]

    purchase_order: Mapped[PurchaseOrder] = relationship(back_populates="deletion_requests")
    requested_by: Mapped[User] = relationship(foreign_keys=[requested_by_id])
    reviewed_by: Mapped[User | None] = relationship(foreign_keys=[reviewed_by_id])


def get_next_po_number() -> int:
    seq = db.session.execute(
        db.select(PurchaseOrderNumberSequence).limit(1)
    ).scalar_one_or_none()
    if not seq:
        seq = PurchaseOrderNumberSequence(next_number=20000)
        db.session.add(seq)
        db.session.flush()
    number = seq.next_number
    seq.next_number += 1
    db.session.add(seq)
    return number


def get_vendor_choices() -> list[tuple[int, str]]:
    vendors = db.session.execute(
        db.select(Vendor).where(Vendor.status == "approved").order_by(Vendor.english_name)
    ).scalars()
    return [(vendor.id, vendor.english_name) for vendor in vendors]


def get_address_choices(address_type: str) -> list[tuple[int, str]]:
    addresses = db.session.execute(
        db.select(Address).where(
            Address.address_type == address_type, Address.is_active.is_(True)
        ).order_by(Address.label)
    ).scalars()
    return [(address.id, f"{address.label} - {address.address}") for address in addresses]
