import unittest
from unittest.mock import patch

from main import run
from quiz import connect, handle, online


def sample():
    return "Capital of France?", ["Paris", "London", "Rome", "Oslo"]


class QuizTests(unittest.TestCase):
    def setUp(self):
        self.db = connect(":memory:")
        self.addCleanup(self.db.close)

    def send(self, text, uid=1):
        return handle(self.db, uid, text, sample)[0]

    def test_choice(self):
        line = next(x for x in self.send("/quiz").splitlines() if "Paris" in x)
        self.assertEqual(self.send(line[0]), "Верно!")

    def test_wrong(self):
        self.send("/quiz")
        self.assertIn("Paris", self.send("Rome"))
        self.assertIn("0 из 1", self.send("/stats"))

    def test_open(self):
        self.send("Открытый")
        self.assertNotIn("Paris", self.send("/quiz"))
        self.assertIn("Длина: 5", self.send("/hint"))
        self.assertEqual(self.send(" PARIS "), "Верно!")

    def test_duplicate(self):
        self.send("/quiz")
        self.send("Paris")
        self.send("Paris")
        self.assertIn("1 из 1", self.send("/stats"))

    def test_invalid(self):
        self.send("/quiz")
        self.assertIn("от 1", self.send("9"))
        self.assertEqual(self.send("Paris"), "Верно!")

    def test_users(self):
        self.send("Открытый")
        self.assertIn("Варианты", self.send("/settings", 2))

    def test_restart(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "quiz.sqlite"
            db = connect(path)
            handle(db, 1, "Открытый")
            handle(db, 1, "/quiz", sample)
            db.close()
            db = connect(path)
            self.assertIn("Открытый", handle(db, 1, "/settings")[0])
            self.assertEqual(handle(db, 1, "Paris")[0], "Верно!")
            db.close()

    @patch("quiz.urlopen", side_effect=TimeoutError)
    def test_timeout(self, mock):
        self.assertIn("недоступен", handle(self.db, 1, "/quiz")[0])

    @patch("quiz.urlopen")
    def test_html(self, mock):
        import io
        mock.return_value = io.BytesIO(
            b'{"response_code":0,"results":[{"question":"A &amp; B",'
            b'"correct_answer":"a","incorrect_answers":["b","c","d"]}]}')
        self.assertEqual(online()[0], "A & B")

    @patch("main.api")
    def test_telegram(self, mock):
        msg = {"text": "/stats", "chat": {"type": "private", "id": 8}}
        mock.side_effect = [[{"update_id": 5, "message": msg}], {}, KeyboardInterrupt]
        with self.assertRaises(KeyboardInterrupt):
            run(self.db, "test")
        self.assertEqual(mock.call_args_list[1].kwargs["chat_id"], 8)
        self.assertEqual(mock.call_args.kwargs["offset"], 6)
