from flask import Blueprint, request, jsonify, g, current_app
from werkzeug.security import generate_password_hash, check_password_hash
from bson import ObjectId
from datetime import datetime, timezone
from functools import wraps
from openai import OpenAI
from .extensions import db, socketio
from .auth import token_required, create_token

api = Blueprint("api", __name__)

def now():
    return datetime.now(timezone.utc)

def serialize(doc):
    if not doc:
        return None
    out = dict(doc)
    out["_id"] = str(out["_id"])
    for key in ("userId", "conversationId"):
        if key in out and isinstance(out[key], ObjectId):
            out[key] = str(out[key])
    for key in ("createdAt", "updatedAt"):
        if isinstance(out.get(key), datetime):
            out[key] = out[key].isoformat()
    return out

def owned_conversation(conversation_id, user_id):
    try:
        return db.conversations.find_one({"_id": ObjectId(conversation_id), "userId": ObjectId(user_id)})
    except Exception:
        return None

@api.post("/auth/register")
def register():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).lower().strip()
    password = str(data.get("password", ""))
    if not name or not email or len(password) < 8:
        return jsonify(message="Name, valid email and password (at least 8 characters) are required"), 400
    if db.users.find_one({"email": email}):
        return jsonify(message="An account with this email already exists"), 409
    role = "admin" if email == current_app.config["ADMIN_EMAIL"] and current_app.config["ADMIN_EMAIL"] else "user"
    user = {
        "name": name, "email": email, "password": generate_password_hash(password),
        "role": role, "preferences": {"botName": "Nova AI", "theme": "dark"},
        "createdAt": now()
    }
    result = db.users.insert_one(user)
    return jsonify(token=create_token(result.inserted_id), user={
        "_id": str(result.inserted_id), "name": name, "email": email,
        "role": role, "preferences": user["preferences"]
    }), 201

@api.post("/auth/login")
def login():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).lower().strip()
    user = db.users.find_one({"email": email})
    if not user or not check_password_hash(user["password"], str(data.get("password", ""))):
        return jsonify(message="Email or password is incorrect"), 401
    return jsonify(token=create_token(user["_id"]), user={
        "_id": str(user["_id"]), "name": user["name"], "email": user["email"],
        "role": user.get("role", "user"), "preferences": user.get("preferences", {})
    })

@api.get("/auth/me")
@token_required
def me():
    u = g.current_user
    return jsonify(user={"_id": str(u["_id"]), "name": u["name"], "email": u["email"],
                         "role": u.get("role", "user"), "preferences": u.get("preferences", {})})

@api.route("/conversations", methods=["GET", "POST"])
@token_required
def conversations():
    uid = g.current_user["_id"]
    if request.method == "POST":
        title = str((request.get_json(silent=True) or {}).get("title", "New chat"))[:100]
        doc = {"userId": uid, "title": title or "New chat", "createdAt": now(), "updatedAt": now()}
        result = db.conversations.insert_one(doc)
        doc["_id"] = result.inserted_id
        return jsonify(conversation=serialize(doc)), 201
    items = db.conversations.find({"userId": uid}).sort("updatedAt", -1).limit(100)
    return jsonify(conversations=[serialize(x) for x in items])

@api.get("/conversations/<conversation_id>")
@token_required
def get_conversation(conversation_id):
    conv = owned_conversation(conversation_id, g.current_user["_id"])
    if not conv:
        return jsonify(message="Conversation not found"), 404
    messages = db.messages.find({"conversationId": conv["_id"]}).sort("createdAt", 1)
    return jsonify(conversation=serialize(conv), messages=[serialize(x) for x in messages])

@api.delete("/conversations/<conversation_id>")
@token_required
def delete_conversation(conversation_id):
    conv = owned_conversation(conversation_id, g.current_user["_id"])
    if not conv:
        return jsonify(message="Conversation not found"), 404
    db.messages.delete_many({"conversationId": conv["_id"]})
    db.conversations.delete_one({"_id": conv["_id"]})
    return jsonify(message="Conversation deleted")

@api.post("/chat")
@token_required
def chat():
    data = request.get_json(silent=True) or {}
    content = str(data.get("content", "")).strip()
    conv_id = data.get("conversationId")
    if not content or len(content) > 12000:
        return jsonify(message="Message must contain 1 to 12000 characters"), 400
    conv = owned_conversation(conv_id, g.current_user["_id"]) if conv_id else None
    if not conv:
        return jsonify(message="Conversation not found. Create a new chat first."), 404

    created = now()
    user_doc = {"conversationId": conv["_id"], "userId": g.current_user["_id"],
                "role": "user", "content": content, "createdAt": created}
    user_result = db.messages.insert_one(user_doc)
    user_doc["_id"] = user_result.inserted_id

    # Use recent conversation context, keeping the prompt bounded.
    history = list(db.messages.find({"conversationId": conv["_id"]}).sort("createdAt", -1).limit(16))
    history.reverse()
    prompt_messages = [{"role": m["role"], "content": m["content"]} for m in history]
    api_key = current_app.config["OPENAI_API_KEY"]
    if not api_key:
        answer = "The backend is connected, but OPENAI_API_KEY is missing. Add your key to backend/.env and restart the server."
    else:
        try:
            client = OpenAI(api_key=api_key)
            response = client.chat.completions.create(
                model=current_app.config["OPENAI_MODEL"],
                messages=[{"role": "system", "content": "You are Nova AI, a clear, friendly and helpful assistant."}] + prompt_messages,
                temperature=0.7,
            )
            answer = response.choices[0].message.content or "I couldn't generate a response."
        except Exception as exc:
            current_app.logger.exception("OpenAI request failed")
            answer = "Sorry, the AI service could not complete that request. Check the backend API key, model access and server logs."
    assistant_doc = {"conversationId": conv["_id"], "userId": g.current_user["_id"],
                     "role": "assistant", "content": answer, "feedback": None, "createdAt": now()}
    assistant_result = db.messages.insert_one(assistant_doc)
    assistant_doc["_id"] = assistant_result.inserted_id

    title = conv.get("title", "New chat")
    if title == "New chat":
        title = content[:48] + ("…" if len(content) > 48 else "")
    db.conversations.update_one({"_id": conv["_id"]}, {"$set": {"title": title, "updatedAt": now()}})
    payload = {"conversationId": str(conv["_id"]), "message": serialize(assistant_doc)}
    socketio.emit("chat:message", payload, room=f"user:{g.current_user['_id']}")
    return jsonify(userMessage=serialize(user_doc), assistantMessage=serialize(assistant_doc))

@api.post("/chat/messages/<message_id>/feedback")
@token_required
def feedback(message_id):
    data = request.get_json(silent=True) or {}
    rating = data.get("rating")
    if rating not in ("up", "down"):
        return jsonify(message="Rating must be 'up' or 'down'"), 400
    try:
        oid = ObjectId(message_id)
    except Exception:
        return jsonify(message="Message not found"), 404
    msg = db.messages.find_one({"_id": oid, "userId": g.current_user["_id"], "role": "assistant"})
    if not msg:
        return jsonify(message="Message not found"), 404
    db.messages.update_one({"_id": oid}, {"$set": {"feedback": rating}})
    msg["feedback"] = rating
    return jsonify(message=serialize(msg))

@api.patch("/users/preferences")
@token_required
def preferences():
    data = request.get_json(silent=True) or {}
    current = g.current_user.get("preferences", {})
    bot_name = str(data.get("botName", current.get("botName", "Nova AI"))).strip()[:30] or "Nova AI"
    theme = data.get("theme", current.get("theme", "dark"))
    if theme not in ("light", "dark"):
        return jsonify(message="Theme must be light or dark"), 400
    prefs = {"botName": bot_name, "theme": theme}
    db.users.update_one({"_id": g.current_user["_id"]}, {"$set": {"preferences": prefs}})
    return jsonify(preferences=prefs)

@api.get("/admin/analytics")
@token_required
def analytics():
    if g.current_user.get("role") != "admin":
        return jsonify(message="Admin access required"), 403
    return jsonify(
        users=db.users.count_documents({}),
        conversations=db.conversations.count_documents({}),
        messages=db.messages.count_documents({}),
        feedback={"up": db.messages.count_documents({"feedback": "up"}),
                  "down": db.messages.count_documents({"feedback": "down"})}
    )
