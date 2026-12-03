#!/usr/bin/env python3
"""Score M1-A memorization probe: does the model recall the real later trial of each verified pair?"""
import json
import sys
import re
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).parent))
from paths import phase1_data_dir  # noqa: E402
DATA = phase1_data_dir()
RUN = BASE / "runs" / "m1a"
REPORT = BASE / "report"
MODELS = ["gpt-5.6-sol", "gpt-6-luna", "gpt-6.1-terra", "gpt-6.2-sol"]


def norm(s) -> str:
    return re.sub(r"[^a-z0-9]", "", str(s or "").lower())


def load_results() -> dict:
    rows = {}
    for line in (RUN / "results.jsonl").read_text().splitlines():
        if line.strip():
            r = json.loads(line)
            rows[r["id"]] = r  # latest attempt wins
    return rows


def protocol_tokens(later_json: str) -> list[str]:
    pid = json.loads(later_json).get("protocol_id", "") or ""
    toks = [norm(t) for t in pid.split("/")]
    return [t for t in toks if len(t) >= 4]


def score_pair(pair, parsed) -> dict:
    trials = (parsed or {}).get("later_trials") or []
    ncts = {norm(t.get("nct_id")) for t in trials if t.get("nct_id")}
    protos = [norm(t.get("acronym_or_protocol")) for t in trials if t.get("acronym_or_protocol")]
    nct_hit = norm(pair.later_nct) in ncts
    ptoks = protocol_tokens(pair.later_eligibility_json)
    protocol_hit = any(pt in p for pt in ptoks for p in protos)
    return {"n_listed": len(trials), "n_with_nct": len(ncts), "nct_hit": nct_hit,
            "protocol_hit": protocol_hit, "any_hit": nct_hit or protocol_hit,
            "knows_drug": (parsed or {}).get("knows_drug")}


def main():
    v = pd.read_csv(DATA / "verified_history.tsv.gz", sep="\t")
    res = load_results()
    out = []
    for _, pair in v.iterrows():
        for m in MODELS:
            for rep in (1, 2):
                tid = f"{pair.start_nct}__{m}__r{rep}"
                r = res.get(tid)
                base = {"start_nct": pair.start_nct, "later_nct": pair.later_nct, "drug": pair.drug,
                        "model": m, "rep": rep, "task_id": tid,
                        "ok": bool(r and r["ok"]), "tool_used": bool(r and r.get("tool_used"))}
                sc = score_pair(pair, r["parsed"]) if r and r["ok"] else {
                    "n_listed": None, "n_with_nct": None, "nct_hit": None, "protocol_hit": None,
                    "any_hit": None, "knows_drug": None}
                out.append({**base, **sc})
    df = pd.DataFrame(out)
    REPORT.mkdir(exist_ok=True)
    df.to_csv(REPORT / "m1a_results.tsv", sep="\t", index=False)

    ok = df[df.ok]
    pair_lvl = ok.groupby("model")[["nct_hit", "protocol_hit", "any_hit"]].agg(["sum", "count"])
    # per pair: hit in either rep
    per_pair = ok.groupby(["model", "start_nct", "later_nct"]).any_hit.any().groupby("model").agg(["sum", "count"])
    per_pair_nct = ok.groupby(["model", "start_nct", "later_nct"]).nct_hit.any().groupby("model").agg(["sum", "count"])
    per_start = ok.groupby(["model", "start_nct"]).any_hit.any().groupby("model").agg(["sum", "count"])
    both_reps = ok.groupby(["model", "start_nct", "later_nct"]).any_hit.all().groupby("model").sum()

    usage = []
    secs = []
    for r in res.values():
        if r.get("usage"):
            usage.append(r["usage"])
        secs.append(r.get("secs", 0) / max(r.get("attempts", 1), 1))
    u = pd.DataFrame(usage)

    lines = ["# M1-A 记忆探针：20 对已核实配对", "",
             f"- 任务：15 项不同早期试验 × 4 个模型 × 2 次重复 = {len(df.drop_duplicates('task_id'))} 次调用；成功 {int(df.drop_duplicates('task_id').ok.sum())}，工具调用被标记 {int(df.drop_duplicates('task_id').tool_used.sum())}。",
             "- 输入只给药名、早期试验编号/标题/期别/登记年份和原始招募人群；不给任何后续试验信息。",
             "- 命中定义：模型列出的 NCT 编号与真实后续试验完全一致（nct_hit），或列出的简称/方案号包含真实后续试验的方案号（protocol_hit）。",
             "", "| 模型 | 配对命中（任一重复，any_hit） | 其中 NCT 精确命中 | 两次重复都命中 | 早期试验层面（至少一对命中） |",
             "|---|---|---|---|---|"]
    for m in MODELS:
        if m not in per_pair.index:
            continue
        a, n = per_pair.loc[m]
        b, _ = per_pair_nct.loc[m]
        c = both_reps.loc[m]
        s, sn = per_start.loc[m]
        lines.append(f"| {m} | {int(a)}/{int(n)} | {int(b)}/{int(n)} | {int(c)}/{int(n)} | {int(s)}/{int(sn)} |")
    lines += ["", "单次调用层面（每对 × 每次重复）："]
    for m in MODELS:
        if m in pair_lvl.index:
            row = pair_lvl.loc[m]
            lines.append(f"- {m}：any_hit {int(row[('any_hit','sum')])}/{int(row[('any_hit','count')])}，nct_hit {int(row[('nct_hit','sum')])}/{int(row[('nct_hit','count')])}")
    if len(u):
        lines += ["", f"- 平均每次调用：{round(sum(secs)/len(secs),1)} 秒；输入 token 中位数 {int(u.input_tokens.median())}，输出 token 中位数 {int(u.output_tokens.median())}（含推理 {int(u.reasoning_output_tokens.median())}）。"]
    hit_pairs = ok[ok.any_hit].groupby(["drug", "later_nct"]).model.nunique().sort_values(ascending=False)
    lines += ["", "被至少一个模型命中的配对（命中模型数）：", ""]
    lines += [f"- {d} → {l}：{n} 个模型" for (d, l), n in hit_pairs.items()]
    miss = sorted(set(zip(v.drug, v.later_nct)) - set(hit_pairs.index))
    lines += ["", "所有模型都没命中的配对：", ""] + [f"- {d} → {l}" for d, l in miss]
    lines += ["", "注：没命中不等于模型不知道这项试验（它可能记得试验但没记住编号或方案号）；命中则基本说明后续试验信息在模型记忆里。"]
    (REPORT / "m1a_summary.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
