from io import BytesIO
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


def build_purchase_order_pdf(po) -> bytes:
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4

    pdf.setFont('Helvetica-Bold', 18)
    pdf.drawString(50, height - 50, 'PURCHASE ORDER')

    pdf.setFont('Helvetica', 12)
    y = height - 90
    lines = [
        f'PO Number: {po.po_number}',
        f'PO Date: {po.order_date}',
        f'Vendor: {po.vendor.name}',
        f'Vendor Email: {po.vendor.email or "N/A"}',
        f'Requested By: {po.requester.username}',
        f'Currency: {po.currency}',
        f'Quote Number: {po.quote_number or "N/A"}',
        'Ship To:',
        po.ship_to or 'N/A',
        'Bill To:',
        po.bill_to or 'N/A',
    ]

    for line in lines:
        pdf.drawString(50, y, str(line))
        y -= 18

    y -= 10
    pdf.setFont('Helvetica-Bold', 12)
    pdf.drawString(50, y, 'Items')
    y -= 20
    pdf.setFont('Helvetica', 11)

    for item in po.items:
        row = (
            f"{item.quantity} {item.item_uom} | {item.description} | "
            f"Unit: {item.item_price} | Ext: {item.extended_price}"
        )
        pdf.drawString(50, y, row[:120])
        y -= 16
        if y < 80:
            pdf.showPage()
            y = height - 50

    pdf.setFont('Helvetica-Bold', 12)
    pdf.drawString(50, y - 10, f'Total Amount: {po.total_amount} {po.currency}')

    pdf.save()
    return buffer.getvalue()
