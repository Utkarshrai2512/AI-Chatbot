from flask import request
from flask_socketio import join_room, disconnect
from .auth import socket_user_from_token

def register_socket_handlers(socketio):
    @socketio.on("connect")
    def on_connect(auth=None):
        token = (auth or {}).get("token", "")
        user = socket_user_from_token(token)
        if not user:
            return False
        join_room(f"user:{user['_id']}")
        return True

    @socketio.on("disconnect")
    def on_disconnect():
        pass

from .extensions import socketio
register_socket_handlers(socketio)
