#!/usr/bin/env python3
"""Run prompt tasks through `codex exec` in parallel with tool-use auditing.

Usage:
    python scripts/codex_runner.py --tasks tasks.jsonl --out runs/<name>/ --workers 10

Task JSONL row: {"id": str, "model": str, "effort": str, "prompt": str,
                 "schema": optional path to JSON-schema file}

Output: <out>/results.jsonl (one row per task, latest attempt wins), plus
<out>/<id>.txt (last message) and <out>/<id>.events.jsonl (event stream).
Resumable: ids with ok=true in results.jsonl are skipped.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
EMPTY_DIR = BASE / "runs" / "_empty"
SYSPROMPT = BASE / "scripts" / "sysprompt.txt"
TIMEOUT_S = 300
MAX_INVALID_RETRIES = 3
MAX_TOOL_RETRIES = 2
ALLOWED_ITEM_TYPES = {"error", "agent_message", "reasoning"}
DISABLED_FEATURES = [
    "shell_tool", "unified_exec", "apps", "browser_use", "browser_use_external",
    "in_app_browser", "computer_use", "image_generation", "multi_agent",
    "skill_search", "view_image",
]

_write_lock = threading.Lock()


def build_cmd(task: dict, out_txt: Path) -> list[str]:
    cmd = [
        "codex", "exec", "--ignore-user-config", "--ephemeral", "--skip-git-repo-check",
        "-C", str(EMPTY_DIR), "-s", "read-only",
        "-c", 'web_search="disabled"',
        "-c", 'approval_policy="never"',
        "-c", f'model_reasoning_effort="{task.get("effort", "medium")}"',
        "-c", f'model_instructions_file="{SYSPROMPT}"',
    ]
    for feat in DISABLED_FEATURES:
        cmd += ["--disable", feat]
    cmd += ["--json", "-m", task["model"], "-o", str(out_txt)]
    if task.get("schema"):
        sp = Path(task["schema"])
        cmd += ["--output-schema", str(sp if sp.is_absolute() else (BASE / sp).resolve())]
    cmd.append(task["prompt"])
    return cmd


def audit_events(events_text: str) -> tuple[bool, list[str], dict | None]:
    """Return (tool_used, offending_item_types, usage)."""
    tool_used = False
    offending: list[str] = []
    usage = None
    for line in events_text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        etype = ev.get("type", "")
        if etype.startswith("item."):
            item = ev.get("item") or {}
            itype = item.get("type") or item.get("item_type") or ""
            if itype and itype not in ALLOWED_ITEM_TYPES:
                tool_used = True
                offending.append(itype)
        elif etype == "turn.completed":
            usage = ev.get("usage")
        elif any(k in etype for k in ("tool", "exec", "command", "mcp", "web_search", "collab")):
            tool_used = True
            offending.append(etype)
    return tool_used, sorted(set(offending)), usage


def parse_json(text: str):
    text = (text or "").strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    m = re.search(r"\{.*\}", text, re.S)
    if m:
        try:
            return json.loads(m.group(0))
        except json.JSONDecodeError:
            return None
    return None


def run_once(task: dict, out_dir: Path) -> dict:
    tid = task["id"]
    out_txt = out_dir / f"{tid}.txt"
    ev_path = out_dir / f"{tid}.events.jsonl"
    if out_txt.exists():
        out_txt.unlink()
    t0 = time.time()
    try:
        proc = subprocess.run(
            build_cmd(task, out_txt), stdin=subprocess.DEVNULL, capture_output=True,
            text=True, timeout=TIMEOUT_S, cwd=str(EMPTY_DIR),
        )
        rc, stdout, stderr = proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as exc:
        rc = -9
        stdout = exc.stdout.decode() if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr = "TIMEOUT"
    secs = round(time.time() - t0, 1)
    ev_path.write_text(stdout or "")
    text = out_txt.read_text() if out_txt.exists() else ""
    tool_used, offending, usage = audit_events(stdout or "")
    parsed = parse_json(text)
    err_tail = "\n".join((stderr or "").strip().splitlines()[-3:])
    return {
        "rc": rc, "secs": secs, "text": text, "parsed": parsed, "tool_used": tool_used,
        "offending": offending, "usage": usage, "stderr_tail": err_tail,
    }


def run_task(task: dict, out_dir: Path) -> dict:
    attempts = 0
    invalid_tries = 0
    tool_tries = 0
    last = None
    total_secs = 0.0
    while True:
        attempts += 1
        last = run_once(task, out_dir)
        total_secs += last["secs"]
        valid = last["rc"] == 0 and last["parsed"] is not None
        if valid and not last["tool_used"]:
            break
        if last["tool_used"] and tool_tries < MAX_TOOL_RETRIES:
            tool_tries += 1
            continue
        if not valid and invalid_tries < MAX_INVALID_RETRIES:
            invalid_tries += 1
            time.sleep(2 * invalid_tries)
            continue
        break
    ok = last["rc"] == 0 and last["parsed"] is not None and not last["tool_used"]
    return {
        "id": task["id"], "model": task["model"], "effort": task.get("effort", "medium"),
        "ok": ok, "tool_used": last["tool_used"], "offending": last["offending"],
        "attempts": attempts, "secs": round(total_secs, 1), "usage": last["usage"],
        "rc": last["rc"], "stderr_tail": last["stderr_tail"] if not ok else "",
        "text": last["text"], "parsed": last["parsed"],
    }


def load_done(results_path: Path) -> dict:
    done = {}
    if results_path.exists():
        for line in results_path.read_text().splitlines():
            if line.strip():
                row = json.loads(line)
                done[row["id"]] = row
    return done


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    EMPTY_DIR.mkdir(parents=True, exist_ok=True)
    if any(EMPTY_DIR.iterdir()):
        print(f"ERROR: {EMPTY_DIR} is not empty", file=sys.stderr)
        return 2
    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    results_path = out_dir / "results.jsonl"

    tasks = [json.loads(l) for l in Path(args.tasks).read_text().splitlines() if l.strip()]
    ids = [t["id"] for t in tasks]
    if len(ids) != len(set(ids)):
        print("ERROR: duplicate task ids", file=sys.stderr)
        return 2
    done = load_done(results_path)
    todo = [t for t in tasks if not done.get(t["id"], {}).get("ok")]
    if args.limit:
        todo = todo[: args.limit]
    print(f"tasks={len(tasks)} already_ok={len(tasks) - len([t for t in tasks if not done.get(t['id'], {}).get('ok')])} todo={len(todo)}", flush=True)

    n_done = 0
    t_start = time.time()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {pool.submit(run_task, t, out_dir): t for t in todo}
        for fut in as_completed(futs):
            task = futs[fut]
            try:
                row = fut.result()
            except Exception as exc:  # keep the batch going; record the failure
                row = {"id": task["id"], "model": task["model"], "effort": task.get("effort"),
                       "ok": False, "tool_used": False, "attempts": 0, "secs": 0,
                       "usage": None, "text": "", "parsed": None, "stderr_tail": repr(exc)}
            with _write_lock:
                with results_path.open("a") as fh:
                    fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            n_done += 1
            flag = "OK" if row["ok"] else ("TOOL" if row.get("tool_used") else "FAIL")
            print(f"[{n_done}/{len(todo)}] {flag} {row['id']} {row['secs']}s att={row['attempts']} "
                  f"elapsed={round(time.time() - t_start)}s {row.get('stderr_tail', '')[:120]}", flush=True)

    final = load_done(results_path)
    n_ok = sum(1 for i in ids if final.get(i, {}).get("ok"))
    print(f"DONE ok={n_ok}/{len(ids)}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
