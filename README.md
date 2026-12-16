# TrueByte Tech

Сайт компанії з базою даних заявок та Telegram ботом.
HTML + CSS + JavaScript, сервер і бот на Python. Нічого встановлювати, крім Python 3.

## Що де лежить

```
index.html               головна сторінка
status.html              "Моя заявка": статус за кодом
css/style.css            вигляд (кольори на самому початку файлу)
css/icons.css            іконки
js/script.js             меню, конструктор, форма
js/status.js             перевірка статусу
js/lang.js               переклад UA / EN
bot/main.py              запускає сайт + базу + бота
bot/database.py          база даних SQLite
bot/telegram_bot.py      Telegram бот
bot/texts.json           тексти бота двома мовами
bot/admin.html           адмінка із заявками
fonts/                   шрифт
bot/data/                з'явиться сама: requests.db і requests.json
```

## Запуск
Потрібен Python 3 (python.org).

- **Windows:** двічі клікніть `start-windows.bat`
- **Mac:** двічі клікніть `start-mac.command`

Сайт: http://localhost:8000, адмінка із заявками: http://localhost:8000/admin

## Підключити Telegram (один раз)
При першому запуску програма сама попросить:
1. вставити токен від @BotFather;
2. надіслати боту код, який вона покаже.

Все, більше нічого редагувати не треба. Якщо пропустили: `python bot/main.py bot`.

Команди клієнта: `/start`, `/status КОД`. Ваші команди: `/stats`, `/json`.

## GitHub і GitHub Pages
Settings -> Pages -> Deploy from a branch -> main, / (root).
GitHub Pages показує тільки сторінки. База, бот і адмінка працюють там, де запущений Python
(ваш комп'ютер або сервер).

**Не заливайте на GitHub `bot/secret.py` та папку `bot/data/`** (токен і дані клієнтів).
