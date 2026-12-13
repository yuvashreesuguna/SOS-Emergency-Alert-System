import os

import click
from flask import Flask, jsonify, render_template
from flask_login import current_user

from config import Config
from extensions import bcrypt, csrf, db, login_manager
from routes import register_blueprints


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    if not app.config["SECRET_KEY"] or app.config["SECRET_KEY"] == "replace-with-a-long-random-secret":
        raise RuntimeError("Set a unique SECRET_KEY in .env before starting the application.")

    db.init_app(app)
    bcrypt.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    register_blueprints(app)

    @app.cli.command("init-db")
    def init_db():
        """Create database tables and promote ADMIN_EMAIL to administrator."""
        from models import User

        db.create_all()
        admin_email = app.config.get("ADMIN_EMAIL", "").strip().lower()
        if admin_email:
            admin = db.session.scalar(db.select(User).where(User.email == admin_email))
            if admin:
                admin.role = "admin"
                db.session.commit()
                click.echo("Configured account promoted to administrator.")
            else:
                click.echo("ADMIN_EMAIL does not match a registered account; no role changed.")
        click.echo("Database tables are ready.")

    @app.cli.command("create-admin")
    @click.argument("email")
    def create_admin(email):
        """Promote an existing account to administrator by email."""
        from models import User

        user = db.session.scalar(db.select(User).where(User.email == email.strip().lower()))
        if not user:
            raise click.ClickException("No account exists for that email.")
        user.role = "admin"
        db.session.commit()
        click.echo("Administrator role granted.")

    @app.errorhandler(404)
    def not_found(_error):
        if app.testing:
            return jsonify(error="Not found"), 404
        return render_template("error.html", code=404, message="That page could not be found."), 404

    @app.errorhandler(403)
    def forbidden(_error):
        return render_template(
            "error.html", code=403, message="You do not have permission to view this page."
        ), 403

    @app.errorhandler(500)
    def internal_error(_error):
        db.session.rollback()
        app.logger.exception("Unhandled application error")
        return render_template(
            "error.html", code=500, message="Something went wrong. Please try again."
        ), 500

    @app.context_processor
    def inject_contact_count():
        if current_user.is_authenticated:
            return {"nav_contact_count": len(current_user.contacts)}
        return {"nav_contact_count": 0}

    return app


if __name__ == "__main__":
    app = create_app()
    debug = os.getenv("FLASK_DEBUG", "false").lower() == "true"
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "5000")), debug=debug)
