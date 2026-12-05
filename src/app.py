from flask import Flask, g, render_template
from config import Config
from models import db
from services.access import current_user

def create_app(cfg=None):
    app = Flask(__name__, template_folder="views/templates", static_folder="static")
    app.config.from_object(Config)
    app.config.update(cfg or {})
    db.init_app(app)
    from controllers import auth, instructor, student
    for m in (auth, instructor, student):
        app.register_blueprint(m.bp)

    @app.before_request
    def load_user():
        g.user = current_user()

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
        db.create_all(); seed()
    return app

app = create_app()
