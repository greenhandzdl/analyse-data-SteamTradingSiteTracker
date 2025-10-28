#!/usr/bin/env python3
"""
模拟插入并查询表结构的脚本（单一入口）

作用：在临时目录创建一个小的 snapshot DuckDB（3 条模拟记录），
将其原子移动到 `DB_OUTPUT`，并在 `DB_OUTPUT/time.db` 写入映射，然后打印 mapping 和示例 DB 的表结构与样例行。

用法：
    uv run python3 scripts/smoke_db.py

注意：脚本依赖 `.env` 中的配置变量（必须存在）：
  - DB_OUTPUT
  - TMP_DIR

本脚本设计为安全的 smoke test：若目标 snapshot DB 已存在则跳过创建。
"""
from pathlib import Path
import os
import json
from datetime import datetime
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# 延迟导入 dotenv（若可用则加载 .env）
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / '.env')
except Exception:
    pass

from src.core.duckdb_manager import DuckDBManager


def _get_required_env(k: str) -> str:
    v = os.getenv(k)
    if not v:
        raise SystemExit(f"Missing required environment variable '{k}' in .env")
    return v


def create_sample_snapshot(tmp_path: Path, table_name: str = 'records') -> int:
    """在 tmp_path 创建 DuckDB（文件路径），并在其中建立表并插入少量模拟数据。返回插入条数。"""
    mgr = DuckDBManager(str(tmp_path))
    mgr.connect()
    mgr.create_snapshot_table(table_name)
    rows = []
    sample_objs = [
        {"id": "r1", "price": 1.23, "name": "Sample Item A"},
        {"id": "r2", "price": 4.56, "name": "Sample Item B"},
        {"id": "r3", "price": 7.89, "name": "Sample Item C"}
    ]
    for o in sample_objs:
        rows.append((str(o.get('id')), json.dumps(o, ensure_ascii=False), float(o.get('price') or 0.0), o.get('name')))
    mgr.insert_into_snapshot(table_name, rows)
    mgr.close()
    return len(rows)


def main():
    # Read environment and print relevant parameters
    db_output = Path(os.getenv('DB_OUTPUT') or '')
    tmp_dir = Path(os.getenv('TMP_DIR') or '')
    sample_record_id = os.getenv('SAMPLE_RECORD_ID', 'r2')
    internal_batch = os.getenv('INTERNAL_BATCH', '1000')
    max_workers = os.getenv('MAX_WORKERS', 'N/A')

    print('Smoke test parameters:')
    print('  DB_OUTPUT =', db_output)
    print('  TMP_DIR =', tmp_dir)
    print('  INTERNAL_BATCH =', internal_batch)
    print('  MAX_WORKERS =', max_workers)
    print('  SAMPLE_RECORD_ID =', sample_record_id)

    if not db_output or not tmp_dir:
        raise SystemExit('DB_OUTPUT and TMP_DIR must be set in .env')

    db_output.mkdir(parents=True, exist_ok=True)
    tmp_dir.mkdir(parents=True, exist_ok=True)

    mapping_db = db_output / 'time.db'

    # sample final snapshot db name and tmp path
    timestamp = datetime.utcnow().isoformat(timespec='seconds')
    digits = ''.join(ch for ch in timestamp.replace('-', '').replace(':', '').replace('T', '') if ch.isdigit()) or 'smoke'
    final_name = f"time_smoke_{digits}.db"
    final_path = db_output / final_name
    tmp_path = tmp_dir / (final_name + '.tmp')

    if final_path.exists():
        print('Sample snapshot DB already exists, skipping creation:', final_path)
    else:
        # ensure no leftover tmp
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except Exception:
                pass
        print('Creating temporary snapshot DB at', tmp_path)
        inserted = create_sample_snapshot(tmp_path, table_name='records')
        print(f'Inserted {inserted} rows into temp DB')
        # move to final location atomically
        try:
            os.replace(str(tmp_path), str(final_path))
            print('Moved temp DB ->', final_path)
        except Exception as e:
            print('Failed to move temp DB to final location:', e)
            if tmp_path.exists():
                try:
                    tmp_path.unlink()
                except Exception:
                    pass
            raise

    # ensure mapping DB exists and insert mapping
    mapping_mgr = DuckDBManager(str(mapping_db))

    # try to connect with retries to handle DuckDB locking conflicts
    def _connect_with_retry(mgr: DuckDBManager, attempts: int = 6, delay: float = 0.5):
        last_exc = None
        for i in range(attempts):
            try:
                mgr.connect()
                return
            except Exception as e:
                last_exc = e
                # if last attempt, break
                if i == attempts - 1:
                    break
                print(f"DuckDB mapping DB busy, retrying in {delay} seconds... ({i+1}/{attempts})")
                time.sleep(delay)
        # if we get here, raise a helpful error
        raise SystemExit(f"Failed to open mapping DB '{mgr.path}': {last_exc}\nIf another process is using the DB, close it or increase retry attempts.")

    _connect_with_retry(mapping_mgr)
    mapping_mgr.create_master_time_table()
    mapping_mgr.insert_time_mapping(final_path.name, timestamp)

    # print mapping (first 20)
    con = mapping_mgr.conn
    try:
        rows = con.execute('SELECT snapshot_table, snapshot_time FROM time ORDER BY snapshot_time').fetchmany(20)
    except Exception as e:
        print('Failed to read mapping table:', e)
        mapping_mgr.close()
        raise

    print('\nMappings (first 20):')
    for r in rows:
        print(' -', r)

    # open the sample DB and print schema/count/sample and specific record
    import duckdb
    sample_db_path = final_path
    print('\nOpening sample DB:', sample_db_path)
    c = duckdb.connect(str(sample_db_path))
    try:
        cols = c.execute("PRAGMA table_info('records')").fetchall()
        print('records schema:', cols)
        cnt = c.execute('SELECT COUNT(*) FROM records').fetchone()
        print('records count:', cnt)
        sample_rows = c.execute('SELECT record_id, price, item_name FROM records LIMIT 5').fetchall()
        print('sample rows (first up to 5):', sample_rows)

        # print the specific sample record by record_id
        try:
            specific = c.execute("SELECT record_id, data, price, item_name FROM records WHERE record_id = ? LIMIT 1", [sample_record_id]).fetchall()
            if specific:
                print(f"\nSpecific record with record_id={sample_record_id}:")
                print(specific[0])
            else:
                print(f"\nSpecific record with record_id={sample_record_id} not found in records table.")
        except Exception as e:
            print('Error querying specific record:', e)

    except Exception as e:
        print('Error querying sample DB:', e)
    finally:
        c.close()

    mapping_mgr.close()
    print('\nSmoke test complete. Created snapshot DB:', final_path)


if __name__ == '__main__':
    main()
