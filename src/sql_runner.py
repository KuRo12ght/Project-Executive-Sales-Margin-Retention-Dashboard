"""Utility to parse and run named queries from sql/03_executive_queries.sql against SQLite DW."""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = ROOT_DIR / "data" / "warehouse" / "kopinusa_dw.sqlite"
QUERIES_PATH = ROOT_DIR / "sql" / "03_executive_queries.sql"


def load_named_queries(path: Path = QUERIES_PATH) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    pattern = re.compile(r"^--\s*@query:\s*(\S+)\s*$", re.MULTILINE)
    matches = list(pattern.finditer(text))
    queries: dict[str, str] = {}
    for i, m in enumerate(matches):
        name = m.group(1)
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        sql_block = text[start:end].strip()
        queries[name] = sql_block
    return queries


def execute_query(name: str, db_path: Path = DB_PATH) -> list[dict[str, Any]]:
    queries = load_named_queries()
    if name not in queries:
        raise KeyError(f"Query '{name}' not found. Available: {list(queries.keys())}")
    conn = sqlite3.connect(db_path)
    try:
        cur = conn.execute(queries[name])
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]
    finally:
        conn.close()


def run_all_queries(db_path: Path = DB_PATH) -> dict[str, list[dict[str, Any]]]:
    queries = load_named_queries()
    conn = sqlite3.connect(db_path)
    results: dict[str, list[dict[str, Any]]] = {}
    try:
        for name, sql in queries.items():
            cur = conn.execute(sql)
            cols = [d[0] for d in cur.description]
            results[name] = [dict(zip(cols, row)) for row in cur.fetchall()]
    finally:
        conn.close()
    return results


if __name__ == "__main__":
    all_res = run_all_queries()
    print(json.dumps({k: {"rows": len(v), "sample": v[:3]} for k, v in all_res.items()}, indent=2))
