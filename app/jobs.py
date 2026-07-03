"""Asynchrone Hintergrund-Jobs (Scans) mit Fortschrittsanzeige fuers UI."""
from __future__ import annotations

import asyncio
import traceback
import uuid
from typing import Any, Awaitable, Callable


class Job:
    def __init__(self, job_type: str, query: str):
        self.id = uuid.uuid4().hex[:12]
        self.type = job_type
        self.query = query
        self.status = "laeuft"      # laeuft | fertig | fehler
        self.progress = 0
        self.total = 0
        self.message = "Startet ..."
        self.result: Any = None
        self.error: str = ""

    def report(self, progress: int, total: int, message: str) -> None:
        self.progress = progress
        self.total = total
        self.message = message

    def to_dict(self) -> dict:
        return {
            "id": self.id, "type": self.type, "query": self.query,
            "status": self.status, "progress": self.progress, "total": self.total,
            "message": self.message, "error": self.error,
            "result": self.result if self.status == "fertig" else None,
        }


class JobManager:
    def __init__(self):
        self.jobs: dict[str, Job] = {}

    def start(self, job_type: str, query: str,
              coro_factory: Callable[[Job], Awaitable[Any]]) -> Job:
        job = Job(job_type, query)
        self.jobs[job.id] = job

        async def runner():
            try:
                job.result = await coro_factory(job)
                job.status = "fertig"
                job.message = "Fertig"
            except Exception as exc:  # Fehler landen sichtbar im UI, nicht im Log
                job.status = "fehler"
                job.error = f"{exc}"
                traceback.print_exc()

        asyncio.get_running_loop().create_task(runner())
        # Nur die letzten 50 Jobs behalten
        if len(self.jobs) > 50:
            for jid in list(self.jobs)[:-50]:
                del self.jobs[jid]
        return job

    def get(self, job_id: str) -> Job | None:
        return self.jobs.get(job_id)


manager = JobManager()
