"""Flask web API and chat-session management for WorkRights Guide."""

from __future__ import annotations

import logging
import os
import threading
import time
import uuid
from collections import OrderedDict, deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Deque

from flask import Flask, jsonify, request, send_from_directory

from chatbot import BASE_DIR, get_mode, get_model_name, reply


MAX_MESSAGE_LENGTH = 1000
MAX_SESSIONS = 500
RATE_LIMIT = 20
RATE_WINDOW_SECONDS = 60


@dataclass
class ChatSession:
    history: list[tuple[str, str]] = field(default_factory=list)
    lock: threading.Lock = field(default_factory=threading.Lock, repr=False)


app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
sessions: OrderedDict[str, ChatSession] = OrderedDict()
rate_windows: dict[str, Deque[float]] = {}
_state_lock = threading.RLock()
_rate_lock = threading.Lock()


def _client_ip() -> str:
    forwarded_for = request.headers.get("X-Forwarded-For", "")
    if forwarded_for:
        return forwarded_for.split(",", 1)[0].strip()
    return request.remote_addr or "unknown"


def _is_rate_limited(client_ip: str) -> bool:
    now = time.monotonic()
    cutoff = now - RATE_WINDOW_SECONDS
    with _rate_lock:
        window = rate_windows.setdefault(client_ip, deque())
        while window and window[0] <= cutoff:
            window.popleft()
        if len(window) >= RATE_LIMIT:
            return True
        window.append(now)
        return False


def _new_session(session_id: str | None = None) -> tuple[str, ChatSession]:
    with _state_lock:
        if session_id and session_id in sessions:
            sessions.move_to_end(session_id)
            return session_id, sessions[session_id]

        new_id = uuid.uuid4().hex
        state = ChatSession()
        sessions[new_id] = state
        sessions.move_to_end(new_id)
        while len(sessions) > MAX_SESSIONS:
            sessions.popitem(last=False)
        return new_id, state


@app.get("/")
def index():
    return send_from_directory(str(BASE_DIR / "static"), "index.html")


@app.get("/api/health")
def health():
    return jsonify(
        status="ok",
        mode=get_mode(),
        model=get_model_name(),
    )


@app.post("/api/chat")
def chat():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="Send a JSON object with a message."), 400

    message = payload.get("message")
    if not isinstance(message, str) or not message.strip():
        return jsonify(error="Please enter a message."), 400
    if len(message) > MAX_MESSAGE_LENGTH:
        return jsonify(
            error=f"Messages must be {MAX_MESSAGE_LENGTH} characters or fewer."
        ), 400

    requested_session_id = payload.get("session_id")
    if requested_session_id is not None and (
        not isinstance(requested_session_id, str)
        or len(requested_session_id) > 128
    ):
        return jsonify(error="Invalid session_id."), 400

    client_ip = _client_ip()
    if _is_rate_limited(client_ip):
        return jsonify(
            error="You're sending messages too quickly. Please wait a minute."
        ), 429

    session_id, session = _new_session(requested_session_id)
    try:
        with session.lock:
            result = reply(message.strip(), session.history)
            session.history.append((message.strip(), str(result["answer"])))
            del session.history[:-8]
    except Exception as error:
        app.logger.error("Chat request failed (%s).", type(error).__name__)
        return jsonify(
            error=(
                f"Chat request failed ({type(error).__name__}). "
                "Please try again."
            )
        ), 500

    return jsonify(
        answer=result["answer"],
        route=result["route"],
        sources=result["sources"],
        session_id=session_id,
        mode=result["mode"],
    )


@app.post("/api/reset")
def reset():
    payload = request.get_json(silent=True)
    if payload is not None and not isinstance(payload, dict):
        return jsonify(error="Send a JSON object."), 400
    payload = payload or {}
    session_id = payload.get("session_id")
    if session_id is not None and (
        not isinstance(session_id, str) or len(session_id) > 128
    ):
        return jsonify(error="Invalid session_id."), 400
    if session_id:
        with _state_lock:
            sessions.pop(session_id, None)
    new_session_id, _session = _new_session()
    return jsonify(session_id=new_session_id, mode=get_mode())


@app.errorhandler(413)
def request_too_large(_error):
    return jsonify(error="Request is too large."), 413


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8000")),
        debug=False,
    )
