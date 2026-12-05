from flask import Flask
from flask_cors import CORS
from .config import Config
from .extensions import init_extensions, socketio
from .routes import api
from . import socket_events  # noqa: F401 - registers Socket.IO handlers

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    CORS(app, resources={r"/api/*": {"origins": app.config["FRONTEND_ORIGIN"]}}, supports_credentials=True)
    init_extensions(app)
    app.register_blueprint(api, url_prefix="/api")

    @app.get("/health")
    def health():
        return {"status": "ok", "service": "Nova AI Python API"}

    return app
