"""Telegram Bot API через стандартную библиотеку Python."""
import json
import os
import sqlite3
import sys
import time
from getpass import getpass
from pathlib import Path
from urllib.request import Request, urlopen

from quiz import connect, handle


def api(token, method, **params):
    url = f"https://api.telegram.org/bot{token}/{method}"
    req = Request(url, data=json.dumps(params).encode(),
                  headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=35) as response:
        payload = json.load(response)
    if not payload["ok"]:
        raise ValueError("Telegram отклонил запрос")
    return payload["result"]


def run(db, token):
    offset = 0
    print("Ожидание сообщений. Для остановки нажмите Ctrl+C.")
    while True:
        try:
            updates = api(token, "getUpdates", offset=offset, timeout=20,
                          allowed_updates=["message"])
            for update in updates:
                offset = update["update_id"] + 1
                msg = update.get("message", {})
                if msg.get("chat", {}).get("type") != "private":
                    continue
                uid = msg["chat"]["id"]
                if "text" in msg:
                    reply, keys = handle(db, uid, msg["text"])
                else:
                    reply, keys = "Отправьте текст или /help.", [["Меню"]]
                api(token, "sendMessage", chat_id=uid, text=reply,
                    reply_markup={"keyboard": keys, "resize_keyboard": True})
        except (OSError, ValueError, LookupError, sqlite3.Error) as error:
            # Не выводим URL запроса: он содержит токен.
            print("Ошибка:", type(error).__name__, getattr(error, "code", ""))
            time.sleep(5)


def main():
    demo = "--demo" in sys.argv
    path = ":memory:" if demo else Path(__file__).with_name("quiz.sqlite")
    db = connect(path)
    try:
        if demo:
            handle(db, 1, "Математика")
            print("Демо: /quiz, /settings, /hint, /stats. Выход: /exit")
            while True:
                text = input("> ")
                if text == "/exit":
                    break
                result, keys = handle(db, 1, text)
                print(result, *keys, sep="\n")
        else:
            token = os.environ.get("BOT_TOKEN") or getpass("Токен: ").strip()
            if not token or ":" not in token:
                print("Укажите токен от BotFather.")
                return
            run(db, token)
    finally:
        db.close()


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("Остановлено.")
    except sqlite3.Error:
        print("Проверьте доступ к файлу quiz.sqlite.")
