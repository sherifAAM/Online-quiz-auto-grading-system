from models import db, AuditLog

def record(action, user_id=None, target_type=None, target_id=None, details=None):
    db.session.add(AuditLog(action=action, user_id=user_id, target_type=target_type, target_id=target_id, details=details))
