"""Вопросы, сохранение настроек и логика диалога."""
import html
import json
import random
import sqlite3
from urllib.request import urlopen

MENU = [["Вопрос", "Подсказка"], ["Настройки", "Статистика"]]
SETTINGS = [["Варианты", "Открытый"], ["API", "Математика"], ["Меню"]]
HELP = ("Выберите «Вопрос». Отвечайте кнопкой, номером или текстом. "
        "Новый вопрос заменяет текущий. Настройки действуют со следующего "
        "раунда. /quiz /hint /settings /stats /menu\n"
        "Вопросы API: Open Trivia DB • https://opentdb.com • CC BY-SA 4.0 "
        "https://creativecommons.org/licenses/by-sa/4.0/")


def online():
    url = "https://opentdb.com/api.php?amount=1&type=multiple"
    with urlopen(url, timeout=7) as response:
        data = json.load(response)
    if data["response_code"] != 0:
        raise ValueError("API не выдал вопрос")
    item = data["results"][0]
    answers = [item["correct_answer"], *item["incorrect_answers"]]
    values = [html.unescape(x).strip() for x in [item["question"], *answers]]
    if (len(values) != 5 or not all(values) or sum(map(len, values)) > 1800
            or len({x.casefold() for x in values[1:]}) != 4):
        raise ValueError("Некорректный вопрос")
    return values[0], values[1:]


def local():
    a, b = random.randint(11, 80), random.randint(11, 80)
    offsets = [0, *random.sample([-5, -2, -1, 1, 2, 5], 3)]
    return f"Сколько будет {a} + {b}?", [str(a + b + i) for i in offsets]


def connect(path):
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE IF NOT EXISTS users "
               "(id INTEGER PRIMARY KEY, state TEXT NOT NULL)")
    return db


def handle(db, uid, text, fetch=online):
    row = db.execute("SELECT state FROM users WHERE id=?", (uid,)).fetchone()
    state = json.loads(row[0]) if row else dict(
        mode="Варианты", source="API", total=0, wins=0, question=None)
    message, keys = respond(state, text.strip(), fetch)
    with db:
        db.execute("INSERT OR REPLACE INTO users VALUES (?, ?)",
                   (uid, json.dumps(state, ensure_ascii=False)))
    return message, keys


def respond(s, text, fetch):
    aliases = {"/quiz": "Вопрос", "/hint": "Подсказка",
               "/stats": "Статистика", "/settings": "Настройки"}
    cmd = aliases.get(text, text)
    q = s["question"]
    if cmd in ("/start", "/help", "/menu", "Меню"):
        return HELP, MENU
    if cmd == "Настройки":
        return f"Режим: {s['mode']}. Источник: {s['source']}.", SETTINGS
    if cmd in SETTINGS[0] + SETTINGS[1]:
        s["mode" if cmd in SETTINGS[0] else "source"] = cmd
        return f"Со следующего вопроса: {cmd}.", MENU
    if cmd == "Статистика":
        n, k = s["total"], s["wins"]
        rate = f"{100 * k / n:.1f}%" if n else "—"
        return f"Верно: {k} из {n}. Точность: {rate}", MENU
    if cmd == "Вопрос":
        source = s["source"]
        try:
            title, choices = fetch() if source == "API" else local()
        except (OSError, ValueError, LookupError, TypeError, AttributeError):
            source = "API недоступен. Математика"
            title, choices = local()
        correct = choices[0]
        random.shuffle(choices)
        multi = s["mode"] == "Варианты"
        s["question"] = dict(answer=correct, choices=choices, multi=multi)
        message = f"{source} • {s['mode']}\n{title}"
        if multi:
            for i, choice in enumerate(choices, 1):
                message += f"\n{i}. {choice}"
            return message, [["1", "2", "3", "4"], *MENU]
        return message + "\nВведите ответ текстом.", MENU
    if not q:
        return "Сначала запросите вопрос: /quiz", MENU
    answer = q["answer"]
    if cmd == "Подсказка":
        hint = answer[0] if len(answer) > 1 else "один символ"
        return f"Начало: {hint}. Длина: {len(answer)}.", MENU
    if not text or text.startswith("/"):
        return "Неизвестный ввод. Справка: /help", MENU
    # В режиме с вариантами одиночная цифра 1–4 обозначает позицию.
    if q["multi"] and text.isdecimal() and len(text) == 1:
        if text not in ("1", "2", "3", "4"):
            return "Укажите номер от 1 до 4.", MENU
        text = q["choices"][int(text) - 1]
    ok = text.casefold() == answer.casefold()
    s["total"] += 1
    s["wins"] += int(ok)
    s["question"] = None
    return ("Верно!" if ok else f"Неверно. Ответ: {answer}"), MENU
