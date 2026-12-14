from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token, get_jwt_identity, jwt_required

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from extensions import db
from models import User


auth_bp = Blueprint("auth", __name__)

# Limits mirror the users table columns (username 80, email 120) and bcrypt's 72-byte input limit.
MAX_USERNAME_LEN = 80
MAX_EMAIL_LEN = 120
MIN_PASSWORD_LEN = 6
MAX_PASSWORD_BYTES = 72


def _validate_registration(username: str, email: str, password: str):
    """Return an error message for invalid registration input, or None if it is acceptable."""
    if not username.strip() or len(username) > MAX_USERNAME_LEN:
        return f"username must be 1-{MAX_USERNAME_LEN} characters"
    if len(email) > MAX_EMAIL_LEN or "@" not in email.strip("@") or any(c.isspace() for c in email):
        return "email must be a valid address of at most %d characters" % MAX_EMAIL_LEN
    if len(password) < MIN_PASSWORD_LEN:
        return f"password must be at least {MIN_PASSWORD_LEN} characters"
    if len(password.encode("utf-8")) > MAX_PASSWORD_BYTES:
        return f"password must be at most {MAX_PASSWORD_BYTES} bytes"
    return None


@auth_bp.post("/register")
def register():
    data = request.get_json(force=True, silent=True)
    if not isinstance(data, dict):
        return jsonify({"message": "Invalid JSON body"}), 400
    username = data.get("username")
    email = data.get("email")
    password = data.get("password")

    if not username or not email or not password:
        return jsonify({"message": "Missing fields"}), 400

    if not all(isinstance(v, str) for v in (username, email, password)):
        return jsonify({"message": "username, email and password must be strings"}), 400

    error = _validate_registration(username, email, password)
    if error:
        return jsonify({"message": error}), 400

    if User.query.filter((User.username == username) | (User.email == email)).first():
        return jsonify({"message": "User already exists"}), 409

    user = User(username=username, email=email)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()

    token = create_access_token(identity=str(user.id))
    return jsonify({
        "token": token,
        "user": {"id": user.id, "username": user.username, "email": user.email},
    }), 201


@auth_bp.post("/login")
def login():
    data = request.get_json(force=True, silent=True)
    if not isinstance(data, dict):
        return jsonify({"message": "Invalid JSON body"}), 400
    email = data.get("email")
    password = data.get("password")

    if not email or not password:
        return jsonify({"message": "Missing credentials"}), 400

    if not isinstance(email, str) or not isinstance(password, str):
        return jsonify({"message": "email and password must be strings"}), 400

    user = User.query.filter_by(email=email).first()
    if not user or len(password.encode("utf-8")) > MAX_PASSWORD_BYTES or not user.check_password(password):
        return jsonify({"message": "Invalid email or password"}), 401

    user.update_last_login()

    token = create_access_token(identity=str(user.id))
    return jsonify({
        "token": token,
        "user": {"id": user.id, "username": user.username, "email": user.email},
    })


@auth_bp.get("/me")
@jwt_required()
def me():
    user_id = get_jwt_identity()
    user = db.get_or_404(User, int(user_id))
    return jsonify({"id": user.id, "username": user.username, "email": user.email})


