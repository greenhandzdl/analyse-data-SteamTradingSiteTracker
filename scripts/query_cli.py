#!/usr/bin/env python3
r"""
Interactive DuckDB query CLI for this project.

Features:
- Connects to `DB_OUTPUT/time.db` mapping DB (reads from .env or --db)
- Lists available snapshot DB files (from mapping table or filesystem)
- Attach snapshot DB files into the same connection so you can query snapshot tables (they expose a `records` table)
- Interactive REPL: run SQL or meta-commands (\list, \attach <file>, \attach_all, \tables, \schema, \help, \exit)
- Non-interactive mode: --exec "SQL" to run a single SQL and exit

Usage examples:
  uv run python3 scripts/query_cli.py            # interactive
  uv run python3 scripts/query_cli.py --list     # print mapping and exit
  uv run python3 scripts/query_cli.py --attach-all --exec "SELECT record_id,price FROM db_time_smoke_... .records LIMIT 5"

"""
from pathlib import Path
import os
import sys
import argparse
import duckdb
import re
from typing import Optional

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# load .env if present
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / '.env')
except Exception:
    pass


def _get_db_output(cli_db: Optional[str]) -> Path:
    if cli_db:
        return Path(cli_db)
    env_db = os.getenv('DB_OUTPUT')
    if not env_db:
        raise SystemExit('DB_OUTPUT must be set via --db or in .env')
    return Path(env_db)


def list_mappings(con) -> list:
    try:
        rows = con.execute('SELECT snapshot_table, snapshot_time FROM time ORDER BY snapshot_time').fetchall()
    except Exception:
        rows = []
    return rows


def snapshot_files_from_dir(db_dir: Path) -> list:
    if not db_dir.exists():
        return []
    return sorted([p for p in db_dir.glob('*.db') if p.name != 'time.db'])


def safe_alias_from_filename(fname: str) -> str:
    # produce a safe alias: prefix with db_ and keep alnum and underscores
    stem = Path(fname).stem
    alias = re.sub(r'[^0-9A-Za-z_]', '_', stem)
    if not alias:
        alias = 'db'
    return 'db_' + alias


def attach_snapshot(con, db_path: Path) -> str:
    alias = safe_alias_from_filename(db_path.name)
    try:
        con.execute(f"ATTACH '{str(db_path)}' AS {alias}")
    except Exception as e:
        raise RuntimeError(f'Failed to attach {db_path}: {e}')
    return alias


def attach_all_snapshots(con, db_dir: Path) -> dict:
    files = snapshot_files_from_dir(db_dir)
    mapping = {}
    for p in files:
        try:
            alias = attach_snapshot(con, p)
            mapping[p.name] = alias
        except Exception:
            # skip files that cannot be attached
            pass
    return mapping


def list_tables(con) -> list:
    try:
        rows = con.execute("SELECT table_schema, table_name FROM information_schema.tables ORDER BY table_schema, table_name").fetchall()
        return rows
    except Exception:
        return []


def show_schema(con, table: str) -> list:
    # allow schema.table or table; try PRAGMA table_info
    try:
        rows = con.execute(f"PRAGMA table_info('{table}')").fetchall()
        return rows
    except Exception:
        # try with schema.table quoting
        if '.' in table:
            schema, t = table.split('.', 1)
            try:
                rows = con.execute(f"PRAGMA table_info('{t}')").fetchall()
                return rows
            except Exception:
                return []
        return []


def run_sql(con, sql: str):
    try:
        cur = con.execute(sql)
        try:
            rows = cur.fetchall()
            cols = [d[0] for d in cur.description] if getattr(cur, 'description', None) else []
            return cols, rows
        except Exception:
            # statement executed but no fetchable rows (e.g., DDL)
            return [], []
    except Exception as e:
        raise RuntimeError(str(e))


def repl_loop(con, db_dir: Path, attached: dict):
    banner = "DuckDB CLI - meta commands: \\list, \\attach <file>, \\attach_all, \\tables, \\schema <table>, \\help, \\exit"
    print(banner)
    while True:
        try:
            line = input('duckdb> ').strip()
        except (EOFError, KeyboardInterrupt):
            print('\nExiting')
            break
        if not line:
            continue
        if line.startswith('\\'):
            parts = line[1:].split()
            cmd = parts[0]
            args = parts[1:]
            if cmd == 'help':
                print(banner)
            elif cmd == 'list':
                mappings = list_mappings(con)
                if not mappings:
                    print('No mapping rows found (time table empty or not present)')
                else:
                    for r in mappings[:100]:
                        print(' -', r)
            elif cmd == 'attach_all':
                mapping = attach_all_snapshots(con, db_dir)
                print('Attached files:', mapping)
                attached.update(mapping)
            elif cmd == 'attach':
                if not args:
                    print('Usage: \\attach <filename.db>')
                else:
                    fname = args[0]
                    p = db_dir / fname
                    if not p.exists():
                        print('File not found:', p)
                    else:
                        try:
                            alias = attach_snapshot(con, p)
                            attached[p.name] = alias
                            print('Attached', p.name, 'as', alias)
                        except Exception as e:
                            print('Attach failed:', e)
            elif cmd == 'tables':
                tabs = list_tables(con)
                for s, t in tabs:
                    print(f'{s}.{t}')
            elif cmd == 'schema':
                if not args:
                    print('Usage: \\schema <table>')
                else:
                    table = args[0]
                    cols = show_schema(con, table)
                    if not cols:
                        print('No schema info for', table)
                    else:
                        for c in cols:
                            print(c)
            elif cmd == 'files':
                files_info = list_files_info(con, db_dir)
                for info in files_info:
                    status = 'mapped' if info['mapped'] else 'unmapped'
                    print(f"{info['name']} ({status}) - tables: {len(info['tables'])}")
            elif cmd == 'inspect':
                if not args:
                    print('Usage: \\inspect <file> [table]')
                else:
                    filename = args[0]
                    table = args[1] if len(args) > 1 else 'records'
                    result = inspect_file(con, db_dir, filename, table)
                    if result['error']:
                        print('Error:', result['error'])
                    else:
                        print('Schema:')
                        for col in result['schema']:
                            print(col)
                        print('Sample rows:')
                        for row in result['sample_rows']:
                            print(row)
            elif cmd == 'exit':
                break
            else:
                print('Unknown meta command. \\help for help')
            continue
        # otherwise treat as SQL
        try:
            cols, rows = run_sql(con, line)
            if cols:
                print('\t'.join(cols))
            for r in rows:
                print(r)
        except Exception as e:
            print('SQL error:', e)


def _attach_temporary(con, db_path: Path) -> str:
    """Attach a DB file with a temporary alias and return the alias. Caller should detach when done."""
    alias = safe_alias_from_filename(db_path.name)
    # ensure alias uniqueness by prefixing tmp if needed
    tmp_alias = f"tmp_{alias}"
    try:
        con.execute(f"ATTACH '{str(db_path)}' AS {tmp_alias}")
    except Exception as e:
        raise RuntimeError(f"Failed to attach {db_path} as temporary alias: {e}")
    return tmp_alias


def _detach_alias(con, alias: str):
    try:
        con.execute(f"DETACH {alias}")
    except Exception:
        pass


def list_files_info(con, db_dir: Path) -> list:
    """Return list of dicts with info for each .db file: {name, mapped(bool), mapping_time, tables(list), attach_error}
    Uses mapping table from con (mapping DB) if available.
    """
    files = snapshot_files_from_dir(db_dir)
    mapped = {r[0]: r[1] for r in list_mappings(con)} if list_mappings(con) else {}
    out = []
    for p in files:
        info = {'name': p.name, 'mapped': p.name in mapped, 'mapping_time': mapped.get(p.name), 'tables': [], 'attach_error': None}
        tmp_alias = None
        try:
            tmp_alias = _attach_temporary(con, p)
            # Prefer using SHOW TABLES FROM <schema> which is reliable for attached databases
            try:
                rows = con.execute(f"SHOW TABLES FROM {tmp_alias}").fetchall()
                # rows are like [('table_name',), ...] or may include schema; normalize
                if rows:
                    names = []
                    for r in rows:
                        # r could be tuple with table name as first element
                        if isinstance(r, (list, tuple)) and len(r) > 0:
                            names.append(r[0])
                        else:
                            names.append(str(r))
                    info['tables'] = names
                else:
                    info['tables'] = []
            except Exception:
                # fallback: try information_schema with tmp_alias
                try:
                    rows = con.execute("SELECT table_schema, table_name FROM information_schema.tables WHERE table_schema = ? ORDER BY table_name", [tmp_alias]).fetchall()
                    if rows:
                        info['tables'] = [t[1] for t in rows]
                    else:
                        info['tables'] = []
                except Exception:
                    # final fallback: probe common table names directly by trying to select COUNT from <tmp_alias>.records
                    common = ['records', 'data', 'records_snapshot']
                    found = []
                    for tbl in common:
                        try:
                            cnt = con.execute(f"SELECT COUNT(*) FROM {tmp_alias}.{tbl}").fetchone()
                            if cnt and cnt[0] is not None:
                                found.append(tbl)
                                continue
                        except Exception:
                            pass
                        try:
                            cnt = con.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()
                            if cnt and cnt[0] is not None:
                                found.append(tbl)
                        except Exception:
                            pass
                    info['tables'] = found
        except Exception as e:
            info['attach_error'] = str(e)
        finally:
            # always try detach the tmp alias we created
            try:
                if tmp_alias:
                    _detach_alias(con, tmp_alias)
            except Exception:
                pass
        out.append(info)
    return out
