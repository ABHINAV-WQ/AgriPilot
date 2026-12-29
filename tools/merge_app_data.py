"""Merge non-demo farm records from an older AgriPilot SQLite database."""

from __future__ import annotations

import argparse
import sqlite3
import sys
import uuid
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, Optional, Tuple


PARENT_TABLES = ("farmers", "lands")
SOIL_TABLE = "soil_tests"
RELATED_TABLES = (
    "recommendations",
    "fertilizer_recommendations",
    "disease_risk_predictions",
    "disease_image_predictions",
    "application_history",
    "cultivation_progress",
)


def _readonly_connection(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _table_info(conn: sqlite3.Connection, table: str) -> list[sqlite3.Row]:
    return conn.execute(f'PRAGMA table_info("{table}")').fetchall()


def _table_names(conn: sqlite3.Connection) -> set[str]:
    return {
        row[0]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        )
    }


def _backup_path(target: Path) -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    candidate = target.with_name(f"{target.stem}.before-merge-{stamp}{target.suffix}")
    sequence = 1
    while candidate.exists():
        candidate = target.with_name(
            f"{target.stem}.before-merge-{stamp}-{sequence}{target.suffix}"
        )
        sequence += 1
    return candidate


def _find_row(
    conn: sqlite3.Connection,
    table: str,
    data: Dict[str, Any],
    excluded: Iterable[str] = (),
) -> Optional[sqlite3.Row]:
    excluded_cols = set(excluded)
    columns = [column for column in data if column not in excluded_cols]
    if not columns:
        return None
    where = " AND ".join(f'"{column}" IS ?' for column in columns)
    values = [data[column] for column in columns]
    return conn.execute(
        f'SELECT * FROM "{table}" WHERE {where} LIMIT 1', values
    ).fetchone()


def _insert_record(
    target: sqlite3.Connection,
    table: str,
    data: Dict[str, Any],
    counters: Counter,
) -> Tuple[Optional[Any], bool]:
    info = _table_info(target, table)
    primary_keys = [row[1] for row in info if row[5]]
    auto_keys = [
        row[1] for row in info if row[5] and row[2].upper() == "INTEGER"
    ]
    insert_data = {key: value for key, value in data.items() if key not in auto_keys}

    existing = _find_row(target, table, insert_data)
    if existing:
        counters[f"{table}.duplicates"] += 1
        return existing[primary_keys[0]] if primary_keys else None, False

    columns = list(insert_data)
    placeholders = ", ".join("?" for _ in columns)
    quoted_columns = ", ".join(f'"{column}"' for column in columns)
    before = target.total_changes
    cursor = target.execute(
        f'INSERT OR IGNORE INTO "{table}" ({quoted_columns}) VALUES ({placeholders})',
        [insert_data[column] for column in columns],
    )
    if target.total_changes == before:
        counters[f"{table}.conflicts"] += 1
        return None, False
    counters[f"{table}.inserted"] += 1
    if auto_keys:
        return cursor.lastrowid, True
    return data[primary_keys[0]] if primary_keys else None, True


def _copy_parent(
    target: sqlite3.Connection,
    table: str,
    row: Dict[str, Any],
    key: str,
    prefix: str,
    counters: Counter,
) -> str:
    existing = target.execute(
        f'SELECT * FROM "{table}" WHERE "{key}" = ?', (row[key],)
    ).fetchone()
    if existing:
        if dict(existing) == row:
            counters[f"{table}.duplicates"] += 1
            return row[key]
        while True:
            new_key = f"{prefix}-IMPORT-{uuid.uuid4().hex[:8].upper()}"
            if not target.execute(
                f'SELECT 1 FROM "{table}" WHERE "{key}" = ?', (new_key,)
            ).fetchone():
                row[key] = new_key
                break
    _insert_record(target, table, row, counters)
    return row[key]


def merge_app_data(
    source_path: Path | str,
    target_path: Path | str,
    dry_run: bool = False,
) -> Dict[str, Any]:
    source_file = Path(source_path).resolve()
    target_file = Path(target_path).resolve()
    if source_file == target_file:
        raise ValueError("Source and target databases must be different files.")
    if not source_file.is_file() or not target_file.is_file():
        raise FileNotFoundError("Both source and target database files must exist.")

    source = _readonly_connection(source_file)
    target = sqlite3.connect(target_file)
    source.row_factory = sqlite3.Row
    target.row_factory = sqlite3.Row
    target.execute("PRAGMA foreign_keys = ON")
    counters: Counter = Counter()
    backup_file: Optional[Path] = None

    try:
        source_tables = _table_names(source)
        target_tables = _table_names(target)
        required_tables = set(PARENT_TABLES + (SOIL_TABLE,) + RELATED_TABLES + ("weather_records",))
        if not required_tables.issubset(source_tables & target_tables):
            raise ValueError("Source and target do not share the required AgriPilot data tables.")
        for table in required_tables:
            source_columns = [row[1] for row in _table_info(source, table)]
            target_columns = [row[1] for row in _table_info(target, table)]
            if source_columns != target_columns:
                raise ValueError(f"Database schema differs for table '{table}'.")

        if not dry_run:
            backup_file = _backup_path(target_file)
            with sqlite3.connect(backup_file) as backup:
                target.backup(backup)

        target.execute("BEGIN IMMEDIATE")
        farmer_map: Dict[str, str] = {}
        for source_row in source.execute("SELECT * FROM farmers WHERE is_demo = 0"):
            row = dict(source_row)
            farmer_map[row["farmer_id"]] = _copy_parent(
                target, "farmers", row, "farmer_id", "FRM", counters
            )

        land_map: Dict[str, str] = {}
        for source_row in source.execute(
            """SELECT * FROM lands
               WHERE is_demo = 0 AND farmer_id IN
                 (SELECT farmer_id FROM farmers WHERE is_demo = 0)"""
        ):
            row = dict(source_row)
            row["farmer_id"] = farmer_map[row["farmer_id"]]
            land_map[source_row["land_id"]] = _copy_parent(
                target, "lands", row, "land_id", "LND", counters
            )

        soil_test_map: Dict[int, int] = {}
        for source_row in source.execute(
            """SELECT * FROM soil_tests
               WHERE is_demo = 0 AND farmer_id IN
                 (SELECT farmer_id FROM farmers WHERE is_demo = 0)"""
        ):
            row = dict(source_row)
            old_land_id = row["land_id"]
            if row["farmer_id"] not in farmer_map or old_land_id not in land_map:
                counters["soil_tests.unlinked"] += 1
                continue
            row["farmer_id"] = farmer_map[row["farmer_id"]]
            row["land_id"] = land_map[old_land_id]
            new_id, _ = _insert_record(target, SOIL_TABLE, row, counters)
            if new_id is not None:
                soil_test_map[source_row["test_id"]] = new_id

        for table in RELATED_TABLES:
            for source_row in source.execute(f'SELECT * FROM "{table}"'):
                row = dict(source_row)
                if row.get("is_demo"):
                    continue
                source_farmer = row.get("farmer_id")
                if source_farmer is not None:
                    if source_farmer not in farmer_map:
                        continue
                    row["farmer_id"] = farmer_map[source_farmer]
                source_land = row.get("land_id")
                if source_land is not None:
                    if source_land not in land_map:
                        counters[f"{table}.unlinked"] += 1
                        continue
                    row["land_id"] = land_map[source_land]
                source_test = row.get("soil_test_id")
                if source_test is not None:
                    if source_test not in soil_test_map:
                        counters[f"{table}.unlinked"] += 1
                        continue
                    row["soil_test_id"] = soil_test_map[source_test]
                _insert_record(target, table, row, counters)

        for source_row in source.execute("SELECT * FROM weather_records"):
            row = dict(source_row)
            if row.get("provider_name") == "Demo Baseline":
                counters["weather_records.demo_skipped"] += 1
                continue
            _insert_record(target, "weather_records", row, counters)

        fk_errors = target.execute("PRAGMA foreign_key_check").fetchall()
        if fk_errors:
            raise sqlite3.IntegrityError("The merge would violate database foreign keys.")
        if dry_run:
            target.rollback()
        else:
            target.commit()
    except Exception:
        target.rollback()
        raise
    finally:
        source.close()
        target.close()

    return {
        "counts": dict(sorted(counters.items())),
        "backup_path": str(backup_file) if backup_file else None,
        "dry_run": dry_run,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Merge non-demo farmer data into the active AgriPilot database."
    )
    parser.add_argument("--source", required=True, type=Path, help="Older AgriPilot SQLite database")
    parser.add_argument("--target", required=True, type=Path, help="Active PWA/desktop SQLite database")
    parser.add_argument("--dry-run", action="store_true", help="Report changes without writing")
    args = parser.parse_args()
    try:
        result = merge_app_data(args.source, args.target, dry_run=args.dry_run)
    except (OSError, sqlite3.Error, ValueError) as exc:
        print(f"Database merge failed: {exc}", file=sys.stderr)
        return 1
    print("Dry run complete." if args.dry_run else "Database merge complete.")
    if result["backup_path"]:
        print(f"Backup: {result['backup_path']}")
    for table, count in result["counts"].items():
        print(f"{table}: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
