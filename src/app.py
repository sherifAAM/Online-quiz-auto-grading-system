from flask import Flask, g, render_template, redirect, request, url_for
from config import Config
from models import db
from services.access import current_user

def start_scheduler(app):  # FR-14: auto-submit expired attempts even if nobody is browsing
    from apscheduler.schedulers.background import BackgroundScheduler
    from services.attempts import sweep_expired
    def job():
        with app.app_context():
            try: sweep_expired()
            except Exception: db.session.rollback()
    s = BackgroundScheduler(daemon=True); s.add_job(job, "interval", seconds=30); s.start()

def create_app(cfg=None):
    app = Flask(__name__, template_folder="views/templates", static_folder="static")
    app.config.from_object(Config)
    app.config.update(cfg or {})
    db.init_app(app)
    from controllers import auth, instructor, student, admin, report, regrade, course, bank, quiz  # noqa: course, bank, quiz add routes to instructor.bp
    for m in (auth, instructor, student, admin, report, regrade):
        app.register_blueprint(m.bp)

    @app.before_request
    def load_user():
        g.user = current_user()
        if g.user and g.user.must_change_password and request.endpoint not in ("auth.change_password", "auth.logout", "static"):
            return redirect(url_for("auth.change_password"))

    @app.after_request
    def no_cache(r):  # Back button must not show protected pages after logout (FR-02)
        r.headers["Cache-Control"] = "no-store"
        return r

    @app.errorhandler(403)
    def forbidden(e):
        return render_template("message.html", msg="Access denied."), 403

    @app.cli.command("init-db")
    def init_db():
        db.create_all()

    @app.cli.command("seed")
    def seed_cmd():
        from database.seed import seed
        from models import User
        db.create_all()
        if not User.query.first(): seed()  # idempotent: safe to run on every container start

    if app.config["SCHEDULER_ENABLED"] and not app.testing:
        start_scheduler(app)
    return app

app = create_app()
