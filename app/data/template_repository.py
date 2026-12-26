"""Biểu mẫu và ngân hàng câu hỏi: phần có sẵn đọc từ tệp, phần tự tạo nằm trong dữ liệu."""

import json
from functools import lru_cache

from app.core.questions import Question, Template, from_dicts, to_dicts
from app.data.database import Database
from app.paths import ASSETS


@lru_cache(maxsize=1)
def _bundled() -> dict:
    return json.loads((ASSETS / "questions.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def builtin_questions() -> tuple[Question, ...]:
    return tuple(
        Question.from_dict({"topic": topic, **item})
        for topic, items in _bundled()["questions"].items()
        for item in items
    )


@lru_cache(maxsize=1)
def builtin_templates() -> tuple[Template, ...]:
    """Mỗi biểu mẫu lấy câu theo nhóm: {"Tên nhóm": [số thứ tự câu trong nhóm, từ 0]}."""
    result = []
    for number, item in enumerate(_bundled()["templates"], start=1):
        questions = [
            Question.from_dict({"topic": topic, **_bundled()["questions"][topic][index]})
            for topic, indexes in item["pick"]
            for index in indexes
        ]
        result.append(
            Template(-number, item["name"], item["description"], item["icon"], tuple(questions))
        )
    return tuple(result)


class TemplateRepository:
    def __init__(self, database: Database):
        self.db = database

    def templates(self) -> list[Template]:
        """Biểu mẫu tự tạo đứng trước, mới sửa đứng đầu."""
        rows = self.db.query("SELECT * FROM templates ORDER BY updated_at DESC, id DESC")
        own = [
            Template(
                row["id"],
                row["name"],
                row["description"],
                row["icon"],
                from_dicts(json.loads(row["questions"])),
            )
            for row in rows
        ]
        return own + list(builtin_templates())

    def template(self, template_id: int) -> Template | None:
        return next((t for t in self.templates() if t.id == template_id), None)

    def save(
        self, name: str, description: str, icon: str, questions, template_id: int | None = None
    ) -> int:
        """Lưu biểu mẫu tự tạo. Id trống hoặc âm (biểu mẫu có sẵn) thì tạo mới."""
        data = json.dumps(to_dicts(questions), ensure_ascii=False)
        with self.db.transaction() as db:
            if template_id is not None and template_id > 0:
                db.execute(
                    "UPDATE templates SET name = ?, description = ?, icon = ?, questions = ?, "
                    "updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                    (name, description, icon, data, template_id),
                )
                return template_id
            cursor = db.execute(
                "INSERT INTO templates(name, description, icon, questions) VALUES (?, ?, ?, ?)",
                (name, description, icon, data),
            )
            return cursor.lastrowid

    def delete(self, template_id: int) -> None:
        with self.db.transaction() as db:
            db.execute("DELETE FROM templates WHERE id = ?", (template_id,))

    # --- Ngân hàng câu hỏi ---

    def saved_questions(self) -> list[tuple[int, Question]]:
        rows = self.db.query("SELECT id, question FROM saved_questions ORDER BY id DESC")
        return [(row["id"], Question.from_dict(json.loads(row["question"]))) for row in rows]

    def save_question(self, question: Question) -> bool:
        """Trả về False nếu câu này đã có."""
        data = json.dumps(question.to_dict(), ensure_ascii=False)
        with self.db.transaction() as db:
            cursor = db.execute(
                "INSERT OR IGNORE INTO saved_questions(question) VALUES (?)", (data,)
            )
            return cursor.rowcount > 0

    def delete_question(self, question_id: int) -> None:
        with self.db.transaction() as db:
            db.execute("DELETE FROM saved_questions WHERE id = ?", (question_id,))
