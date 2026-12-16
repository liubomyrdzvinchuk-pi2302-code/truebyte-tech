"""Telegram бот: приймає заявки від клієнтів і показує їх власнику."""
import json
import secrets
import time
import urllib.request
import uuid
from pathlib import Path

import database
import security

requests_limit = security.Limiter(limit=5, seconds=600)

try:
    from secret import TOKEN, CHAT_ID
except ImportError:  # файлу secret.py немає: сайт працює, бот вимкнений
    TOKEN, CHAT_ID = "", ""

API = "https://api.telegram.org/bot"
TEXTS = json.loads(Path(__file__).with_name("texts.json").read_text(encoding="utf-8"))

# Що зараз робить кожен клієнт: яку мову вибрав, який тип проєкту
users = {}


def call(method, data):
    request = urllib.request.Request(
        API + TOKEN + "/" + method,
        json.dumps(data).encode(),
        {"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=40) as response:
        return json.load(response)["result"]


def send(chat_id, text, buttons=None):
    data = {"chat_id": chat_id, "text": text}
    if buttons:
        rows = [[{"text": label, "callback_data": value} for label, value in row] for row in buttons]
        data["reply_markup"] = {"inline_keyboard": rows}
    call("sendMessage", data)


def is_owner(chat_id):
    return str(chat_id) == str(CHAT_ID)


def notify_owner(item):
    """Надсилає власнику нову заявку з кнопками статусу."""
    if not TOKEN or not CHAT_ID:
        return
    text = (
        f"Нова заявка {item['code']} ({item['source']})\n\n"
        f"Імʼя: {item['name']}\nКонтакт: {item['contact']}\n"
        f"Тема: {item['subject'] or '-'}\n\n{item['message']}"
    )
    code = item["code"]
    buttons = [[("В роботу", f"set:work:{code}"), ("Готово", f"set:done:{code}"), ("Спам", f"set:spam:{code}")]]
    try:
        send(CHAT_ID, text[:4000], buttons)
    except Exception as error:
        print("Telegram не відповів:", type(error).__name__)


def send_stats():
    items = database.all_requests()
    names = TEXTS["uk"]["statuses"]
    lines = [f"Всього заявок: {len(items)}"]
    for status in database.STATUSES:
        count = len([item for item in items if item["status"] == status])
        lines.append(f"{names[status]}: {count}")
    send(CHAT_ID, "\n".join(lines))


def send_json_file():
    boundary = uuid.uuid4().hex
    body = (
        f'--{boundary}\r\nContent-Disposition: form-data; name="chat_id"\r\n\r\n{CHAT_ID}\r\n'
        f'--{boundary}\r\nContent-Disposition: form-data; name="document"; filename="requests.json"\r\n'
        "Content-Type: application/json\r\n\r\n"
    ).encode() + database.JSON_FILE.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
    request = urllib.request.Request(
        API + TOKEN + "/sendDocument", body,
        {"Content-Type": "multipart/form-data; boundary=" + boundary},
    )
    urllib.request.urlopen(request, timeout=40).close()


def handle_button(query):
    chat_id = query["message"]["chat"]["id"]
    parts = query["data"].split(":")
    call("answerCallbackQuery", {"callback_query_id": query["id"]})

    if parts[0] == "lang" and parts[1] in TEXTS:
        lang = parts[1]
        users[chat_id] = {"lang": lang}
        buttons = [[(name, f"type:{i}")] for i, name in enumerate(TEXTS[lang]["types"])]
        send(chat_id, TEXTS[lang]["choose_type"], buttons)

    elif parts[0] == "type":
        user = users.setdefault(chat_id, {"lang": "uk"})
        texts = TEXTS[user["lang"]]
        user["subject"] = texts["types"][int(parts[1])]
        send(chat_id, texts["describe"])

    elif parts[0] == "set" and is_owner(chat_id):
        status, code = parts[1], parts[2]
        database.set_status(code, status)
        send(chat_id, f"{code}: {TEXTS['uk']['statuses'][status]}")


def handle_message(message):
    chat = message["chat"]
    chat_id = chat["id"]
    text = message.get("text", "").strip()
    if not text or chat["type"] != "private":
        return

    user = users.setdefault(chat_id, {"lang": "uk"})
    texts = TEXTS[user["lang"]]

    if text == "/start":
        send(chat_id, "Мова / Language", [[("Українська", "lang:uk"), ("English", "lang:en")]])
    elif text.startswith("/status"):
        item = database.find_request(text[len("/status"):])
        if item:
            send(chat_id, texts["status"].format(code=item["code"], status=texts["statuses"][item["status"]]))
        else:
            send(chat_id, texts["not_found"])
    elif text == "/stats" and is_owner(chat_id):
        send_stats()
    elif text == "/json" and is_owner(chat_id):
        send_json_file()
    elif "subject" in user and not text.startswith("/"):
        if requests_limit.blocked(chat_id):
            send(chat_id, texts["too_many"])
            return
        requests_limit.add(chat_id)
        username = chat.get("username")
        contact = "@" + username if username else f"Telegram id {chat_id}"
        item = database.add_request("telegram", chat.get("first_name", "-"), contact, user.pop("subject"), text)
        send(chat_id, texts["saved"].format(code=item["code"]))
        notify_owner(item)
    else:
        send(chat_id, texts["help"])


def run():
    """Безкінечно питає Telegram, чи є нові повідомлення."""
    offset = 0
    while True:
        try:
            updates = call("getUpdates", {"offset": offset, "timeout": 25})
        except Exception as error:
            print("Немає звʼязку з Telegram:", type(error).__name__)
            time.sleep(5)
            continue
        for update in updates:
            offset = update["update_id"] + 1
            try:
                if "callback_query" in update:
                    handle_button(update["callback_query"])
                elif "message" in update:
                    handle_message(update["message"])
            except Exception as error:
                print("Помилка:", type(error).__name__)


def wait_for_owner(code):
    """Чекає 3 хвилини, поки власник надішле боту код, і повертає його chat id."""
    offset = 0
    deadline = time.time() + 180
    while time.time() < deadline:
        for update in call("getUpdates", {"offset": offset, "timeout": 10}):
            offset = update["update_id"] + 1
            message = update.get("message", {})
            if message.get("text", "").strip() == code and message["chat"]["type"] == "private":
                call("getUpdates", {"offset": offset})  # позначаємо повідомлення прочитаним
                return str(message["chat"]["id"])
    return ""


def setup():
    """Підключення бота: людина вставляє токен, решту програма робить сама."""
    global TOKEN, CHAT_ID
    print("\nПідключення Telegram бота")
    print("1. У Telegram відкрийте @BotFather, напишіть /newbot і скопіюйте токен.")
    token = input("2. Вставте токен сюди (або просто Enter, щоб пропустити): ").strip()
    if not token:
        return

    TOKEN = token
    try:
        bot = call("getMe", {})
        code = str(secrets.randbelow(900000) + 100000)
        print(f"3. Відкрийте https://t.me/{bot['username']} і надішліть боту цей код: {code}")
        owner = wait_for_owner(code)
    except Exception:
        TOKEN = ""
        print("Не вийшло. Перевірте токен та інтернет і спробуйте ще раз.")
        return

    if not owner:
        TOKEN = ""
        print("Код не прийшов за 3 хвилини. Спробуйте ще раз: python bot/main.py bot")
        return

    CHAT_ID = owner
    text = f"TOKEN = {TOKEN!r}\nCHAT_ID = {CHAT_ID!r}\n"
    Path(__file__).with_name("secret.py").write_text(text, encoding="utf-8")
    send(CHAT_ID, "Готово! Сюди приходитимуть заявки з сайту.")
    print("Готово! Бот підключений.\n")
