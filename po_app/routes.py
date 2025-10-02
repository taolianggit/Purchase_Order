from __future__ import annotations

from datetime import datetime
from functools import wraps

from flask import (
    Blueprint,
    Response,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)
from flask_login import current_user, login_required, login_user, logout_user
from werkzeug.security import check_password_hash

from . import db
from .forms import (
    AddressForm,
    LdapConfigForm,
    LoginForm,
    PurchaseOrderDeletionForm,
    PurchaseOrderForm,
    VendorApplicationForm,
    VendorReviewForm,
)
from .ldap_utils import authenticate_via_ldap, get_active_ldap_config, sync_ldap_user
from .models import (
    Address,
    LdapConfig,
    PurchaseOrder,
    PurchaseOrderDeletionRequest,
    PurchaseOrderItem,
    Vendor,
    User,
    get_next_po_number,
)
from .pdf import build_purchase_order_pdf


auth_bp = Blueprint("auth", __name__)
main_bp = Blueprint("main", __name__)
admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def admin_required(view_func):
    @wraps(view_func)
    @login_required
    def wrapped(*args, **kwargs):
        if not current_user.is_admin:
            flash("Administrator access required", "warning")
            return redirect(url_for("main.index"))
        return view_func(*args, **kwargs)
    return wrapped


@auth_bp.route("/login", methods=["GET", "POST"])
def login() -> str | Response:
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))

    form = LoginForm()
    if form.validate_on_submit():
        username = form.username.data.strip()
        password = form.password.data
        user = db.session.execute(
            db.select(User).where(User.username == username)
        ).scalar_one_or_none()

        if user and user.auth_source == "local":
            if user.password_hash and check_password_hash(user.password_hash, password):
                login_user(user)
                flash("Logged in successfully", "success")
                return redirect(request.args.get("next") or url_for("main.index"))
            flash("Invalid credentials", "danger")
        else:
            ldap_result = authenticate_via_ldap(username, password)
            if ldap_result.success:
                user = sync_ldap_user(username, ldap_result.email)
                login_user(user)
                flash("Logged in via LDAP", "success")
                return redirect(request.args.get("next") or url_for("main.index"))
            flash(ldap_result.error or "LDAP authentication failed", "danger")

    return render_template("auth/login.html", form=form)


@auth_bp.route("/logout")
@login_required
def logout() -> Response:
    logout_user()
    flash("You have been logged out", "info")
    return redirect(url_for("auth.login"))


@main_bp.route("/")
@login_required
def index() -> str:
    orders = db.session.execute(
        db.select(PurchaseOrder).order_by(PurchaseOrder.created_at.desc()).limit(20)
    ).scalars()
    pending_vendor_count = db.session.execute(
        db.select(db.func.count()).select_from(Vendor).where(Vendor.status == "pending")
    ).scalar_one()
    deletion_requests_count = db.session.execute(
        db.select(db.func.count())
        .select_from(PurchaseOrderDeletionRequest)
        .where(PurchaseOrderDeletionRequest.status == "pending")
    ).scalar_one()
    return render_template(
        "index.html",
        orders=orders,
        pending_vendor_count=pending_vendor_count,
        deletion_requests_count=deletion_requests_count,
    )


@main_bp.route("/vendors")
@login_required
def vendors() -> str:
    approved_vendors = db.session.execute(
        db.select(Vendor).where(Vendor.status == "approved").order_by(Vendor.english_name)
    ).scalars()
    return render_template("vendors/list.html", vendors=approved_vendors)


@main_bp.route("/vendors/apply", methods=["GET", "POST"])
@login_required
def apply_vendor() -> str | Response:
    form = VendorApplicationForm()
    if form.validate_on_submit():
        vendor = Vendor(
            english_name=form.english_name.data,
            chinese_name=form.chinese_name.data,
            address=form.address.data,
            bank_info=form.bank_info.data,
            contact_info=form.contact_info.data,
            note=form.note.data,
            status="pending",
            created_by=current_user,
        )
        db.session.add(vendor)
        db.session.commit()
        flash("Vendor application submitted for approval", "success")
        return redirect(url_for("main.vendors"))
    return render_template("vendors/apply.html", form=form)


@main_bp.route("/purchase_orders/new", methods=["GET", "POST"])
@login_required
def create_purchase_order() -> str | Response:
    form = PurchaseOrderForm()
    form.refresh_choices()
    if form.validate_on_submit():
        if not form.vendor_id.choices:
            flash("No approved vendors available", "warning")
            return redirect(url_for("main.apply_vendor"))

        po = PurchaseOrder(
            number=get_next_po_number(),
            vendor_id=form.vendor_id.data,
            ship_to_id=form.ship_to_id.data or None,
            bill_to_id=form.bill_to_id.data or None,
            user=current_user,
            order_date=datetime.combine(form.order_date.data, datetime.min.time()),
            payment_terms=form.payment_terms.data,
            study_project=form.study_project.data,
            notes=form.notes.data,
        )
        db.session.add(po)
        db.session.flush()

        for item_form in form.items.entries:
            if not item_form.form.description.data:
                continue
            item = PurchaseOrderItem(
                purchase_order=po,
                description=item_form.form.description.data,
                uom=item_form.form.uom.data,
                quantity=item_form.form.quantity.data or 1,
                unit_price=item_form.form.unit_price.data,
                currency=item_form.form.currency.data,
            )
            db.session.add(item)

        if not po.items:
            db.session.rollback()
            flash("At least one item is required", "warning")
            return redirect(url_for("main.create_purchase_order"))

        db.session.commit()
        flash(f"Purchase order {po.number} created", "success")
        return redirect(url_for("main.view_purchase_order", po_id=po.id))

    return render_template("purchase_orders/new.html", form=form)


@main_bp.route("/purchase_orders/<int:po_id>")
@login_required
def view_purchase_order(po_id: int) -> str:
    po = db.session.get(PurchaseOrder, po_id)
    if not po:
        flash("Purchase order not found", "warning")
        return redirect(url_for("main.index"))
    deletion_form = PurchaseOrderDeletionForm()
    return render_template("purchase_orders/detail.html", purchase_order=po, deletion_form=deletion_form)


@main_bp.route("/purchase_orders/<int:po_id>/pdf")
@login_required
def download_purchase_order(po_id: int) -> Response:
    po = db.session.get(PurchaseOrder, po_id)
    if not po:
        flash("Purchase order not found", "warning")
        return redirect(url_for("main.index"))

    pdf_bytes = build_purchase_order_pdf(po)
    filename = f"PO_{po.number}.pdf"
    return send_file(
        pdf_bytes,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=filename,
    )


@main_bp.route("/purchase_orders/<int:po_id>/request-deletion", methods=["POST"])
@login_required
def request_po_deletion(po_id: int) -> Response:
    po = db.session.get(PurchaseOrder, po_id)
    if not po:
        flash("Purchase order not found", "warning")
        return redirect(url_for("main.index"))

    if po.user != current_user and not current_user.is_admin:
        flash("You are not allowed to request deletion for this PO", "danger")
        return redirect(url_for("main.view_purchase_order", po_id=po.id))

    form = PurchaseOrderDeletionForm()
    if form.validate_on_submit():
        request_entry = PurchaseOrderDeletionRequest(
            purchase_order=po,
            requested_by=current_user,
            status="pending",
            reason=form.reason.data,
        )
        db.session.add(request_entry)
        db.session.commit()
        flash("Deletion request submitted", "info")
    else:
        flash("Invalid request", "danger")

    return redirect(url_for("main.view_purchase_order", po_id=po.id))


@admin_bp.route("/vendors/pending")
@admin_required
def review_vendors() -> str:
    pending_vendors = db.session.execute(
        db.select(Vendor).where(Vendor.status == "pending").order_by(Vendor.created_at)
    ).scalars()
    return render_template("admin/vendors_pending.html", vendors=pending_vendors)


@admin_bp.route("/vendors/<int:vendor_id>", methods=["GET", "POST"])
@admin_required
def manage_vendor(vendor_id: int) -> str | Response:
    vendor = db.session.get(Vendor, vendor_id)
    if not vendor:
        flash("Vendor not found", "warning")
        return redirect(url_for("admin.review_vendors"))

    form = VendorReviewForm()
    if form.validate_on_submit():
        if form.approve.data:
            vendor.status = "approved"
            vendor.approved_by = current_user
            vendor.approved_at = datetime.utcnow()
            vendor.rejection_reason = None
            db.session.add(vendor)
            db.session.commit()
            flash("Vendor approved", "success")
        elif form.reject.data:
            vendor.status = "rejected"
            vendor.rejection_reason = form.rejection_reason.data
            vendor.approved_by = current_user
            vendor.approved_at = datetime.utcnow()
            db.session.add(vendor)
            db.session.commit()
            flash("Vendor rejected", "info")
        return redirect(url_for("admin.review_vendors"))

    return render_template("admin/vendor_detail.html", vendor=vendor, form=form)


@admin_bp.route("/addresses")
@admin_required
def list_addresses() -> str:
    addresses = db.session.execute(
        db.select(Address).order_by(Address.address_type, Address.label)
    ).scalars()
    return render_template("admin/addresses.html", addresses=addresses)


@admin_bp.route("/addresses/new", methods=["GET", "POST"])
@admin_required
def create_address() -> str | Response:
    form = AddressForm()
    if form.validate_on_submit():
        address = Address(
            label=form.label.data,
            address=form.address.data,
            address_type=form.address_type.data,
            is_active=form.is_active.data,
        )
        db.session.add(address)
        db.session.commit()
        flash("Address saved", "success")
        return redirect(url_for("admin.list_addresses"))
    return render_template("admin/address_form.html", form=form)


@admin_bp.route("/addresses/<int:address_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_address(address_id: int) -> str | Response:
    address = db.session.get(Address, address_id)
    if not address:
        flash("Address not found", "warning")
        return redirect(url_for("admin.list_addresses"))

    form = AddressForm(obj=address)
    if form.validate_on_submit():
        address.label = form.label.data
        address.address = form.address.data
        address.address_type = form.address_type.data
        address.is_active = form.is_active.data
        db.session.add(address)
        db.session.commit()
        flash("Address updated", "success")
        return redirect(url_for("admin.list_addresses"))
    return render_template("admin/address_form.html", form=form, address=address)


@admin_bp.route("/ldap", methods=["GET", "POST"])
@admin_required
def configure_ldap() -> str | Response:
    config = get_active_ldap_config()
    form = LdapConfigForm(obj=config)
    if form.validate_on_submit():
        if not config:
            config = LdapConfig()
        config.server_uri = form.server_uri.data
        config.bind_dn = form.bind_dn.data
        config.bind_password = form.bind_password.data or config.bind_password
        config.user_search_base = form.user_search_base.data
        config.user_search_filter = form.user_search_filter.data
        config.email_attribute = form.email_attribute.data
        db.session.add(config)
        db.session.commit()
        flash("LDAP configuration saved", "success")
        return redirect(url_for("admin.configure_ldap"))
    return render_template("admin/ldap_config.html", form=form)


@admin_bp.route("/purchase_orders/deletion_requests", methods=["GET", "POST"])
@admin_required
def manage_deletion_requests() -> str | Response:
    pending_requests = db.session.execute(
        db.select(PurchaseOrderDeletionRequest)
        .where(PurchaseOrderDeletionRequest.status == "pending")
        .order_by(PurchaseOrderDeletionRequest.created_at)
    ).scalars()
    return render_template("admin/deletion_requests.html", requests=pending_requests)


@admin_bp.route(
    "/purchase_orders/deletion_requests/<int:request_id>/<string:action>",
    methods=["POST"],
)
@admin_required
def handle_deletion_request(request_id: int, action: str) -> Response:
    deletion_request = db.session.get(PurchaseOrderDeletionRequest, request_id)
    if not deletion_request:
        flash("Request not found", "warning")
        return redirect(url_for("admin.manage_deletion_requests"))

    if action not in {"approve", "reject"}:
        flash("Invalid action", "danger")
        return redirect(url_for("admin.manage_deletion_requests"))

    deletion_request.status = "approved" if action == "approve" else "rejected"
    deletion_request.reviewed_by = current_user
    deletion_request.reviewed_at = datetime.utcnow()
    db.session.add(deletion_request)

    if action == "approve":
        db.session.delete(deletion_request.purchase_order)

    db.session.commit()
    flash("Deletion request processed", "success")
    return redirect(url_for("admin.manage_deletion_requests"))
