import logging
import os
import secrets
from datetime import timedelta

from flask import Flask, request, jsonify
from werkzeug.exceptions import HTTPException
from flask_cors import CORS
from flask_jwt_extended import JWTManager, create_access_token
from flask_sqlalchemy import SQLAlchemy
from passlib.hash import bcrypt
from dotenv import load_dotenv

from db_config import database_url  # also loads .env

app = Flask(__name__)
logger = logging.getLogger(__name__)


def secret_from_env(name: str) -> str:
    """Return the secret from the environment, or a random one for this process.

    A fixed fallback such as "dev-jwt-secret" is public in this repo, so anyone
    could sign valid JWTs for a deployment that forgot to set the variable.
    A random per-process key keeps local development working; tokens simply
    stop being valid after a restart.
    """
    value = os.getenv(name)
    if value:
        return value
    logger.warning("%s is not set; using a random key for this process "
                   "(tokens and sessions reset on restart).", name)
    return secrets.token_hex(32)


# Basic config
app.config["SECRET_KEY"] = secret_from_env("SECRET_KEY")
# PostgreSQL database configuration
app.config["SQLALCHEMY_DATABASE_URI"] = database_url()
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# JWT
app.config["JWT_SECRET_KEY"] = secret_from_env("JWT_SECRET_KEY")
app.config["JWT_ACCESS_TOKEN_EXPIRES"] = timedelta(seconds=3600)

# Import models first
from models import db, User

# Initialize extensions
db.init_app(app)
jwt = JWTManager(app)

# CORS
# Comma-separated list of allowed origins; defaults to the local React dev server.
CORS_ORIGINS = [
    o.strip()
    for o in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
    if o.strip()
]
CORS(app, resources={r"/*": {"origins": CORS_ORIGINS}}, supports_credentials=True)

# Initialize database
with app.app_context():
    db.create_all()

# Register blueprints
from routes.auth import auth_bp
from routes.movies import movies_bp
from routes.watchlist import watchlist_bp

app.register_blueprint(auth_bp, url_prefix='/auth')
app.register_blueprint(movies_bp, url_prefix='/movies')
app.register_blueprint(watchlist_bp, url_prefix='/watchlist')


@app.errorhandler(HTTPException)
def json_http_error(err: HTTPException):
    """Return API errors (404, 405, ...) as JSON like every other endpoint, not Flask's HTML page."""
    return jsonify({"message": err.description or err.name}), err.code


if __name__ == "__main__":
    app.run(debug=True)


