"""Truy vấn đợt lấy ý kiến, phiếu và câu trả lời."""

import json
from collections.abc import Iterable, Sequence
from datetime import date
from pathlib import Path

from app.core.marks import Answer
from app.core.questions import Question, from_dicts, to_dicts
from app.core.surveys import Paper, Participant, Survey, new_uid
from app.data.database import Database

_SURVEYS = """
    SELECT s.id, s.uid, s.name, s.unit, s.survey_date, s.guide, s.questions, s.layout, s.closed,
           COUNT(p.id) AS total, COALESCE(SUM(r.confirmed), 0) AS done,
           COALESCE(SUM(1 - r.confirmed), 0) AS waiting
    FROM surveys s LEFT JOIN papers p ON p.survey_id = s.id
         LEFT JOIN responses r ON r.paper_id = p.id
"""
_PAPERS = """
    SELECT p.*, r.answers, r.doubts, r.pages, r.confirmed, json_array_length(s.layout) AS page_count
    FROM papers p JOIN surveys s ON s.id = p.survey_id
         LEFT JOIN responses r ON r.paper_id = p.id
"""


class SurveyRepository:
    def __init__(self, database: Database):
        self.db = database

    # --- Đợt ---

    def surveys(self) -> list[Survey]:
        """Các đợt, mới nhất đứng đầu."""
        rows = self.db.query(f"{_SURVEYS} GROUP BY s.id ORDER BY s.survey_date DESC, s.id DESC")
        return [self._survey(row) for row in rows]

    def survey(self, survey_id: int | None) -> Survey | None:
        rows = self.db.query(f"{_SURVEYS} WHERE s.id = ? GROUP BY s.id", (survey_id,))
        return self._survey(rows[0]) if rows else None

    def survey_by_uid(self, uid: str) -> Survey | None:
        rows = self.db.query("SELECT id FROM surveys WHERE uid = ?", (uid,))
        return self.survey(rows[0]["id"]) if rows else None

    @staticmethod
    def _survey(row) -> Survey:
        data = dict(row)
        data["survey_date"] = date.fromisoformat(row["survey_date"])
        data["questions"] = from_dicts(json.loads(row["questions"]))
        data["layout"] = tuple(json.loads(row["layout"]))
        data["closed"] = bool(row["closed"])
        return Survey(**data)

    def create(
        self,
        name: str,
        unit: str,
        survey_date: date,
        guide: str,
        questions: Sequence[Question],
        layout: Sequence,
        people: Iterable[Participant],
    ) -> int:
        with self.db.transaction() as db:
            cursor = db.execute(
                "INSERT INTO surveys(uid, name, unit, survey_date, guide, questions, layout) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    new_uid(),
                    name,
                    unit,
                    survey_date.isoformat(),
                    guide,
                    json.dumps(to_dicts(questions), ensure_ascii=False),
                    json.dumps(list(layout), ensure_ascii=False),
                ),
            )
            survey_id = cursor.lastrowid
            self._add_papers(db, survey_id, 1, people)
        return survey_id

    @staticmethod
    def _add_papers(db, survey_id: int, first: int, people: Iterable[Participant]) -> None:
        db.executemany(
            "INSERT INTO papers(survey_id, number, soldier_id, full_name, rank, unit, squad) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                (survey_id, n, p.soldier_id, p.full_name, p.rank, p.unit, p.squad)
                for n, p in enumerate(people, start=first)
            ],
        )

    def add_people(self, survey_id: int, people: Iterable[Participant]) -> None:
        """Thêm người vào đợt đã tạo, số phiếu nối tiếp."""
        with self.db.transaction() as db:
            last = db.execute(
                "SELECT COALESCE(MAX(number), 0) FROM papers WHERE survey_id = ?", (survey_id,)
            ).fetchone()[0]
            self._add_papers(db, survey_id, last + 1, people)

    def set_closed(self, survey_id: int, closed: bool) -> None:
        with self.db.transaction() as db:
            db.execute("UPDATE surveys SET closed = ? WHERE id = ?", (int(closed), survey_id))

    def rename(self, survey_id: int, name: str) -> None:
        with self.db.transaction() as db:
            db.execute("UPDATE surveys SET name = ? WHERE id = ?", (name, survey_id))

    def delete_survey(self, survey_id: int) -> None:
        images = [path for paper in self.papers(survey_id) for path in self._images(paper.id)]
        with self.db.transaction() as db:
            db.execute("DELETE FROM surveys WHERE id = ?", (survey_id,))
        for path in images:
            path.unlink(missing_ok=True)

    def participation(self) -> dict[int, tuple[int, int]]:
        """{id chiến sĩ: (số phiếu đã duyệt, số đợt tham gia)}."""
        rows = self.db.query(
            """
            SELECT p.soldier_id, COALESCE(SUM(r.confirmed), 0) AS done, COUNT(*) AS total
            FROM papers p LEFT JOIN responses r ON r.paper_id = p.id
            WHERE p.soldier_id IS NOT NULL GROUP BY p.soldier_id
            """
        )
        return {row["soldier_id"]: (row["done"], row["total"]) for row in rows}

    # --- Phiếu ---

    def papers(self, survey_id: int) -> list[Paper]:
        rows = self.db.query(f"{_PAPERS} WHERE p.survey_id = ? ORDER BY p.number", (survey_id,))
        return [self._paper(row) for row in rows]

    def paper(self, paper_id: int) -> Paper:
        return self._paper(self.db.query(f"{_PAPERS} WHERE p.id = ?", (paper_id,))[0])

    def paper_by_number(self, survey_id: int, number: int) -> Paper | None:
        rows = self.db.query(
            f"{_PAPERS} WHERE p.survey_id = ? AND p.number = ?", (survey_id, number)
        )
        return self._paper(rows[0]) if rows else None

    @staticmethod
    def _paper(row) -> Paper:
        filled = row["answers"] is not None
        return Paper(
            row["id"],
            row["survey_id"],
            row["number"],
            row["soldier_id"],
            row["full_name"],
            row["rank"],
            row["unit"],
            row["squad"],
            tuple(map(Answer.from_data, json.loads(row["answers"]))) if filled else (),
            {int(k): v for k, v in json.loads(row["doubts"]).items()} if filled else {},
            tuple(json.loads(row["pages"])) if filled else (),
            bool(row["confirmed"]),
            row["page_count"],
        )

    def save(
        self,
        paper_id: int,
        answers: Sequence[Answer],
        doubts: dict[int, str],
        pages: Iterable[int],
        confirmed: bool,
        images: dict[int, bytes] | None = None,
    ) -> None:
        """Ghi câu trả lời. `images` là ảnh JPEG đã nắn phẳng của từng trang mới đọc."""
        for page, data in (images or {}).items():
            path = self.image_path(paper_id, page)
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(data)
        with self.db.transaction() as db:
            db.execute(
                """
                INSERT INTO responses(paper_id, answers, doubts, pages, confirmed)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(paper_id) DO UPDATE SET answers = excluded.answers,
                    doubts = excluded.doubts, pages = excluded.pages,
                    confirmed = excluded.confirmed, updated_at = CURRENT_TIMESTAMP
                """,
                (
                    paper_id,
                    json.dumps([a.to_data() for a in answers], ensure_ascii=False),
                    json.dumps(doubts, ensure_ascii=False),
                    json.dumps(sorted(set(pages))),
                    int(confirmed),
                ),
            )

    def clear(self, paper_ids: Iterable[int]) -> None:
        """Xóa nội dung đã nhập, phiếu trở về trạng thái chưa thu."""
        ids = list(paper_ids)
        with self.db.transaction() as db:
            db.executemany("DELETE FROM responses WHERE paper_id = ?", [(i,) for i in ids])
        for paper_id in ids:
            for path in self._images(paper_id):
                path.unlink(missing_ok=True)

    def image_path(self, paper_id: int, page: int) -> Path:
        return self.db.path.parent / "scans" / f"{paper_id}-{page}.jpg"

    def _images(self, paper_id: int) -> list[Path]:
        return list((self.db.path.parent / "scans").glob(f"{paper_id}-*.jpg"))
