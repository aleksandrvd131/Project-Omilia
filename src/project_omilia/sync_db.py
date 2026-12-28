"""Синхронизация таблиц датасета из встроенной omilia.db в OMILIA_DB_PATH.

Сохраняет пользователей, сессии и прогресс (users, sessions, learned_gestures, user_reviews).
"""

import shutil
import sqlite3
from pathlib import Path

from project_omilia.core.config import BASE_DIR, DB_PATH

DATASET_TABLES = (
    "gestures",
    "static_gesture_samples",
    "dynamic_gesture_samples",
    "dynamic_training_clips",
    "gesture_data_migrations",
)


def sync_seed_db(target_path: Path, seed_path: Path) -> None:
    if not seed_path.exists() or target_path.resolve() == seed_path.resolve():
        return

    target_path.parent.mkdir(parents=True, exist_ok=True)
    if not target_path.exists():
        shutil.copy2(seed_path, target_path)
        return

    with sqlite3.connect(target_path) as conn, sqlite3.connect(seed_path) as seed_conn:
        target_tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        seed_tables = {
            row[0] for row in seed_conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }

        conn.execute("BEGIN")
        for table in DATASET_TABLES:
            if table not in seed_tables:
                continue
            create_sql = seed_conn.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (table,)
            ).fetchone()[0]
            if table not in target_tables:
                conn.execute(create_sql)
            else:
                conn.execute(f'DELETE FROM "{table}"')
            cols = [row[1] for row in seed_conn.execute(f'PRAGMA table_info("{table}")').fetchall()]
            target_cols = {row[1] for row in conn.execute(f'PRAGMA table_info("{table}")').fetchall()}
            if set(cols) != target_cols:
                conn.execute(f'DROP TABLE "{table}"')
                conn.execute(create_sql)
            col_list = ", ".join(f'"{c}"' for c in cols)
            placeholders = ", ".join("?" for _ in cols)
            rows = seed_conn.execute(f'SELECT {col_list} FROM "{table}"').fetchall()
            if rows:
                conn.executemany(f'INSERT INTO "{table}" ({col_list}) VALUES ({placeholders})', rows)
        conn.commit()


if __name__ == "__main__":
    sync_seed_db(DB_PATH, BASE_DIR / "omilia.db")
