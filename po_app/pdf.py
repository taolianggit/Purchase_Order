from __future__ import annotations

from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .models import PurchaseOrder


def _format_multiline(value: str | None) -> str:
    if not value:
        return ""
    return "<br/>".join(value.splitlines())


def _format_address(address) -> str:
    if not address:
        return ""
    parts = [address.label]
    parts.append(_format_multiline(address.address))
    return "<br/>".join(filter(None, parts))


def _format_vendor(vendor) -> str:
    lines = [vendor.english_name]
    if vendor.chinese_name:
        lines.append(vendor.chinese_name)
    if vendor.address:
        lines.append(_format_multiline(vendor.address))
    if vendor.bank_info:
        lines.append(f"Bank: {_format_multiline(vendor.bank_info)}")
    if vendor.contact_info:
        lines.append(f"Contact: {_format_multiline(vendor.contact_info)}")
    if vendor.note:
        lines.append(f"Note: {vendor.note}")
    return "<br/>".join(lines)


def build_purchase_order_pdf(purchase_order: PurchaseOrder) -> BytesIO:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
    )

    styles = getSampleStyleSheet()
    title_style = styles["Title"]
    title_style.fontSize = 18
    normal_style = styles["BodyText"]
    bold_style = ParagraphStyle("Bold", parent=normal_style, fontName="Helvetica-Bold")

    story = []
    story.append(Paragraph("PURCHASE ORDER", title_style))
    story.append(Spacer(1, 6 * mm))

    header_data = [
        [
            Paragraph("Purchase Order Number:", bold_style),
            Paragraph(str(purchase_order.number), normal_style),
            Paragraph("Order Date:", bold_style),
            Paragraph(purchase_order.order_date.strftime("%d-%b-%Y"), normal_style),
        ],
        [
            Paragraph("Prepared By:", bold_style),
            Paragraph(purchase_order.user.username, normal_style),
            Paragraph("Payment Terms:", bold_style),
            Paragraph(purchase_order.payment_terms or "", normal_style),
        ],
    ]
    header_table = Table(header_data, colWidths=[35 * mm, 55 * mm, 30 * mm, 50 * mm])
    header_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.whitesmoke),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.grey),
                ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(header_table)
    story.append(Spacer(1, 6 * mm))

    vendor_table = Table(
        [
            [
                Paragraph("Vendor", bold_style),
                Paragraph(_format_vendor(purchase_order.vendor), normal_style),
                Paragraph("Ship To", bold_style),
                Paragraph(_format_address(purchase_order.ship_to), normal_style),
            ],
            [
                Paragraph("Bill To", bold_style),
                Paragraph(_format_address(purchase_order.bill_to), normal_style),
                Paragraph("Study Project", bold_style),
                Paragraph(purchase_order.study_project or "", normal_style),
            ],
        ],
        colWidths=[25 * mm, 70 * mm, 25 * mm, 50 * mm],
    )
    vendor_table.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.5, colors.grey),
                ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(vendor_table)
    story.append(Spacer(1, 6 * mm))

    item_header = [
        "Item/UOM",
        "Item Description",
        "Study Project No.",
        "Unit Price",
        "Price",
        "Currency",
    ]
    data = [item_header]
    for item in purchase_order.items:
        qty = float(item.quantity)
        qty_display = str(int(qty)) if qty.is_integer() else f"{qty:.2f}"
        item_uom = item.uom or ""
        data.append(
            [
                f"{qty_display} {item_uom}".strip(),
                item.description,
                purchase_order.study_project or "",
                f"{item.unit_price:,.2f}",
                f"{item.total_price:,.2f}",
                item.currency,
            ]
        )

    total_label = Paragraph("<b>Total Amount</b>", normal_style)
    data.append([
        "",
        "",
        "",
        total_label,
        Paragraph(f"<b>{purchase_order.total_amount:,.2f}</b>", normal_style),
        "",
    ])

    table = Table(data, colWidths=[25 * mm, 55 * mm, 35 * mm, 25 * mm, 25 * mm, 20 * mm])
    table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -2), 0.25, colors.grey),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.grey),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E6E6E6")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("SPAN", (0, -1), (-4, -1)),
                ("ALIGN", (-3, -1), (-1, -1), "RIGHT"),
                ("ALIGN", (-3, 1), (-2, -2), "RIGHT"),
            ]
        )
    )
    story.append(table)
    story.append(Spacer(1, 8 * mm))

    if purchase_order.notes:
        story.append(Paragraph(f"<b>Notes:</b> {purchase_order.notes}", normal_style))
        story.append(Spacer(1, 4 * mm))

    doc.build(story)
    buffer.seek(0)
    return buffer
