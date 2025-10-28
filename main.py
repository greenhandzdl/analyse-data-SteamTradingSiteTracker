#!/usr/bin/env python3
"""
main.py

导入: 将 `crawl-SteamTradingSiteTracker/output/` 下的 JSON 快照导入为每个独立的 DuckDB 文件，
在 `DB_OUTPUT` 目录中建立 `time.db` 作为映射（snapshot 文件名 -> time），并在每个 snapshot DB 中创建表 `records`。

用法:
    python3 main.py

"""
from pathlib import Path
import os
import json
from typing import Dict
from src.utils.io import iter_json_records, parse_snapshot_time_from_filename, extract_common_fields
from src.core.duckdb_manager import DuckDBManager
from concurrent.futures import ThreadPoolExecutor, as_completed
from functools import partial
import duckdb

ROOT = Path(__file__).resolve().parent


def _get_required_env(key: str) -> str:
    val = os.getenv(key)
    if val is None or val == '':
        raise SystemExit(f"Missing required environment variable '{key}' in .env")
    return val


def load_config() -> Dict[str, str]:
    # try to load .env if python-dotenv is available; otherwise rely on environment
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / '.env')
    except Exception:
        pass

    cfg: Dict[str, str] = {}
    cfg['OUTPUT_DIR'] = _get_required_env('OUTPUT_DIR')
    cfg['DB_OUTPUT'] = _get_required_env('DB_OUTPUT')
    try:
        cfg['MAX_WORKERS'] = str(int(_get_required_env('MAX_WORKERS')))
    except Exception:
        raise SystemExit("Environment variable 'MAX_WORKERS' must be an integer in .env")
    cfg['CREATE_VIEW'] = _get_required_env('CREATE_VIEW')
    cfg['TMP_DIR'] = _get_required_env('TMP_DIR')
    cfg['CLEAN_TMP_ON_START'] = _get_required_env('CLEAN_TMP_ON_START')
    # optional but recommended: INTERNAL_BATCH
    try:
        cfg['INTERNAL_BATCH'] = str(int(os.getenv('INTERNAL_BATCH') or '1000'))
    except Exception:
        raise SystemExit("Environment variable 'INTERNAL_BATCH' must be an integer if set in .env")
    return cfg


# --- setup / utils


def setup_dirs(db_output: Path, tmp_dir: Path):
    db_output.mkdir(parents=True, exist_ok=True)
    tmp_dir.mkdir(parents=True, exist_ok=True)


def cleanup_tmp_on_start(tmp_dir: Path):
    # remove any leftover temp files (we treat any file inside tmp_dir as leftover)
    print('CLEAN_TMP_ON_START enabled: removing leftover tmp files from', tmp_dir)
    for p in tmp_dir.iterdir():
        try:
            if p.is_file():
                print('Removing', p)
                p.unlink()
            elif p.is_dir():
                # skip directories for safety
                pass
        except Exception:
            pass


# --- worker


def _import_file_worker(file_path: Path, tmp_db_path: Path, internal_batch: int) -> int:
    """Worker: writes the file into tmp_db_path as records table, returns inserted count."""
    mgr = DuckDBManager(str(tmp_db_path))
    mgr.connect()
    mgr.create_snapshot_table('records')
    inserted = 0
    batch = []
    try:
        for obj in iter_json_records(file_path):
            record_id, price, item_name = extract_common_fields(obj)
            data_text = json.dumps(obj, ensure_ascii=False)
            batch.append((record_id, data_text, price, item_name))
            if len(batch) >= internal_batch:
                mgr.insert_into_snapshot('records', batch)
                inserted += len(batch)
                batch = []
        if batch:
            mgr.insert_into_snapshot('records', batch)
            inserted += len(batch)
    finally:
        mgr.close()
    return inserted


# --- main flow


def process_snapshots(output_dir: Path, db_dir: Path, tmp_dir: Path, max_workers: int, create_view: bool, clean_tmp_on_start: bool, internal_batch: int):
    print("Starting concurrent per-snapshot DuckDB import into:", db_dir)

    mapping_db = db_dir / 'time.db'
    mapping_mgr = DuckDBManager(str(mapping_db))
    mapping_mgr.connect()
    mapping_mgr.create_master_time_table()

    # --- new: safe sync existing snapshot DB files into mapping if they contain records
    try:
        mapped_rows = mapping_mgr.conn.execute("SELECT snapshot_table FROM time").fetchall()
        mapped_names = {r[0] for r in mapped_rows}
    except Exception:
        mapped_names = set()

    # scan db_dir for .db files (exclude time.db)
    try:
        for p in db_dir.glob('*.db'):
            if p.name == 'time.db':
                continue
            if p.name in mapped_names:
                continue
            # try to inspect the snapshot DB: does it have a records table with rows?
            try:
                with duckdb.connect(str(p)) as sconn:
                    # check if records table exists
                    try:
                        schema = sconn.execute("PRAGMA table_info('records')").fetchall()
                    except Exception:
                        schema = []
                    if schema:
                        # try count
                        try:
                            cnt = sconn.execute('SELECT COUNT(*) FROM records').fetchone()
                            count_val = cnt[0] if cnt and len(cnt) > 0 else 0
                        except Exception:
                            count_val = 0
                        if count_val and int(count_val) > 0:
                            # parse time from filename and insert mapping
                            parsed = parse_snapshot_time_from_filename(p.name)
                            mapping_mgr.insert_time_mapping(p.name, parsed)
                            print(f"Synced mapping for existing DB: {p.name} -> {parsed} (rows={count_val})")
                    # otherwise skip
            except Exception:
                # skip files that cannot be opened or inspected
                pass
    except Exception:
        pass

    files = sorted(output_dir.glob('*.json'))
    if not files:
        print(f"No JSON files found in {output_dir}")
        mapping_mgr.close()
        return

    if clean_tmp_on_start:
        cleanup_tmp_on_start(tmp_dir)

    total_inserted = 0

    futures: Dict = {}
    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        for f in files:
            snapshot_iso = parse_snapshot_time_from_filename(f.name)
            digits = ''.join(ch for ch in snapshot_iso.replace('-', '').replace('T', '').replace(':', '') if ch.isdigit())
            if not digits:
                digits = f.stem
            final_db_name = f"time_{digits}.db"
            final_db_path = db_dir / final_db_name
            tmp_db_path = tmp_dir / (final_db_name + '.tmp')

            if final_db_path.exists():
                print(f"Snapshot DB {final_db_name} already exists, skipping: {f.name}")
                continue

            # ensure tmp not present
            try:
                if tmp_db_path.exists():
                    tmp_db_path.unlink()
            except Exception:
                pass

            worker = partial(_import_file_worker, internal_batch=internal_batch)
            futures[ex.submit(worker, f, tmp_db_path)] = (f, snapshot_iso, final_db_path, tmp_db_path)

        try:
            for fut in as_completed(futures):
                f, snapshot_iso, final_db_path, tmp_db_path = futures[fut]
                try:
                    inserted = fut.result()
                except Exception as e:
                    print('Worker failed for', f.name, e)
                    try:
                        if tmp_db_path.exists():
                            tmp_db_path.unlink()
                    except Exception:
                        pass
                    continue

                # rename tmp db to final atomically and record mapping. If rename fails, cleanup.
                try:
                    os.replace(str(tmp_db_path), str(final_db_path))
                    mapping_mgr.insert_time_mapping(final_db_path.name, snapshot_iso)
                    total_inserted += inserted
                    print(f"Imported {f.name} -> {final_db_path.name} ({inserted} rows)")
                except Exception as e:
                    print('Failed to finalize', final_db_path, e)
                    try:
                        if tmp_db_path.exists():
                            tmp_db_path.unlink()
                    except Exception:
                        pass
        except KeyboardInterrupt:
            print('Interrupted by user; worker threads may be running. Temp files may remain.')
            raise
        finally:
            mapping_mgr.close()

    print('Done. Total rows inserted (approx):', total_inserted)


def main():
    cfg = load_config()
    output_dir = Path(cfg['OUTPUT_DIR'])
    db_dir = Path(cfg['DB_OUTPUT'])
    tmp_dir = Path(cfg['TMP_DIR'])
    max_workers = int(cfg['MAX_WORKERS'])
    create_view = cfg['CREATE_VIEW'].lower() in ('1', 'true', 'yes')
    clean_tmp_on_start = cfg['CLEAN_TMP_ON_START'].lower() in ('1', 'true', 'yes')
    internal_batch = int(cfg['INTERNAL_BATCH'])

    setup_dirs(db_dir, tmp_dir)
    process_snapshots(output_dir, db_dir, tmp_dir, max_workers, create_view, clean_tmp_on_start, internal_batch)


if __name__ == '__main__':
    main()
