from flask_login import current_user
from ..extensions import db
from ..models import AuditLog


def log_action(action: str, entity_type: str, entity_id: str | None = None, details: str | None = None) -> None:
    actor = current_user.username if getattr(current_user, 'is_authenticated', False) else 'system'
    entry = AuditLog(actor=actor, action=action, entity_type=entity_type, entity_id=entity_id, details=details)
    db.session.add(entry)
    db.session.commit()
