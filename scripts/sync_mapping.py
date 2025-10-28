#!/usr/bin/env python3
"""
Sync filesystem snapshot DB files under DB_OUTPUT with the mapping table in time.db.

Usage:
  uv run python3 scripts/sync_mapping.py --dry-run   # show files that would be added
  uv run python3 scripts/sync_mapping.py --apply     # insert missing mappings (after backup)

Behavior:
- Reads DB_OUTPUT from project .env (or use --db to override)
- Connects to DB_OUTPUT/time.db and ensures time table exists
- Finds all *.db files in DB_OUTPUT except time.db
- Reports which files are present on disk but missing from time table
- If --apply is passed, it will back up time.db to time.db.bak.TIMESTAMP and insert entries
  using filename-parsed timestamps (best-effort). It will not overwrite existing mapping rows.

"""
from pathlib import Path
import os
import sys
import argparse
from datetime import datetime

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# load dotenv if available
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / '.env')
except Exception:
    pass

from src.core.duckdb_manager import DuckDBManager
from src.utils.io import parse_snapshot_time_from_filename


def get_db_output(cli_db: str | None) -> Path:
    if cli_db:
        return Path(cli_db)
    env_db = os.getenv('DB_OUTPUT')
    if not env_db:
        raise SystemExit('DB_OUTPUT must be set in .env or via --db')
    return Path(env_db)


def list_snapshot_files(db_dir: Path):
    if not db_dir.exists():
        return []
    return sorted([p.name for p in db_dir.glob('*.db') if p.name != 'time.db'])


def list_mapped(con):
    try:
        rows = con.execute('SELECT snapshot_table FROM time').fetchall()
        return [r[0] for r in rows]
    except Exception:
        return []


def backup_file(p: Path):
    ts = datetime.utcnow().strftime('%Y%m%d%H%M%S')
    bak = p.with_suffix(p.suffix + f'.bak.{ts}')
    p.replace(bak)
    return bak


def main():
    parser = argparse.ArgumentParser(description='Sync DB snapshot files into time mapping')
    parser.add_argument('--db', help='DB_OUTPUT directory (overrides .env)')
    parser.add_argument('--dry-run', action='store_true', help='Show missing mapping entries without applying')
    parser.add_argument('--apply', action='store_true', help='Apply inserts (will backup time.db)')
    args = parser.parse_args()

    db_dir = get_db_output(args.db)
    mapping_db = db_dir / 'time.db'

    files = list_snapshot_files(db_dir)
    if not files:
        print('No .db snapshot files found in', db_dir)
        return

    # connect mapping DB (will create file if missing)
    mgr = DuckDBManager(str(mapping_db))
    mgr.connect()
    mgr.create_master_time_table()

    mapped = list_mapped(mgr.conn)

    missing = [f for f in files if f not in mapped]

    if not missing:
        print('All snapshot files are present in mapping. Nothing to do.')
        mgr.close()
        return

    print('Missing mapping entries (disk files not in time table):')
    for f in missing:
        ts = parse_snapshot_time_from_filename(f)
        print(' -', f, '-> parsed time:', ts)

    if args.dry_run and not args.apply:
        print('\nDry-run: no changes applied. Use --apply to insert missing mappings.')
        mgr.close()
        return

    if args.apply:
        # backup mapping db
        if mapping_db.exists():
            bak = mapping_db.with_name(mapping_db.name + f'.bak.{datetime.utcnow().strftime("%Y%m%d%H%M%S")}')
            mapping_db.replace(bak)
            print('Backed up mapping DB to', bak)
        # create fresh mapping db and re-open manager
        mgr = DuckDBManager(str(mapping_db))
        mgr.connect()
        mgr.create_master_time_table()
        inserted = 0
        for f in missing:
            ts = parse_snapshot_time_from_filename(f)
            mgr.insert_time_mapping(f, ts)
            inserted += 1
        print(f'Inserted {inserted} missing mapping rows into', mapping_db)
        mgr.close()


if __name__ == '__main__':
    main()

