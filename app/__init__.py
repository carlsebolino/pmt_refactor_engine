from flask import Flask

from app.plugins import init_optional_plugins
from app.vite import init_vite
from config import Config


def create_app(config_class: type[Config] = Config) -> Flask:
    """Create and configure an application instance."""
    app = Flask(__name__)
    app.config.from_object(config_class)

    if (
        app.config["APP_ENV"] == "production"
        and app.config["SECRET_KEY"] == "change-me-before-production"
    ):
        raise RuntimeError("Set SECRET_KEY to a strong random value in production.")

    from app.errors import bp as errors_bp
    from app.main import bp as main_bp
    from app.pmt import bp as pmt_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(pmt_bp)
    app.register_blueprint(errors_bp)

    from app.pmt.fixtures import seed_activities
    from app.pmt.in_memory_repository import InMemoryMaintenanceActivityRepository
    from app.pmt.services import PMTService

    app.extensions["pmt_repository"] = InMemoryMaintenanceActivityRepository(seed_activities())
    app.extensions["pmt_service"] = PMTService(app.extensions["pmt_repository"])

    init_vite(app)
    init_optional_plugins(app)

    @app.context_processor
    def pmt_navigation_context():
        from flask import session

        from app.pmt.permissions import ROLES

        role = session.get("pmt_role", "User")
        if app.config.get("APP_ENV") != "development":
            role = "User"
        if role not in ROLES:
            role = "User"
        return {"pmt_role": role, "pmt_roles": ROLES}

    return app
