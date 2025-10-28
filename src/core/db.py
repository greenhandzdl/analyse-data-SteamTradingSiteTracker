from pathlib import Path
import sqlite3
from typing import List, Tuple


class DBManager:
    def __init__(self, path: str):
        self.path = Path(path)
        self.conn = None

    def connect(self):
        self.conn = sqlite3.connect(str(self.path))

    def configure_pragmas(self):
        cur = self.conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL;")
        cur.execute("PRAGMA synchronous=NORMAL;")
        cur.execute("PRAGMA cache_size=20000;")
        cur.execute("PRAGMA temp_store=MEMORY;")
        cur.close()

    def create_master_time_table(self):
        cur = self.conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS time (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                snapshot_table TEXT NOT NULL UNIQUE,
                snapshot_time TEXT NOT NULL
            )
            """
        )
        self.conn.commit()
        cur.close()

    def snapshot_table_exists(self, table_name: str) -> bool:
        cur = self.conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table_name,))
        exists = cur.fetchone() is not None
        cur.close()
        return exists

    def create_snapshot_table(self, table_name: str):
        cur = self.conn.cursor()
        cur.execute(
            f"""
            CREATE TABLE IF NOT EXISTS {table_name} (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                record_id TEXT,
                data TEXT NOT NULL,
                price REAL,
                item_name TEXT
            )
            """
        )
        self.conn.commit()
        cur.close()

    def insert_into_snapshot(self, table_name: str, rows: List[Tuple[str, str, float, str]]):
        cur = self.conn.cursor()
        cur.executemany(f"INSERT INTO {table_name} (record_id, data, price, item_name) VALUES (?,?,?,?)", rows)
        self.conn.commit()
        cur.close()

    def insert_time_mapping(self, table_name: str, snapshot_time: str):
        cur = self.conn.cursor()
        cur.execute("INSERT OR IGNORE INTO time (snapshot_table, snapshot_time) VALUES (?,?)", (table_name, snapshot_time))
        self.conn.commit()
        cur.close()

    def create_indexes_for_all_snapshots(self):
        cur = self.conn.cursor()
        cur.execute("SELECT snapshot_table FROM time")
        rows = cur.fetchall()
        for (table,) in rows:
            # create indexes per snapshot table to speed per-snapshot queries
            cur.execute(f"CREATE INDEX IF NOT EXISTS idx_{table}_record_id ON {table}(record_id);")
            cur.execute(f"CREATE INDEX IF NOT EXISTS idx_{table}_price ON {table}(price);")
        self.conn.commit()
        cur.close()

    def create_union_view(self, view_name: str = 'time_all'):
        """Drop and recreate a UNION ALL view that combines all snapshot tables recorded in `time`.
        The view will include all columns from snapshot tables plus a column `snapshot_table` identifying the origin table.
        """
        cur = self.conn.cursor()
        cur.execute("SELECT snapshot_table FROM time")
        rows = cur.fetchall()
        if not rows:
            cur.close()
            return
        # build union parts
        parts = []
        for (table,) in rows:
            parts.append(f"SELECT id, record_id, data, price, item_name, '{table}' AS snapshot_table FROM {table}")
        sql = "DROP VIEW IF EXISTS " + view_name
        cur.execute(sql)
        sql = f"CREATE VIEW {view_name} AS " + " UNION ALL ".join(parts)
        cur.execute(sql)
        self.conn.commit()
        cur.close()

    def close(self):
        if self.conn:
            self.conn.close()
