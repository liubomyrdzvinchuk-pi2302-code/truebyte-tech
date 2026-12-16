"""Захист: пароль на адмінку та обмеження кількості запитів."""
import base64
import hashlib
import hmac
import json
import os
import secrets
import threading
import time

import database

SETTINGS_FILE = database.FOLDER / "settings.json"


def load_settings():
    if SETTINGS_FILE.exists():
        return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    return {}


def hash_password(password, salt):
    # пароль не зберігаємо, тільки його хеш
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 300_000).hex()


def save_settings(domain, password):
    salt = secrets.token_hex(16)
    data = {"domain": domain, "salt": salt, "password": hash_password(password, salt)}
    database.FOLDER.mkdir(exist_ok=True)
    SETTINGS_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.chmod(SETTINGS_FILE, 0o600)


def check_password(header, settings):
    """Перевіряє заголовок Authorization, який браузер шле після вікна з паролем."""
    try:
        kind, value = header.split(" ", 1)
        user, password = base64.b64decode(value).decode().split(":", 1)
    except (ValueError, AttributeError):
        return False
    if kind.lower() != "basic" or user != "admin":
        return False
    return hmac.compare_digest(hash_password(password, settings["salt"]), settings["password"])


class Limiter:
    """Дозволяє не більше `limit` дій за `seconds` секунд з однієї адреси."""

    def __init__(self, limit, seconds):
        self.limit = limit
        self.seconds = seconds
        self.hits = {}
        self.lock = threading.Lock()

    def _recent(self, key):
        now = time.time()
        recent = [t for t in self.hits.get(key, []) if now - t < self.seconds]
        if recent:
            self.hits[key] = recent
        else:
            self.hits.pop(key, None)
        return recent

    def blocked(self, key):
        with self.lock:
            return len(self._recent(key)) >= self.limit

    def add(self, key):
        with self.lock:
            self.hits[key] = self._recent(key) + [time.time()]
