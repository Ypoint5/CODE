"""SQLite connection and additive schema initialization."""

from __future__ import annotations

import sqlite3
import json
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from collections.abc import Iterator


SCHEMA_PATH = Path(__file__).with_name("schema.sql")
SCHEMA_VERSION = 5
_WRITE_LOCK = RLock()


def connect_database(db_path: str) -> sqlite3.Connection:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=30, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode = WAL")
    connection.execute("PRAGMA busy_timeout = 30000")
    return connection


def initialize_database(db_path: str) -> None:
    path = Path(db_path)
    with _WRITE_LOCK:
        previous_version = _existing_schema_version(path)
        backup_path: Path | None = None
        migration_detail: dict[str, object] = {}
        try:
            if 0 < previous_version < SCHEMA_VERSION:
                backup_path = _backup_database(path)
                migration_detail = {"additive_reading_schema": previous_version < 5}
                if previous_version < 4:
                    migration_detail.update(_migrate_exam_schema_to_v4(path))
            with connect_database(str(path)) as connection:
                connection.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
                connection.execute(
                    "INSERT OR IGNORE INTO students(student_id, display_name, grade_level, created_at) VALUES(?, ?, ?, datetime('now'))",
                    ("local-student", "Local student", "unknown"),
                )
                connection.execute(
                    "INSERT OR IGNORE INTO stu_schema_versions(version, applied_at) VALUES(?, datetime('now'))",
                    (SCHEMA_VERSION,),
                )
                if backup_path is not None:
                    connection.execute(
                        """INSERT OR IGNORE INTO stu_migration_audit(
                        migration_id, from_version, to_version, status, backup_path, detail_json, applied_at
                        ) VALUES(?, ?, ?, 'complete', ?, ?, ?)""",
                        (
                            str(uuid.uuid4()),
                            previous_version,
                            SCHEMA_VERSION,
                            str(backup_path),
                            json.dumps(migration_detail, sort_keys=True),
                            datetime.now(timezone.utc).isoformat(),
                        ),
                    )
                foreign_key_errors = connection.execute("PRAGMA foreign_key_check").fetchall()
                if foreign_key_errors:
                    raise RuntimeError("Database migration failed foreign-key validation")
                connection.commit()
        except Exception:
            if backup_path is not None and backup_path.exists():
                _restore_database(backup_path, path)
            raise


def _existing_schema_version(path: Path) -> int:
    if not path.exists() or path.stat().st_size == 0:
        return 0
    connection = sqlite3.connect(path)
    try:
        table = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='stu_schema_versions'"
        ).fetchone()
        if table is None:
            return 0
        row = connection.execute("SELECT MAX(version) FROM stu_schema_versions").fetchone()
        return int(row[0] or 0)
    finally:
        connection.close()


def _backup_database(path: Path) -> Path:
    backup_dir = path.parent / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup_path = backup_dir / f"stu-before-v{SCHEMA_VERSION}-{timestamp}.sqlite3"
    source = sqlite3.connect(path)
    target = sqlite3.connect(backup_path)
    try:
        source.backup(target)
    finally:
        target.close()
        source.close()
    return backup_path


def _restore_database(backup_path: Path, target_path: Path) -> None:
    source = sqlite3.connect(backup_path)
    target = sqlite3.connect(target_path)
    try:
        source.backup(target)
    finally:
        target.close()
        source.close()


def _migrate_exam_schema_to_v4(path: Path) -> dict[str, object]:
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=OFF")
    detail: dict[str, object] = {"exam_rows": 0, "exam_table_rebuilt": False}
    try:
        connection.execute("BEGIN IMMEDIATE")
        exam_table = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='stu_exam_papers'"
        ).fetchone()
        if exam_table is not None:
            columns = {str(row["name"]): row for row in connection.execute("PRAGMA table_info(stu_exam_papers)")}
            exam_year_not_null = bool(columns["exam_year"]["notnull"]) if "exam_year" in columns else True
            needs_rebuild = exam_year_not_null or not {
                "name_status", "name_evidence", "year_status", "year_evidence"
            }.issubset(columns)
            if needs_rebuild:
                before_rows = connection.execute(
                    "SELECT exam_paper_id FROM stu_exam_papers ORDER BY exam_paper_id"
                ).fetchall()
                before_ids = [str(row["exam_paper_id"]) for row in before_rows]
                connection.execute(
                    """
                    CREATE TABLE stu_exam_papers_v4 (
                      exam_paper_id TEXT PRIMARY KEY,
                      textbook_id TEXT NOT NULL,
                      exam_name TEXT NOT NULL,
                      subject TEXT NOT NULL,
                      exam_year INTEGER,
                      region TEXT,
                      name_status TEXT NOT NULL DEFAULT 'filename',
                      name_evidence TEXT NOT NULL DEFAULT '',
                      year_status TEXT NOT NULL DEFAULT 'unknown',
                      year_evidence TEXT NOT NULL DEFAULT '',
                      source_path TEXT NOT NULL,
                      source_hash TEXT NOT NULL,
                      status TEXT NOT NULL DEFAULT 'queued',
                      total_score REAL,
                      created_at TEXT NOT NULL,
                      updated_at TEXT NOT NULL,
                      FOREIGN KEY (textbook_id) REFERENCES stu_textbooks(textbook_id),
                      UNIQUE (textbook_id, source_hash)
                    )
                    """
                )
                connection.execute(
                    """
                    INSERT INTO stu_exam_papers_v4(
                      exam_paper_id, textbook_id, exam_name, subject, exam_year, region,
                      name_status, name_evidence, year_status, year_evidence,
                      source_path, source_hash, status, total_score, created_at, updated_at
                    )
                    SELECT exam_paper_id, textbook_id, exam_name, subject, exam_year, region,
                      'legacy', 'migrated_from_v3',
                      CASE WHEN exam_year IS NULL THEN 'unknown' ELSE 'legacy' END,
                      CASE WHEN exam_year IS NULL THEN '' ELSE 'migrated_from_v3' END,
                      source_path, source_hash, status, total_score, created_at, updated_at
                    FROM stu_exam_papers
                    """
                )
                after_ids = [
                    str(row["exam_paper_id"])
                    for row in connection.execute(
                        "SELECT exam_paper_id FROM stu_exam_papers_v4 ORDER BY exam_paper_id"
                    )
                ]
                if before_ids != after_ids:
                    raise RuntimeError("Exam-paper primary-key verification failed during v4 migration")
                connection.execute("DROP TABLE stu_exam_papers")
                connection.execute("ALTER TABLE stu_exam_papers_v4 RENAME TO stu_exam_papers")
                detail["exam_rows"] = len(before_ids)
                detail["exam_table_rebuilt"] = True

        snapshot_table = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='stu_exam_weight_snapshots'"
        ).fetchone()
        if snapshot_table is not None:
            snapshot_columns = {
                str(row["name"]) for row in connection.execute("PRAGMA table_info(stu_exam_weight_snapshots)")
            }
            if "batch_id" not in snapshot_columns:
                connection.execute("ALTER TABLE stu_exam_weight_snapshots ADD COLUMN batch_id TEXT")
                detail["weight_batch_column_added"] = True
        connection.commit()
        return detail
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


@contextmanager
def transaction(db_path: str) -> Iterator[sqlite3.Connection]:
    with _WRITE_LOCK:
        connection = connect_database(db_path)
        try:
            connection.execute("BEGIN IMMEDIATE")
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
