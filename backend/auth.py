import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt
from flask import abort, current_app, g, request

from models import Device, User, db

TOKEN_HOURS = 12


def make_token(user):
    expires = datetime.now(timezone.utc) + timedelta(hours=TOKEN_HOURS)
    return jwt.encode(
        {"sub": str(user.id), "exp": expires}, current_app.config["SECRET_KEY"], algorithm="HS256"
    )


def login_required(view=None, *, admin=False):
    """Protects a dashboard route. Use @login_required(admin=True) for admin-only."""

    def decorate(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            token = request.headers.get("Authorization", "").removeprefix("Bearer ")
            try:
                claims = jwt.decode(token, current_app.config["SECRET_KEY"], algorithms=["HS256"])
            except jwt.InvalidTokenError:
                abort(401, "Sign in to continue.")
            g.user = db.session.get(User, int(claims["sub"]))
            if g.user is None:
                abort(401, "Sign in to continue.")
            if admin and g.user.role != "admin":
                abort(403, "Only an admin can do this.")
            return fn(*args, **kwargs)

        return wrapper

    return decorate(view) if view else decorate


def hash_key(key):
    return hashlib.sha256(key.encode()).hexdigest()


def new_device_key():
    """Returns (key, hash). Only the hash is stored, so the key is shown once."""
    key = "rdr_" + secrets.token_urlsafe(24)
    return key, hash_key(key)


def device_required(fn):
    """Protects a reader route. The reader sends its key in the X-Device-Key header."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        key = request.headers.get("X-Device-Key", "")
        g.device = Device.query.filter_by(key_hash=hash_key(key), active=True).first()
        if g.device is None:
            abort(401, "Unknown or disabled reader.")
        return fn(*args, **kwargs)

    return wrapper
