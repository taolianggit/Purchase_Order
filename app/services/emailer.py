import smtplib
from email.message import EmailMessage
from ..models import SMTPSettings


def send_purchase_order_email(po, pdf_bytes: bytes, recipient: str) -> None:
    smtp = SMTPSettings.query.order_by(SMTPSettings.id.desc()).first()
    if not smtp:
        raise RuntimeError('SMTP settings are not configured.')

    msg = EmailMessage()
    msg['Subject'] = f'Purchase Order {po.po_number}'
    msg['From'] = smtp.sender_email
    msg['To'] = recipient
    msg.set_content(f'Please find attached purchase order {po.po_number}.')
    msg.add_attachment(pdf_bytes, maintype='application', subtype='pdf', filename=f'PO-{po.po_number}.pdf')

    with smtplib.SMTP(smtp.host, smtp.port, timeout=15) as server:
        if smtp.use_tls:
            server.starttls()
        if smtp.username:
            server.login(smtp.username, smtp.password or '')
        server.send_message(msg)
