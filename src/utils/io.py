from pathlib import Path
import json
from datetime import datetime
from typing import Iterator, Tuple, Optional, Any, Sequence


def parse_snapshot_time_from_filename(fname: str) -> str:
    """Parse filenames like 2024-02-13-00-15.json -> ISO string 2024-02-13T00:15:00
    If parsing fails, return the stem as fallback.
    """
    stem = Path(fname).stem
    try:
        dt = datetime.strptime(stem, "%Y-%m-%d-%H-%M")
        return dt.isoformat(timespec='seconds')
    except Exception:
        return stem


def iter_json_records(path: Path) -> Iterator[dict]:
    """Stream JSON records from a file in one of common formats:
    - JSON array: [ {...}, {...}, ... ]  -> uses ijson if available (streaming)
    - NDJSON / line-delimited JSON: one JSON object per line -> parse per line
    - single JSON object -> yield that single object

    The function tries to be memory-friendly for large files by using ijson when possible.
    """
    # quick existence/size check
    if not path.exists():
        return
    try:
        with path.open('r', encoding='utf-8') as f:
            # read small prefix to detect format
            prefix = f.read(4096)
            if not prefix:
                return
            # find first non-whitespace character
            import re
            m = re.search(r'\S', prefix)
            first_char = prefix[m.start()] if m else None
            f.seek(0)

            # Case 1: JSON array -> try to stream with ijson
            if first_char == '[':
                try:
                    import ijson
                    for obj in ijson.items(f, 'item'):
                        yield obj
                    return
                except Exception:
                    # fallback: try to load incrementally by reading chunks into buffer
                    try:
                        # last resort: load whole array (may be large)
                        arr = json.load(f)
                        if isinstance(arr, list):
                            for obj in arr:
                                yield obj
                        return
                    except Exception:
                        return

            # Case 2: file starts with '{' or other -> could be NDJSON or single object
            if first_char == '{':
                # attempt per-line NDJSON parsing first
                f.seek(0)
                any_line_parsed = False
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        yield json.loads(line)
                        any_line_parsed = True
                        continue
                    except Exception:
                        # not a single-line JSON object; break to try full-load
                        any_line_parsed = False
                        break
                if any_line_parsed:
                    return
                # fallback: try to parse whole file as single JSON object
                f.seek(0)
                try:
                    obj = json.load(f)
                    yield obj
                except Exception:
                    return

            # Other starting char -> try NDJSON per-line parsing
            f.seek(0)
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    yield json.loads(line)
                except Exception:
                    # give up if can't parse
                    return
    except Exception:
        return


def _find_in_obj(obj: Any, keys: Sequence[str]) -> Optional[Any]:
    """Search for any of `keys` in obj (dict), scanning one level deep into nested dicts and lists.
    Returns the first matched value or None.
    """
    if not isinstance(obj, dict):
        return None
    # direct match
    for k in keys:
        if k in obj:
            return obj[k]
    # shallow nested search (one level)
    for v in obj.values():
        if isinstance(v, dict):
            for k in keys:
                if k in v:
                    return v[k]
        elif isinstance(v, list):
            for item in v:
                if isinstance(item, dict):
                    for k in keys:
                        if k in item:
                            return item[k]
    return None


def _coerce_price(val: Any) -> Optional[float]:
    """Try to coerce various price representations into a float.
    Handles numbers, numeric strings (with currency symbols / commas), and simple nested dicts.
    """
    if val is None:
        return None
    if isinstance(val, (int, float)):
        try:
            return float(val)
        except Exception:
            return None
    if isinstance(val, str):
        s = val.strip().replace(',', '')
        # extract first numeric substring (allow negative and decimals)
        import re
        m = re.search(r'-?\d+(?:\.\d+)?', s)
        if m:
            try:
                return float(m.group(0))
            except Exception:
                return None
        return None
    if isinstance(val, dict):
        # try common nested numeric keys
        for k in ('amount', 'value', 'usd', 'price', 'price_usd', 'lowest_price'):
            if k in val:
                return _coerce_price(val[k])
    return None


def extract_common_fields(obj: dict) -> Tuple[Optional[str], Optional[float], Optional[str]]:
    """Try to extract common fields (record_id, price, item_name) from a JSON object.
    Returns (record_id, price, item_name). Values may be None.

    This function is forgiving: it checks several common key names and will search
    one level deep into nested dicts or lists to find a matching key.
    """
    # allow passing lists (e.g., array-of-objects) by picking first element
    if isinstance(obj, list):
        obj = obj[0] if obj else {}

    record_id = _find_in_obj(obj, ('id', 'record_id', 'item_id', 'assetid', 'asset_id'))
    if record_id is None:
        # sometimes nested under 'asset' or similar
        record_id = _find_in_obj(obj, ('assetid', 'asset_id', 'asset'))
    if record_id is not None:
        try:
            record_id = str(record_id)
        except Exception:
            record_id = None

    price = None
    for pk in ('price', 'price_usd', 'value', 'price_usd_price', 'amount', 'usd', 'lowest_price'):
        candidate = _find_in_obj(obj, (pk,))
        if candidate is None:
            continue
        p = _coerce_price(candidate)
        if p is not None:
            price = p
            break

    item_name = _find_in_obj(obj, ('name', 'item_name', 'title', 'market_hash_name', 'market_name'))
    if isinstance(item_name, (dict, list)):
        try:
            item_name = str(item_name)
        except Exception:
            item_name = None

    return record_id, price, item_name
