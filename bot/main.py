"""Запускає сайт, базу даних і Telegram бота.

    python bot/main.py       -> сайт: http://localhost:8000   адмінка: http://localhost:8000/admin
    python bot/main.py bot      -> підключити Telegram (один раз)
    python bot/main.py server   -> вказати домен і пароль для адмінки
"""
import getpass
import json
import re
import sys
import threading
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs

import database
import security
import telegram_bot

BOT_FOLDER = Path(__file__).resolve().parent
SITE_FOLDER = BOT_FOLDER.parent
PORT = 8000

HTML = "text/html; charset=utf-8"
CSS = "text/css; charset=utf-8"
JS = "text/javascript; charset=utf-8"

# Тільки ці файли можна відкрити в браузері
FILES = {
    "/": (SITE_FOLDER / "index.html", HTML),
    "/index.html": (SITE_FOLDER / "index.html", HTML),
    "/status.html": (SITE_FOLDER / "status.html", HTML),
    "/admin": (BOT_FOLDER / "admin.html", HTML),
    "/css/style.css": (SITE_FOLDER / "css/style.css", CSS),
    "/css/icons.css": (SITE_FOLDER / "css/icons.css", CSS),
    "/js/script.js": (SITE_FOLDER / "js/script.js", JS),
    "/js/lang.js": (SITE_FOLDER / "js/lang.js", JS),
    "/js/status.js": (SITE_FOLDER / "js/status.js", JS),
    "/fonts/manrope-latin.woff2": (SITE_FOLDER / "fonts/manrope-latin.woff2", "font/woff2"),
    "/fonts/manrope-latin-ext.woff2": (SITE_FOLDER / "fonts/manrope-latin-ext.woff2", "font/woff2"),
    "/fonts/manrope-cyrillic.woff2": (SITE_FOLDER / "fonts/manrope-cyrillic.woff2", "font/woff2"),
}


settings = {}

forms_limit = security.Limiter(limit=5, seconds=600)      # 5 заявок за 10 хвилин
password_limit = security.Limiter(limit=8, seconds=900)   # 8 помилок пароля за 15 хвилин


class Handler(BaseHTTPRequestHandler):
    timeout = 20

    def reply(self, status, body, content_type, headers=()):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        for name, value in headers:
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def reply_json(self, data, status=200):
        self.reply(status, json.dumps(data, ensure_ascii=False).encode(), "application/json",
                   [("Cache-Control", "no-store")])

    def host_allowed(self):
        # відповідаємо тільки на localhost і на ваш домен
        allowed = [f"localhost:{PORT}", f"127.0.0.1:{PORT}"]
        domain = settings.get("domain")
        if domain:
            allowed += [domain, "www." + domain]
        return self.headers.get("Host", "").lower() in allowed

    def visitor_ip(self):
        # на сервері перед нами стоїть Caddy, справжню адресу передає він
        ip = self.client_address[0]
        forwarded = self.headers.get("X-Forwarded-For")
        if ip == "127.0.0.1" and forwarded:
            return forwarded.split(",")[-1].strip()
        return ip

    def admin_allowed(self):
        """True, якщо можна показувати заявки. Інакше сам відповідає відмовою."""
        if "password" not in settings:
            # без пароля адмінка працює тільки на вашому комп'ютері
            local = self.headers.get("Host") in (f"localhost:{PORT}", f"127.0.0.1:{PORT}")
            if local and not self.headers.get("X-Forwarded-For"):
                return True
            self.reply_json({"error": "forbidden"}, 403)
            return False

        ip = self.visitor_ip()
        if password_limit.blocked(ip):
            self.reply_json({"error": "too many attempts"}, 429)
            return False
        header = self.headers.get("Authorization")
        if header and security.check_password(header, settings):
            return True
        if header:
            password_limit.add(ip)
        self.reply(401, b"Password required", "text/plain",
                   [("WWW-Authenticate", 'Basic realm="TrueByte admin", charset="UTF-8"')])
        return False

    def read_json(self):
        if self.headers.get_content_type() != "application/json":
            raise ValueError("expected json")
        size = int(self.headers["Content-Length"])
        if not 0 < size < 20000:
            raise ValueError("bad size")
        data = json.loads(self.rfile.read(size))
        if not isinstance(data, dict):
            raise ValueError("expected object")
        return data

    def do_GET(self):
        if not self.host_allowed():
            return self.reply_json({"error": "forbidden"}, 403)
        url = urlparse(self.path)

        if url.path == "/api/status":
            code = parse_qs(url.query).get("code", [""])[0]
            item = database.find_request(code)
            if item:
                self.reply_json({"status": item["status"], "created": item["created"]})
            else:
                self.reply_json({"error": "not found"}, 404)
        elif url.path == "/api/requests":
            if self.admin_allowed():
                self.reply_json(database.all_requests())
        elif url.path in FILES:
            if url.path == "/admin" and not self.admin_allowed():
                return
            path, content_type = FILES[url.path]
            self.reply(200, path.read_bytes(), content_type)
        else:
            self.reply_json({"error": "not found"}, 404)

    def do_POST(self):
        if not self.host_allowed():
            return self.reply_json({"error": "forbidden"}, 403)
        try:
            if self.path == "/api/requests":
                self.create_request(self.read_json())
            elif self.path == "/api/set-status":
                if not self.admin_allowed():
                    return
                data = self.read_json()
                database.set_status(str(data["code"]), str(data["status"]))
                self.reply_json({"ok": True})
            else:
                self.reply_json({"error": "not found"}, 404)
        except (ValueError, KeyError, TypeError):
            self.reply_json({"error": "bad request"}, 400)

    def create_request(self, data):
        ip = self.visitor_ip()
        if forms_limit.blocked(ip):
            return self.reply_json({"error": "too many requests"}, 429)
        forms_limit.add(ip)

        # приховане поле: людина його не бачить, а спам-робот заповнює
        if data.get("website"):
            return self.reply_json({"error": "bad request"}, 400)

        name = str(data["name"]).strip()
        email = str(data["email"]).strip()
        message = str(data["message"]).strip()
        if not name or not message or "@" not in email:
            raise ValueError("empty fields")

        item = database.add_request("site", name, email, str(data.get("subject", "")), message)
        threading.Thread(target=telegram_bot.notify_owner, args=(item,)).start()
        self.reply_json({"code": item["code"]})

    def log_message(self, *args):
        pass  # не засмічуємо консоль


def setup_server():
    """Питає домен і пароль для адмінки та зберігає їх."""
    domain = input("Ваш домен (наприклад truebytetech.ro): ").strip().lower()
    if not re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+", domain):
        sys.exit("Це не схоже на домен. Пишіть без https:// і без /")
    while True:
        password = getpass.getpass("Придумайте пароль для адмінки (від 10 символів, при наборі його не видно): ")
        if len(password) < 10:
            print("Закороткий, треба від 10 символів.")
        elif password != getpass.getpass("Ще раз той самий пароль: "):
            print("Паролі не збіглися.")
        else:
            break
    security.save_settings(domain, password)
    print("Збережено. Логін для адмінки: admin")


def main():
    if sys.argv[1:] == ["server"]:
        setup_server()
        return
    if sys.argv[1:] == ["bot"] or (sys.stdin.isatty() and not telegram_bot.TOKEN):
        telegram_bot.setup()

    database.create_table()
    settings.update(security.load_settings())
    if telegram_bot.TOKEN:
        threading.Thread(target=telegram_bot.run, daemon=True).start()
        print("Telegram бот працює")
    else:
        print("Telegram бот вимкнений (щоб підключити: python bot/main.py bot). Сайт і база працюють.")

    print(f"Сайт:    http://localhost:{PORT}")
    print(f"Адмінка: http://localhost:{PORT}/admin")
    print("Зупинити: Ctrl+C")
    try:
        ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        print("Зупинено")


if __name__ == "__main__":
    main()
