#!/usr/bin/env python3
"""
Diagnostic script for mapping vs snapshot DB files.

Runs a set of checks:
- Reads DB_OUTPUT from project .env (fallback ./db)
- Lists files in DB_OUTPUT
- Prints time table rows from time.db (if present)
- For each snapshot .db file: prints size, attempts to open with duckdb, runs PRAGMA table_info('records') and SELECT COUNT(*) FROM records
- Prints any errors encountered

Run with:
  uv run python3 scripts/diagnose_mapping.py
"""
from pathlib import Path
import os
import sys
import traceback

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# load .env
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / '.env')
except Exception:
    pass

import duckdb


def main():
    db_output = os.getenv('DB_OUTPUT') or './db'
    db_dir = Path(db_output)
    print('Project root:', ROOT)
    print('DB_OUTPUT:', db_output)
    print('DB dir exists:', db_dir.exists())
    if db_dir.exists():
        files = sorted([p for p in db_dir.glob('*.db')])
        print(f'Found {len(files)} .db files (first 200):')
        for p in files[:200]:
            try:
                stat = p.stat()
                print(' -', p.name, 'size=', stat.st_size)
            except Exception as e:
                print(' -', p.name, 'stat_error=', e)
    else:
        print('DB directory does not exist or is not accessible:', db_dir)
        return

    mapping_db = db_dir / 'time.db'
    print('\nMapping DB path:', mapping_db)
    if mapping_db.exists():
        print('Mapping DB exists: True')
        try:
            mconn = duckdb.connect(str(mapping_db))
            try:
                rows = mconn.execute("SELECT snapshot_table, snapshot_time FROM time ORDER BY snapshot_time LIMIT 200").fetchall()
                print('time table rows (up to 200):')
                for r in rows:
                    print('  -', r)
            except Exception as e:
                print('Failed to read time table:', e)
            try:
                cnt = mconn.execute('SELECT COUNT(*) FROM time').fetchone()
                print('time table count:', cnt)
            except Exception as e:
                print('Failed to count time table:', e)
            mconn.close()
        except Exception as e:
            print('Failed to open mapping DB with duckdb:', e)
            traceback.print_exc()
    else:
        print('Mapping DB does not exist')

    print('\nInspecting each snapshot .db file:')
    for p in files:
        print('\n--', p.name)
        try:
            stat = p.stat()
            print(' size:', stat.st_size)
        except Exception as e:
            print(' stat error:', e)
        # try to open with duckdb
        try:
            conn = duckdb.connect(str(p))
        except Exception as e:
            print('  duckdb.open error:', e)
            traceback.print_exc()
            continue
        # try PRAGMA table_info('records')
        try:
            schema = conn.execute("PRAGMA table_info('records')").fetchall()
            print('  PRAGMA table_info(records):', schema)
        except Exception as e:
            print('  PRAGMA table_info(records) error:', e)
        # try select count
        try:
            cnt = conn.execute('SELECT COUNT(*) FROM records').fetchone()
            print('  records count:', cnt)
        except Exception as e:
            print('  COUNT(*) FROM records error:', e)
        try:
            sample = conn.execute('SELECT record_id, price, item_name FROM records LIMIT 5').fetchall()
            print('  sample rows (up to 5):', sample)
        except Exception as e:
            print('  sample select error:', e)
        conn.close()


if __name__ == '__main__':
    main()

