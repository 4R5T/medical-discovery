"""Minimal, cached, rate-limited client for the ClinicalTrials.gov API v2 (current records only)."""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import requests

BASE = "https://clinicaltrials.gov/api/v2/studies"
MIN_INTERVAL_S = 1.0
TIMEOUT_S = 60
MAX_RETRIES = 4

_last_call = [0.0]


def _cache_path(cache_dir: Path, params: dict) -> Path:
    key = json.dumps(params, sort_keys=True)
    return cache_dir / (hashlib.sha256(key.encode()).hexdigest()[:24] + ".json")


def get_page(params: dict, cache_dir: Path) -> dict:
    """GET one page, cached on disk by params. Raises after MAX_RETRIES failures."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = _cache_path(cache_dir, params)
    if path.exists():
        return json.loads(path.read_text())
    last_err = None
    for attempt in range(MAX_RETRIES):
        wait = MIN_INTERVAL_S - (time.time() - _last_call[0])
        if wait > 0:
            time.sleep(wait)
        _last_call[0] = time.time()
        try:
            resp = requests.get(BASE, params=params, timeout=TIMEOUT_S)
            if resp.status_code == 200:
                data = resp.json()
                path.write_text(json.dumps(data))
                return data
            last_err = f"HTTP {resp.status_code}: {resp.text[:200]}"
            if resp.status_code in (400, 403, 404):
                break
        except (requests.RequestException, ValueError) as exc:
            last_err = repr(exc)
        time.sleep(2 ** attempt)
    raise RuntimeError(f"CT.gov request failed {params}: {last_err}")


def get_all(params: dict, cache_dir: Path, max_pages: int = 50) -> list[dict]:
    """Follow nextPageToken; returns list of study dicts."""
    studies: list[dict] = []
    page_params = dict(params)
    for _ in range(max_pages):
        data = get_page(page_params, cache_dir)
        studies.extend(data.get("studies", []))
        token = data.get("nextPageToken")
        if not token:
            return studies
        page_params = {**params, "pageToken": token}
    raise RuntimeError(f"Exceeded {max_pages} pages for {params}")


def fetch_by_ids(ids: list[str], cache_dir: Path, fields: str | None = None, batch: int = 100) -> list[dict]:
    out: list[dict] = []
    for i in range(0, len(ids), batch):
        chunk = ids[i : i + batch]
        params = {"format": "json", "pageSize": batch, "filter.ids": ",".join(chunk)}
        if fields:
            params["fields"] = fields
        out.extend(get_all(params, cache_dir))
    return out


def load_records(root: Path, name: str) -> list[dict]:
    """Load raw/<name>.json.gz (full cache) or fall back to the versioned trimmed raw/<name>.min.json.gz."""
    import gzip

    for fn in (f"raw/{name}.json.gz", f"raw/{name}.min.json.gz"):
        p = root / fn
        if p.exists():
            return json.load(gzip.open(p, "rt"))
    raise FileNotFoundError(f"raw/{name}(.min).json.gz not found; run with network access to rebuild the cache")
