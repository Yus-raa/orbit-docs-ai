"""Database queries live here so the route and service code stays readable."""
from typing import Optional
from sqlalchemy import select
from sqlalchemy.orm import Session
from .models import Question, Document, Job, now_iso


class Repo:
    def __init__(self, session: Session):
        self.s = session

    def add_question(self, caller: str, text: str, answer: str, sources: list[str], provider: str) -> Question:
        row = Question(caller=caller, text=text, answer=answer, sources=",".join(sources), provider=provider)
        self.s.add(row); self.s.commit(); self.s.refresh(row)
        return row

    def get_question(self, qid: int) -> Optional[Question]:
        return self.s.get(Question, qid)

    def list_questions(self, caller: Optional[str], limit: int, offset: int) -> list[Question]:
        q = select(Question).order_by(Question.id.desc()).limit(limit).offset(offset)
        if caller:
            q = q.where(Question.caller == caller)
        return list(self.s.scalars(q).all())

    def delete_question(self, qid: int) -> bool:
        row = self.s.get(Question, qid)
        if not row: return False
        self.s.delete(row); self.s.commit(); return True

    def add_document(self, caller: str, original_name: str, stored_name: str, size_bytes: int) -> Document:
        row = Document(caller=caller, original_name=original_name, stored_name=stored_name, size_bytes=size_bytes)
        self.s.add(row); self.s.commit(); self.s.refresh(row); return row

    def list_documents(self) -> list[Document]:
        return list(self.s.scalars(select(Document).order_by(Document.id)).all())

    def add_job(self, kind: str, topic: str, caller: str, key: Optional[str]) -> Job:
        row = Job(kind=kind, topic=topic, caller=caller, idempotency_key=key)
        self.s.add(row); self.s.commit(); self.s.refresh(row); return row

    def get_job(self, job_id: int) -> Optional[Job]:
        return self.s.get(Job, job_id)

    def find_job_by_key(self, key: str) -> Optional[Job]:
        return self.s.scalars(select(Job).where(Job.idempotency_key == key)).first()

    def set_job(self, job_id: int, status: str, result: str = "", error: str = "") -> None:
        job = self.s.get(Job, job_id)
        if job:
            job.status, job.result, job.error, job.updated_at = status, result, error, now_iso()
            self.s.commit()

    def count_jobs_by_status(self, status: str) -> int:
        return len(self.s.scalars(select(Job).where(Job.status == status)).all())

    def fail_stale_jobs(self) -> int:
        stale = list(self.s.scalars(select(Job).where(Job.status.in_(["running", "queued"]))).all())
        for job in stale:
            job.status, job.error, job.updated_at = "failed", "Interrupted by a restart", now_iso()
        self.s.commit(); return len(stale)

    def delete_finished_jobs(self) -> int:
        rows = list(self.s.scalars(select(Job).where(Job.status.in_(["complete", "failed"]))).all())
        for row in rows: self.s.delete(row)
        self.s.commit(); return len(rows)
