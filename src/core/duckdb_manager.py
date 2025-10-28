from pathlib import Path
import duckdb
from typing import List, Tuple


class DuckDBManager:
    def __init__(self, path: str):
        self.path = Path(path)
        self.conn = None

    def connect(self):
        # connect (creates file if given path)
        self.conn = duckdb.connect(str(self.path))

    def create_master_time_table(self):
        # Simpler schema: avoid identity/constraints which may not be supported in all duckdb builds
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS time (
                snapshot_table VARCHAR,
                snapshot_time VARCHAR
            )
            """
        )
        # try to create index if supported
        try:
            self.conn.execute("CREATE INDEX IF NOT EXISTS idx_time_snapshot_table ON time(snapshot_table)")
        except Exception:
            pass

    def snapshot_table_exists(self, table_name: str) -> bool:
        res = self.conn.execute("SELECT COUNT(*) FROM information_schema.tables WHERE table_name = ?", [table_name]).fetchone()
        return res[0] > 0

    def create_snapshot_table(self, table_name: str):
        # Simpler snapshot table without id column to avoid identity/PK constraints
        self.conn.execute(
            f"CREATE TABLE IF NOT EXISTS {table_name} (record_id VARCHAR, data VARCHAR, price DOUBLE, item_name VARCHAR)"
        )

    def create_temp_snapshot_table(self, temp_table_name: str):
        # Create a temporary table (regular table with temp prefix) to allow atomic rename after successful load
        # Schema must match final snapshot tables
        self.conn.execute(
            f"CREATE TABLE IF NOT EXISTS {temp_table_name} (record_id VARCHAR, data VARCHAR, price DOUBLE, item_name VARCHAR)"
        )

    def drop_table_if_exists(self, table_name: str):
        try:
            self.conn.execute(f"DROP TABLE IF EXISTS {table_name}")
        except Exception:
            pass

    def rename_table(self, old_name: str, new_name: str):
        # Rename table after load to make import atomic for a snapshot
        # If new_name exists, drop it first to replace
        try:
            self.conn.execute(f"DROP TABLE IF EXISTS {new_name}")
        except Exception:
            pass
        self.conn.execute(f"ALTER TABLE {old_name} RENAME TO {new_name}")

    def insert_into_snapshot(self, table_name: str, rows: List[Tuple[str, str, float, str]]):
        if not rows:
            return
        self.conn.executemany(f"INSERT INTO {table_name} (record_id, data, price, item_name) VALUES (?, ?, ?, ?)", rows)

    def insert_time_mapping(self, table_name: str, snapshot_time: str):
        res = self.conn.execute("SELECT COUNT(*) FROM time WHERE snapshot_table = ?", [table_name]).fetchone()
        if res[0] == 0:
            self.conn.execute("INSERT INTO time (snapshot_table, snapshot_time) VALUES (?, ?)", [table_name, snapshot_time])

    def create_union_view(self, view_name: str = 'time_all'):
        # Build either a view (if snapshot count is small) or a physical table populated from snapshots
        rows = self.conn.execute("SELECT snapshot_table FROM time").fetchall()
        tables = [t[0] for t in rows]
        if not tables:
            return

        # threshold to avoid huge UNION expressions which can exceed parser limits
        VIEW_THRESHOLD = 200
        if len(tables) <= VIEW_THRESHOLD:
            parts = [f"SELECT record_id, data, price, item_name, '{table}' AS snapshot_table FROM {table}" for table in tables]
            sql = f"CREATE OR REPLACE VIEW {view_name} AS " + " UNION ALL ".join(parts)
            self.conn.execute(sql)
            return

        # For large number of tables, create/replace a physical aggregated table to avoid parser limits
        # Drop existing aggregated table if present
        try:
            self.conn.execute(f"DROP TABLE IF EXISTS {view_name}")
        except Exception:
            pass

        # Create empty table with correct schema
        first_table = tables[0]
        self.conn.execute(f"CREATE TABLE {view_name} AS SELECT record_id, data, price, item_name, '{first_table}' AS snapshot_table FROM {first_table} WHERE 1=0")

        # Insert from each snapshot table in batches
        for table in tables:
            self.conn.execute(f"INSERT INTO {view_name} SELECT record_id, data, price, item_name, '{table}' AS snapshot_table FROM {table}")

    def close(self):
        if self.conn:
            self.conn.close()
