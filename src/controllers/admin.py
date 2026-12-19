import secrets
from datetime import datetime, timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash, g
from werkzeug.security import generate_password_hash
from models import db, User, AuditLog, Attempt
from services.access import role_required
from services import audit
from controllers.auth import EMAIL

bp = Blueprint("admin", __name__, url_prefix="/admin")
ROLES = ("Student", "Instructor", "Administrator")

def snapshot(u): return f"name={u.full_name}, email={u.email}, role={u.role}, status={u.status}"
def active_admins(): return User.query.filter_by(role="Administrator", status="Active").count()
def temp_password(): return secrets.token_urlsafe(8) + "a1"

@bp.route("/users")
@role_required("Administrator")
def users():
    return render_template("admin_users.html", users=User.query.order_by(User.user_id).all(), roles=ROLES)

@bp.post("/users")  # FR-04: create Instructor or Administrator accounts
@role_required("Administrator")
def create_user():
    f = request.form
    name, email, role = f.get("full_name", "").strip(), f.get("email", "").strip().lower(), f.get("role")
    errs = []
    if not name: errs.append("Full name is required.")
    if not EMAIL.match(email): errs.append("Enter a valid email address.")
    elif User.query.filter_by(email=email).first(): errs.append("This email is already registered.")
    if role not in ("Instructor", "Administrator"): errs.append("Choose Instructor or Administrator.")
    if errs:
        for e in errs: flash(e)
    else:
        temp = temp_password()
        u = User(full_name=name, email=email, role=role, status="Active", department=f.get("department", "").strip() or None,
                 password_hash=generate_password_hash(temp), must_change_password=True)
        db.session.add(u); db.session.flush()
        audit.record("USER_CREATED", g.user.user_id, "user", u.user_id, snapshot(u)); db.session.commit()
        flash(f"Account created. Temporary password for {email}: {temp} (shown once, must be changed at first login).")
    return redirect(url_for("admin.users"))

@bp.post("/users/<int:uid>/edit")
@role_required("Administrator")
def edit_user(uid):
    u, f, old = db.get_or_404(User, uid), request.form, None
    old = snapshot(u)
    name, email, role, status = f.get("full_name", "").strip(), f.get("email", "").strip().lower(), f.get("role"), f.get("status")
    errs = []
    if not name: errs.append("Full name is required.")
    if not EMAIL.match(email): errs.append("Enter a valid email address.")
    elif User.query.filter(User.email == email, User.user_id != uid).first(): errs.append("This email is already registered.")
    if role not in ROLES or status not in ("Active", "Deactivated"): errs.append("Invalid role or status.")
    if not errs:
        if u.user_id == g.user.user_id and (role != u.role or status != "Active"):
            errs.append("You cannot demote or deactivate your own account.")
        if u.role == "Administrator" and u.status == "Active" and (role != "Administrator" or status != "Active") and active_admins() <= 1:
            errs.append("You cannot demote or deactivate the last active Administrator.")
    if errs:
        for e in errs: flash(e)
    else:
        u.full_name, u.email, u.role, u.status = name, email, role, status
        audit.record("USER_UPDATED", g.user.user_id, "user", uid, f"old: {old} | new: {snapshot(u)}"); db.session.commit()
    return redirect(url_for("admin.users"))

@bp.post("/users/<int:uid>/reset")  # temporary password, must be changed at next login
@role_required("Administrator")
def reset_password(uid):
    u, temp = db.get_or_404(User, uid), temp_password()
    u.password_hash, u.must_change_password, u.failed_logins, u.locked_until = generate_password_hash(temp), True, 0, None
    audit.record("PASSWORD_RESET", g.user.user_id, "user", uid); db.session.commit()
    flash(f"Temporary password for {u.email}: {temp} (shown once).")
    return redirect(url_for("admin.users"))

def parse_day(s):
    try: return datetime.strptime(s, "%Y-%m-%d")
    except ValueError: return None

@bp.route("/audit")  # FR-22: append-only log, filter and report (no edit or delete routes exist)
@role_required("Administrator")
def audit_log():
    f = request.args
    df, dt = parse_day(f.get("date_from", "")), parse_day(f.get("date_to", ""))
    q = db.session.query(AuditLog, User).outerjoin(User, AuditLog.user_id == User.user_id)
    if df: q = q.filter(AuditLog.timestamp >= df)
    if dt: q = q.filter(AuditLog.timestamp < dt + timedelta(days=1))
    if f.get("user"): q = q.filter(User.email.ilike("%" + f["user"] + "%"))
    if f.get("action"): q = q.filter(AuditLog.action == f["action"])
    entries = q.order_by(AuditLog.timestamp.desc(), AuditLog.entry_id.desc()).limit(300).all()
    report = None
    if f.get("report"):
        base = db.session.query(AuditLog)
        if df: base = base.filter(AuditLog.timestamp >= df)
        if dt: base = base.filter(AuditLog.timestamp < dt + timedelta(days=1))
        logins = base.filter(AuditLog.action == "LOGIN")
        att = db.session.query(Attempt)
        if df: att = att.filter(Attempt.started_at >= df)
        if dt: att = att.filter(Attempt.started_at < dt + timedelta(days=1))
        per_day = {}
        for a in att.all(): per_day[a.started_at.date().isoformat()] = per_day.get(a.started_at.date().isoformat(), 0) + 1
        report = dict(logins=logins.count(), active=logins.with_entities(AuditLog.user_id).distinct().count(),
                      published=base.filter(AuditLog.action == "QUIZ_PUBLISHED").count(), per_day=sorted(per_day.items()))
    actions = [r[0] for r in db.session.query(AuditLog.action).distinct().order_by(AuditLog.action)]
    return render_template("admin_audit.html", entries=entries, actions=actions, args=f, report=report)
