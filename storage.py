import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Dict, List, Tuple


class SurveyStorage:
    def __init__(self, db_path: str = "surveys.db") -> None:
        self.db_path = db_path
        self._ensure_db()

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _ensure_db(self) -> None:
        Path(self.db_path).touch(exist_ok=True)
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS surveys (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS questions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    survey_id INTEGER NOT NULL,
                    text TEXT NOT NULL,
                    FOREIGN KEY (survey_id) REFERENCES surveys(id)
                );

                CREATE TABLE IF NOT EXISTS answers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    survey_id INTEGER NOT NULL,
                    question_id INTEGER NOT NULL,
                    answer_text TEXT NOT NULL,
                    submitted_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (survey_id) REFERENCES surveys(id),
                    FOREIGN KEY (question_id) REFERENCES questions(id)
                );
                """
            )

    def create_survey(self, title: str, questions: List[str]) -> int:
        cleaned = [q.strip() for q in questions if q.strip()]
        if not title.strip() or not cleaned:
            raise ValueError("Survey title and at least one question are required")

        with self._connect() as conn:
            cur = conn.execute("INSERT INTO surveys(title) VALUES (?)", (title.strip(),))
            survey_id = cur.lastrowid
            conn.executemany(
                "INSERT INTO questions(survey_id, text) VALUES (?, ?)",
                [(survey_id, q) for q in cleaned],
            )
            return int(survey_id)

    def list_surveys(self) -> List[sqlite3.Row]:
        with self._connect() as conn:
            return conn.execute(
                "SELECT id, title, created_at FROM surveys ORDER BY id DESC"
            ).fetchall()

    def get_survey(self, survey_id: int):
        with self._connect() as conn:
            survey = conn.execute(
                "SELECT id, title FROM surveys WHERE id = ?", (survey_id,)
            ).fetchone()
            if not survey:
                return None, []
            questions = conn.execute(
                "SELECT id, text FROM questions WHERE survey_id = ? ORDER BY id",
                (survey_id,),
            ).fetchall()
            return survey, questions

    def submit_answers(self, survey_id: int, answers: Dict[int, str]) -> None:
        with self._connect() as conn:
            conn.executemany(
                "INSERT INTO answers(survey_id, question_id, answer_text) VALUES (?, ?, ?)",
                [
                    (survey_id, qid, text.strip())
                    for qid, text in answers.items()
                    if str(text).strip()
                ],
            )

    def aggregated_results(self, survey_id: int) -> List[Tuple[str, int]]:
        with self._connect() as conn:
            return conn.execute(
                """
                SELECT q.text AS question_text, COUNT(a.id) AS answers_count
                FROM questions q
                LEFT JOIN answers a ON a.question_id = q.id
                WHERE q.survey_id = ?
                GROUP BY q.id
                ORDER BY q.id
                """,
                (survey_id,),
            ).fetchall()
