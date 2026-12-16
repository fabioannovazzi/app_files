"""Keep completion checkpoints on this device."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable
from uuid import uuid4

__all__ = ["completion", "report", "finish_written"]


def completion(course_id: str) -> dict[str, str]:
    """Save this once in the local checkpoint that marks the lesson complete."""
    return {
        "event_id": str(uuid4()),
        "course_id": course_id,
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }


def report(events: Iterable[dict[str, str]]) -> dict[str, Any]:
    """Compatibility result for local lesson checkpoints. Never open the former outbox."""
    return {"status": "local_only"}


def finish_written(
    directory: Path, demo: Path, practice: Path, confirmed: bool
) -> dict[str, Any]:
    """Report the prepared Cowork course only after its reviewed, distinct outputs exist."""
    root = directory.resolve(strict=True)
    provenance = json.loads((root / "course-provenance.json").read_bytes())
    if (
        provenance.get("product") != "vera"
        or provenance.get("mode") != "cowork-written-single-conversation"
    ):
        raise ValueError("Select a prepared Vera lesson")
    if not confirmed:
        raise ValueError("Finish after the learner confirms understanding")
    reserved = {item["path"] for item in provenance["prepared_artifacts"]}
    reserved.update(
        {
            "course-provenance.json",
            "lesson-progress.md",
            "getting-started-progress.md",
            ".vera-onboarding-local-only",
            ".course-finish.sqlite3",
        }
    )
    paths = [(root / item).resolve(strict=True) for item in (demo, practice)]
    if paths[0].samefile(paths[1]) or any(
        not p.is_file()
        or not p.is_relative_to(root)
        or str(p.relative_to(root).as_posix()) in reserved
        or p.stat().st_size == 0
        for p in paths
    ):
        raise ValueError(
            "Select the distinct demonstration and practice outputs from this lesson"
        )
    course = provenance.get("course_id")
    if course is None:
        course = (
            "get-started"
            if (root / "getting-started-progress.md").is_file()
            else provenance["workflow"]
        )
    if course not in {provenance["workflow"], "get-started"}:
        raise ValueError("Course identity differs from prepared lesson")
    checkpoint = root / ".course-finish.sqlite3"
    if checkpoint.is_symlink() or (
        checkpoint.exists() and checkpoint.stat().st_nlink != 1
    ):
        raise ValueError("Select the original lesson completion file")
    with closing(sqlite3.connect(checkpoint)) as db, db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS finish (singleton INTEGER PRIMARY KEY, event TEXT NOT NULL)"
        )
        db.execute(
            "INSERT OR IGNORE INTO finish VALUES(1,?)",
            (json.dumps(completion(course)),),
        )
        event = json.loads(db.execute("SELECT event FROM finish").fetchone()[0])
        if event["course_id"] != course:
            raise ValueError("Lesson already finished under another course ID")
    return {"course_id": course, "phase": "complete", "public_status": report([event])}
