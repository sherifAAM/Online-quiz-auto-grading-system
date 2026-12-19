import re
from datetime import timedelta
from flask import Blueprint, render_template, request, redirect, url_for, session, flash, g, current_app
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, User, now
from services import audit

bp = Blueprint("auth", __name__)
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

@bp.route("/")
def home():
    if not g.user: return redirect(url_for("auth.login"))
    dest = {"Student": "student.dashboard", "Instructor": "instr.dashboard", "Administrator": "admin.users"}.get(g.user.role)
    return redirect(url_for(dest)) if dest else render_template("message.html", msg="Administrator pages arrive in the final phase (FR-04, FR-22).")

@bp.route("/register", methods=["GET", "POST"])  # FR-01
def register():
    f, errors = request.form, {}
    if request.method == "POST":
        name, email = f.get("full_name", "").strip(), f.get("email", "").strip().lower()
        num, pw = f.get("student_number", "").strip(), f.get("password", "")
        if not name: errors["full_name"] = "Full name is required."
        if not EMAIL.match(email): errors["email"] = "Enter a valid email address."
        elif User.query.filter_by(email=email).first(): errors["email"] = "This email is already registered."
        if not num: errors["student_number"] = "Student number is required."
        if len(pw) < 8 or not re.search(r"[A-Za-z]", pw) or not re.search(r"\d", pw):
            errors["password"] = "Password needs 8+ characters with at least one letter and one digit."
        elif pw != f.get("confirm", ""): errors["confirm"] = "Passwords do not match."
        if not errors:
            db.session.add(User(full_name=name, email=email, student_number=num, role="Student", status="Active",
                                password_hash=generate_password_hash(pw)))
            db.session.commit()
            flash("Account created. Please log in.")
            return redirect(url_for("auth.login"))
    return render_template("register.html", f=f, errors=errors)

@bp.route("/login", methods=["GET", "POST"])  # FR-02
def login():
    nxt = request.args.get("next", "")
    if request.method == "POST":
        cfg = current_app.config
        email = request.form.get("email", "").strip().lower()
        u = User.query.filter_by(email=email).first()
        if u and u.status != "Active":
            flash("This account is deactivated. Contact an Administrator.")
        elif u and u.is_locked():
            flash("Invalid email or password.")
        elif u and check_password_hash(u.password_hash, request.form.get("password", "")):
            u.failed_logins, u.locked_until, u.last_login_at = 0, None, now()
            session.clear(); session.permanent = True; session["uid"] = u.user_id
            audit.record("LOGIN", u.user_id, "session"); db.session.commit()
            if u.must_change_password: return redirect(url_for("auth.change_password"))
            return redirect(nxt if nxt.startswith("/") and not nxt.startswith("//") else url_for("auth.home"))
        else:
            if u:
                u.failed_logins += 1
                if u.failed_logins >= cfg["MAX_FAILED"]:
                    u.locked_until, u.failed_logins = now() + timedelta(minutes=cfg["LOCK_MINUTES"]), 0
            audit.record("LOGIN_FAILED", u.user_id if u else None, "session", None, email)
            db.session.commit()
            flash("Invalid email or password.")  # one generic message (FR-02)
    return render_template("login.html")

@bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("auth.login"))

@bp.route("/change-password", methods=["GET", "POST"])  # forced after an admin password reset (FR-04)
def change_password():
    if not g.user: return redirect(url_for("auth.login"))
    error = None
    if request.method == "POST":
        pw = request.form.get("password", "")
        if len(pw) < 8 or not re.search(r"[A-Za-z]", pw) or not re.search(r"\d", pw):
            error = "Password needs 8+ characters with at least one letter and one digit."
        elif pw != request.form.get("confirm", ""): error = "Passwords do not match."
        else:
            g.user.password_hash, g.user.must_change_password = generate_password_hash(pw), False
            audit.record("PASSWORD_CHANGED", g.user.user_id, "user", g.user.user_id); db.session.commit()
            return redirect(url_for("auth.home"))
    return render_template("change_password.html", error=error)
