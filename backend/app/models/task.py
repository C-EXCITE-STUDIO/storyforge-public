"""Thread-safe registry for the local worker process. Jobs expire on restart."""
from dataclasses import dataclass, asdict, field, replace
from datetime import datetime, timezone, timedelta
from threading import RLock
from uuid import uuid4
from enum import StrEnum


class TaskStatus(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


def now():
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class Task:
    task_type: str
    metadata: dict
    task_id: str = field(default_factory=lambda: uuid4().hex)
    created_at: datetime = field(default_factory=now)
    updated_at: datetime = field(default_factory=now)
    status: TaskStatus = TaskStatus.PENDING
    progress: int = 0
    message: str = ""
    progress_detail: dict = field(default_factory=dict)
    result: dict | None = None
    error: str | None = None

    def to_dict(self):
        return dict(asdict(self), created_at=self.created_at.isoformat(),
                    updated_at=self.updated_at.isoformat(), status=self.status.value)


class TaskManager:
    _jobs = {}
    _lock = RLock()

    def create_task(self, task_type, metadata=None):
        job = Task(task_type, dict(metadata or {}))
        with self._lock:
            self.cleanup_old_tasks()
            self._jobs[job.task_id] = job
        return job.task_id

    def get_task(self, task_id):
        with self._lock:
            return self._jobs.get(task_id)

    def update_task(self, task_id, **changes):
        with self._lock:
            job = self._jobs.get(task_id)
            if not job:
                return
            if changes.get("status"):
                changes["status"] = TaskStatus(changes["status"])
            self._jobs[task_id] = replace(job, updated_at=now(), **{
                k: v for k, v in changes.items() if v is not None
            })

    def list_tasks(self, task_type=None):
        with self._lock:
            return [t.to_dict() for t in reversed(self._jobs.values())
                    if not task_type or t.task_type == task_type]

    def complete_task(self, task_id, result):
        self.update_task(task_id, status=TaskStatus.COMPLETED, progress=100, result=result)

    def fail_task(self, task_id, error):
        self.update_task(task_id, status=TaskStatus.FAILED, error=error)

    def cleanup_old_tasks(self, max_age_hours=24):
        cutoff = now() - timedelta(hours=max_age_hours)
        with self._lock:
            for key, job in list(self._jobs.items()):
                if job.status in (TaskStatus.COMPLETED, TaskStatus.FAILED) and job.updated_at < cutoff:
                    del self._jobs[key]
