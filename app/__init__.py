from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
import os

# Initialize extensions
db = SQLAlchemy()
migrate = Migrate()


def create_app(config_object: str = None) -> Flask:
    app = Flask(__name__, static_folder='static', template_folder='templates')

    # Default config
    from .config import Config
    app.config.from_object(Config)

    if config_object:
        app.config.from_object(config_object)

    # Init extensions
    db.init_app(app)
    migrate.init_app(app, db)

    # Register blueprints (revert to routes for stability)
    # Import here to avoid circular import during module initialization
    from .routes import bp as routes_bp
    app.register_blueprint(routes_bp)

    # No-cache headers similar to original
    @app.after_request
    def add_no_cache_headers(response):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        return response

    # Ensure DB exists and seed demo data
    from .models import seed_demo_data
    with app.app_context():
        from . import db as _db
        _db.create_all()
        seed_demo_data()

    return app
