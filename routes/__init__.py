from routes.admin import admin_bp
from routes.alerts import alerts_bp
from routes.auth import auth_bp
from routes.contacts import contacts_bp
from routes.main import main_bp


def register_blueprints(app):
    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(contacts_bp)
    app.register_blueprint(alerts_bp)
    app.register_blueprint(admin_bp)
