from app import create_app
from app.extensions import db
from app.models import Vendor, PurchaseOrder, PurchaseOrderItem, User
from datetime import date
from decimal import Decimal


def test_create_vendor_and_po(tmp_path, monkeypatch):
    db_file = tmp_path / 'test.db'
    monkeypatch.setenv('DATABASE_URL', f'sqlite:///{db_file}')
    app = create_app()

    with app.app_context():
        u = User.query.filter_by(username='admin').first()
        v = Vendor(name='Vendor A', vendor_code='V001')
        db.session.add(v)
        db.session.commit()

        po = PurchaseOrder(po_number='PO-001', order_date=date.today(), vendor_id=v.id, requester_id=u.id)
        db.session.add(po)
        db.session.flush()
        item = PurchaseOrderItem(
            purchase_order_id=po.id,
            item_uom='EA',
            description='Test Item',
            quantity=Decimal('2'),
            item_price=Decimal('10.50'),
        )
        db.session.add(item)
        db.session.commit()

        saved = PurchaseOrder.query.filter_by(po_number='PO-001').first()
        assert saved is not None
        assert saved.total_amount == Decimal('21.00')
