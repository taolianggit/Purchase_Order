from __future__ import annotations

from datetime import date

from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    DateField,
    FieldList,
    FloatField,
    FormField,
    PasswordField,
    SelectField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.validators import DataRequired, Length, Optional

from .models import get_address_choices, get_vendor_choices


CURRENCY_CHOICES = [
    ("CNY", "CNY"),
    ("USD", "USD"),
    ("EUR", "EUR"),
    ("CAD", "CAD"),
    ("HKD", "HKD"),
]


class LoginForm(FlaskForm):
    username = StringField("Username", validators=[DataRequired(), Length(max=128)])
    password = PasswordField("Password", validators=[DataRequired()])
    submit = SubmitField("Sign In")


class VendorApplicationForm(FlaskForm):
    english_name = StringField("English Name", validators=[DataRequired(), Length(max=255)])
    chinese_name = StringField("Chinese Name", validators=[Optional(), Length(max=255)])
    address = TextAreaField("Address", validators=[Optional()])
    bank_info = TextAreaField("Bank Account Info", validators=[Optional()])
    contact_info = TextAreaField("Contact Info", validators=[Optional()])
    note = TextAreaField("Notes", validators=[Optional()])
    submit = SubmitField("Submit Application")


class VendorReviewForm(FlaskForm):
    approve = SubmitField("Approve")
    reject = SubmitField("Reject")
    rejection_reason = TextAreaField("Rejection Reason", validators=[Optional()])


class AddressForm(FlaskForm):
    label = StringField("Label", validators=[DataRequired(), Length(max=255)])
    address = TextAreaField("Address", validators=[DataRequired()])
    address_type = SelectField(
        "Type",
        choices=[("ship", "Ship To"), ("bill", "Bill To")],
        validators=[DataRequired()],
    )
    is_active = BooleanField("Active", default=True)
    submit = SubmitField("Save")


class PurchaseOrderItemForm(FlaskForm):
    description = StringField("Item Description", validators=[DataRequired(), Length(max=255)])
    uom = StringField("UOM", validators=[Optional(), Length(max=64)])
    quantity = FloatField("Quantity", validators=[Optional()], default=1)
    unit_price = FloatField("Unit Price", validators=[DataRequired()])
    currency = SelectField("Currency", choices=CURRENCY_CHOICES, validators=[DataRequired()])


class PurchaseOrderForm(FlaskForm):
    vendor_id = SelectField("Vendor", coerce=int, validators=[DataRequired()])
    ship_to_id = SelectField("Ship To", coerce=int, validators=[Optional()])
    bill_to_id = SelectField("Bill To", coerce=int, validators=[Optional()])
    order_date = DateField("Order Date", default=date.today, validators=[DataRequired()])
    payment_terms = StringField("Payment Terms", validators=[Optional(), Length(max=255)])
    study_project = StringField(
        "Study Project", validators=[Optional(), Length(max=255)],
        description="Use '/' to separate multiple project numbers (e.g., P2900/P2933).",
    )
    notes = TextAreaField("Notes", validators=[Optional()])
    items = FieldList(FormField(PurchaseOrderItemForm), min_entries=1, max_entries=20)
    submit = SubmitField("Create Purchase Order")

    def refresh_choices(self) -> None:
        vendors = get_vendor_choices()
        self.vendor_id.choices = vendors
        ship_choices = get_address_choices("ship")
        bill_choices = get_address_choices("bill")
        self.ship_to_id.choices = [(0, "-- Select --")] + ship_choices
        self.bill_to_id.choices = [(0, "-- Select --")] + bill_choices
        if not self.ship_to_id.data:
            self.ship_to_id.data = 0
        if not self.bill_to_id.data:
            self.bill_to_id.data = 0


class LdapConfigForm(FlaskForm):
    server_uri = StringField("Server URI", validators=[DataRequired(), Length(max=255)])
    bind_dn = StringField("Bind DN", validators=[Optional(), Length(max=255)])
    bind_password = PasswordField("Bind Password", validators=[Optional()])
    user_search_base = StringField("User Search Base", validators=[Optional(), Length(max=255)])
    user_search_filter = StringField(
        "User Search Filter",
        validators=[DataRequired(), Length(max=255)],
        default="(uid={username})",
    )
    email_attribute = StringField(
        "Email Attribute",
        validators=[DataRequired(), Length(max=255)],
        default="mail",
    )
    submit = SubmitField("Save Configuration")


class PurchaseOrderDeletionForm(FlaskForm):
    reason = TextAreaField("Reason", validators=[Optional(), Length(max=500)])
    submit = SubmitField("Submit Request")
