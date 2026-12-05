from flask_socketio import SocketIO
from pymongo import MongoClient

socketio = SocketIO(cors_allowed_origins=[] , async_mode="threading")
mongo_client = None
db = None

def init_extensions(app):
    global mongo_client, db
    mongo_client = MongoClient(app.config["MONGO_URI"], serverSelectionTimeoutMS=5000)
    db = mongo_client[app.config["MONGO_DB_NAME"]]
    # Fail early with a clear connection error if MongoDB is unavailable.
    mongo_client.admin.command("ping")
    db.users.create_index("email", unique=True)
    db.messages.create_index([("conversationId", 1), ("createdAt", 1)])
    db.conversations.create_index([("userId", 1), ("updatedAt", -1)])
    socketio.init_app(app, cors_allowed_origins=[app.config["FRONTEND_ORIGIN"]], async_mode="threading")
