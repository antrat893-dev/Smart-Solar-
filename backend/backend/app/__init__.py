from flask import Flask, jsonify
from flask_cors import CORS
from config import Config
from app.extensions import db, jwt


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    # The frontend runs on a different origin/port (e.g. a local static server
    # or opened directly as a file), so the browser blocks fetch() calls to
    # this API without explicit CORS headers. Allow all origins for local
    # development; restrict this to your real frontend's domain in production.
    CORS(app, resources={r"/api/*": {"origins": "*"}})

    db.init_app(app)
    jwt.init_app(app)

    # Import models so SQLAlchemy knows about them before create_all()
    from app.models import models  # noqa: F401

    with app.app_context():
        db.create_all()

        from app.ml.model_loader import ml_models
        ml_models.load(app)  # load sklearn models at startup; TF model loads lazily

    from app.routes.auth_routes import auth_bp
    from app.routes.recommend_routes import recommend_bp
    from app.routes.booking_routes import booking_bp
    from app.routes.report_routes import report_bp
    app.register_blueprint(auth_bp)
    app.register_blueprint(recommend_bp)
    app.register_blueprint(booking_bp)
    app.register_blueprint(report_bp)

    @app.route("/api/health", methods=["GET"])
    def health():
        return jsonify({"status": "ok"}), 200

    return app
