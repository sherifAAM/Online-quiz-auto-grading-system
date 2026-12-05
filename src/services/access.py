from functools import wraps
from flask import g, session, redirect, url_for, request, abort
from models import db, User
from services import audit

def current_user():
    uid = session.get("uid")
    u = db.session.get(User, uid) if uid else None
    return u if u and u.status == "Active" else None

def deny(user, why):
    audit.record("ACCESS_DENIED", user.user_id if user else None, "request", None, f"{request.method} {request.path}: {why}")
    db.session.commit()
    abort(403)

def role_required(*roles):  # FR-03: checked on the server for every request
    def deco(f):
        @wraps(f)
        def wrapper(*a, **k):
            if not g.user:
                session.clear()
                return redirect(url_for("auth.login", next=request.path))
            if g.user.role not in roles:
                deny(g.user, "role")
            return f(*a, **k)
        return wrapper
    return deco
