from functools import wraps
from flask import request, jsonify, current_app, g
import jwt
from bson import ObjectId
from datetime import datetime, timedelta, timezone
from .extensions import db

def create_token(user_id):
    expires = datetime.now(timezone.utc) + timedelta(hours=current_app.config["JWT_EXPIRES_HOURS"])
    return jwt.encode({"sub": str(user_id), "exp": expires}, current_app.config["JWT_SECRET"], algorithm="HS256")

def decode_token(token):
    payload = jwt.decode(token, current_app.config["JWT_SECRET"], algorithms=["HS256"])
    return payload["sub"]

def token_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        token = header.replace("Bearer ", "", 1) if header.startswith("Bearer ") else ""
        if not token:
            return jsonify(message="Authentication required"), 401
        try:
            user_id = decode_token(token)
            user = db.users.find_one({"_id": ObjectId(user_id)})
            if not user:
                raise ValueError("User not found")
            g.current_user = user
        except Exception:
            return jsonify(message="Invalid or expired token"), 401
        return fn(*args, **kwargs)
    return wrapper

def socket_user_from_token(token):
    try:
        user_id = decode_token(token)
        return db.users.find_one({"_id": ObjectId(user_id)})
    except Exception:
        return None
