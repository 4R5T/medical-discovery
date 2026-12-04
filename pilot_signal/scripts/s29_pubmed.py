"""PubMed linkage (no model calls): link each trial to PubMed and date when its results first appeared in the literature.

The temporal split (s22, s26) treats the CT.gov results-posting date as "results became public", and the prospective
registry (s9, s20) is built from trials whose results are not posted on CT.gov. A journal article can come first.
fetch : PMIDs from each trial's CT.gov referencesModule (full records) plus a PubMed search for the NCT number
        (later and prospective trials); PubMed XML via NCBI E-utilities, cached in raw/cache_pubmed/, <= 3 requests/s,
        generic tool name, no contact details. Writes data/pubmed_links.tsv and data/pubmed_articles.tsv
        (metadata and derived flags only; abstracts stay in the local cache).
score : per trial, the first results-like article; how often it precedes CT.gov results posting; the 2024-07-01 split
        re-run with "first public = earlier of CT.gov posting and PubMed"; prospective trials that already have a
        results-like article. Writes report/s29_pubmed.json and report/pubmed_trial_dates.tsv.
Limits: PubMed only (congress abstracts and press releases are not covered); a link needs the NCT number in the
        PubMed record or a CT.gov citation; "results-like" is a fixed rule on publication type, title and wording,
        and an article may report a different cohort of the same trial.
Usage: python scripts/s29_pubmed.py fetch | score
"""
import hashlib
import json
import re
import sys
import time
import xml.etree.ElementTree as ET  # NCBI XML; expat in Python >= 3.7.1 limits entity expansion
from pathlib import Path

import numpy as np
import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).parent))
from ctgov import load_records  # noqa: E402
from s15_population_forecast import MODELS, pairs  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
TOOL = "pilot_signal"  # generic client name; no e-mail or other contact details are sent
MIN_INTERVAL_S = 0.4
TIMEOUT_S = 60
MAX_RETRIES = 4
BATCH = 200
CACHE = ROOT / "raw/cache_pubmed"
CUT = pd.Timestamp("2024-07-01")  # same split as s22_temporal.CUT
NB = 1000
NCT_RE = re.compile(r"NCT[\s:-]*(\d{8})")
EXCLUDED_TYPES = {"Review", "Systematic Review", "Meta-Analysis", "Editorial", "Comment", "News", "Published Erratum",
                  "Retraction of Publication", "Practice Guideline", "Guideline", "Clinical Trial Protocol", "Biography", "Interview"}
NOT_RESULTS_TITLE = re.compile(r"\b(rationale|study design|design of|protocol|trial in progress)\b", re.I)
RESPONSE = re.compile(r"(?i:respon|remission)|\bORR\b")
MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
_last_call = [0.0]


# ---------- network
def _get(endpoint: str, params: dict, ext: str) -> str:
    """One cached E-utilities call (POST, so long id lists fit). Raises after MAX_RETRIES; never retries 400/403/404."""
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / (hashlib.sha256(json.dumps([endpoint, params], sort_keys=True).encode()).hexdigest()[:24] + ext)
    if path.exists():
        return path.read_text()
    err = None
    for attempt in range(MAX_RETRIES):
        wait = MIN_INTERVAL_S - (time.time() - _last_call[0])
        if wait > 0:
            time.sleep(wait)
        _last_call[0] = time.time()
        try:
            resp = requests.post(EUTILS + endpoint, data=params | {"tool": TOOL}, timeout=TIMEOUT_S)
            if resp.status_code == 200:
                path.write_text(resp.text)
                return resp.text
            err = f"HTTP {resp.status_code}: {resp.text[:200]}"
            if resp.status_code in (400, 403, 404):
                break
        except requests.RequestException as exc:
            err = repr(exc)
        time.sleep(2 ** attempt)
    raise RuntimeError(f"E-utilities {endpoint} failed: {err}")


def search_nct(nct: str) -> list:
    data = json.loads(_get("esearch.fcgi", {"db": "pubmed", "term": nct, "retmax": 200, "retmode": "json"}, ".json"))
    return data["esearchresult"]["idlist"]


def fetch_xml(pmids: list) -> list:
    out = []
    for i in range(0, len(pmids), BATCH):
        root = ET.fromstring(_get("efetch.fcgi", {"db": "pubmed", "id": ",".join(pmids[i:i + BATCH]), "retmode": "xml"}, ".xml"))
        out.extend(parse_article(a) for a in root.findall("PubmedArticle"))
    return out


# ---------- parsing (pure)
def _date(el) -> "pd.Timestamp | None":
    if el is None or not (el.findtext("Year") or "").strip().isdigit():
        return None
    mon = (el.findtext("Month") or "1").strip()
    mon = int(mon) if mon.isdigit() else MONTHS.get(mon[:3].lower(), 1)
    day = (el.findtext("Day") or "1").strip()
    return pd.Timestamp(int(el.findtext("Year")), mon, int(day) if day.isdigit() else 1)


def first_public_date(el) -> tuple:
    """Earliest of the electronic publication date and the PubMed entry date; the issue date only when neither exists."""
    art = el.find("MedlineCitation/Article")
    cands = [(_date(d), "epub") for d in art.findall("ArticleDate")]
    cands += [(_date(h), "pubmed_entry") for h in el.findall("PubmedData/History/PubMedPubDate") if h.get("PubStatus") in ("entrez", "pubmed")]
    cands = [c for c in cands if c[0] is not None]
    if cands:
        return min(cands, key=lambda c: c[0])
    issue = art.find("Journal/JournalIssue/PubDate")
    d = _date(issue)
    if d is None and issue is not None:
        m = re.match(r"(\d{4})(?:\s+([A-Za-z]{3}))?", issue.findtext("MedlineDate") or "")
        d = pd.Timestamp(int(m.group(1)), MONTHS.get((m.group(2) or "jan").lower(), 1), 1) if m else None
    return (d, "issue") if d is not None else (None, "")


def _ncts(text: str) -> list:
    return sorted({f"NCT{x}" for x in NCT_RE.findall(text.upper())})


def parse_article(el) -> dict:
    art = el.find("MedlineCitation/Article")
    title = "".join(art.find("ArticleTitle").itertext()) if art.find("ArticleTitle") is not None else ""
    abstract = " ".join("".join(a.itertext()) for a in art.findall("Abstract/AbstractText"))
    bank = _ncts(" ".join(n.text or "" for n in art.findall("DataBankList/DataBank/AccessionNumberList/AccessionNumber")))
    date, src = first_public_date(el)
    return {"pmid": el.findtext("MedlineCitation/PMID"), "title": re.sub(r"\s+", " ", title).strip(),
            "journal": art.findtext("Journal/ISOAbbreviation") or art.findtext("Journal/Title") or "",
            "first_public": date.date().isoformat() if date is not None else "", "date_source": src,
            "pub_types": "|".join(t.text for t in art.findall("PublicationTypeList/PublicationType") if t.text),
            "databank_ncts": "|".join(bank), "text_ncts": "|".join(_ncts(title + " " + abstract)),
            "has_abstract": bool(abstract.strip()), "mentions_response": bool(RESPONSE.search(title + " " + abstract))}


def is_candidate(nct: str, ctgov_type: str, a: dict) -> bool:
    """Tied to this trial (registrant cites it as a result, CT.gov derived it from the NCT number, or the NCT number is in
    the PubMed record) and not a review/editorial/protocol-type item. Candidates that matter are adjudicated by hand."""
    if set(str(a["pub_types"]).split("|")) & EXCLUDED_TYPES or NOT_RESULTS_TITLE.search(str(a["title"])):
        return False
    return ctgov_type in ("RESULT", "DERIVED") or nct in str(a["databank_ncts"]).split("|") or nct in str(a["text_ncts"]).split("|")


def is_results_like(nct: str, ctgov_type: str, a: dict) -> bool:
    """Fixed rule: a candidate whose title or abstract talks about response."""
    return is_candidate(nct, ctgov_type, a) and a["mentions_response"] is True


# ---------- targets
def trial_sets() -> dict:
    D = pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t")
    M5 = pd.read_csv(ROOT / "report/m5_predictions.tsv", sep="\t")
    return {"early": set(D.nct_id), "later": set(pairs(D).later_nct), "prospective": set(M5.later_nct)}


def all_records(full: bool) -> dict:
    names = ("early_records", "later_records", "prospective_records")
    if full and not all((ROOT / f"raw/{n}.json.gz").exists() for n in names):
        raise FileNotFoundError("fetch needs the full raw/*_records.json.gz (referencesModule is dropped from the trimmed files)")
    return {r["protocolSection"]["identificationModule"]["nctId"]: r for n in names for r in load_records(ROOT, n)}


def fetch() -> None:
    sets, recs = trial_sets(), all_records(full=True)
    trials = sorted(set().union(*sets.values()))
    missing = [n for n in trials if n not in recs]
    assert not missing, f"no CT.gov record for {missing[:5]}"
    links = {}
    for n in trials:
        for ref in (recs[n]["protocolSection"].get("referencesModule") or {}).get("references", []):
            if ref.get("pmid"):
                links.setdefault((n, str(ref["pmid"])), {"ctgov_type": ref.get("type", ""), "via_search": False})
    for n in sorted(sets["later"] | sets["prospective"]):
        for p in search_nct(n):
            links.setdefault((n, p), {"ctgov_type": "", "via_search": True})["via_search"] = True
    roles = {n: "|".join(k for k in sets if n in sets[k]) for n in trials}
    L = pd.DataFrame([{"nct": n, "roles": roles[n], "pmid": p} | v for (n, p), v in sorted(links.items())])
    A = pd.DataFrame(fetch_xml(sorted(L.pmid.unique(), key=int)))
    lost = set(L.pmid) - set(A.pmid)
    L.to_csv(ROOT / "data/pubmed_links.tsv", sep="\t", index=False)
    A.to_csv(ROOT / "data/pubmed_articles.tsv", sep="\t", index=False)
    print(f"trials {len(trials)} | links {len(L)} | articles {len(A)} | PMIDs PubMed did not return {len(lost)}")




# ---------- scoring (offline)
YES = ("orr_reported", "efficacy_reported")


def boot_drug(d: pd.DataFrame, stat, rng) -> list:
    drugs = d.drug.unique()
    g = {x: d[d.drug == x] for x in drugs}
    vals = [stat(pd.concat([g[x] for x in rng.choice(drugs, len(drugs))])) for _ in range(NB)]
    return [round(float(stat(d)), 4), round(float(np.nanpercentile(vals, 2.5)), 4), round(float(np.nanpercentile(vals, 97.5)), 4)]


def linked_articles() -> pd.DataFrame:
    L = pd.read_csv(ROOT / "data/pubmed_links.tsv", sep="\t", dtype={"pmid": str}, keep_default_na=False)
    A = pd.read_csv(ROOT / "data/pubmed_articles.tsv", sep="\t", dtype={"pmid": str}, keep_default_na=False)
    assert A.mentions_response.map(type).eq(bool).all(), "mentions_response must parse as bool"
    M = L.merge(A, on="pmid", how="left", validate="many_to_one", indicator=True)
    assert (M._merge == "both").all(), "every linked PMID needs an article row"
    M = M.drop(columns="_merge").assign(first_public=lambda x: pd.to_datetime(x.first_public, errors="coerce"))
    recs = M.to_dict("records")
    return M.assign(candidate=[is_candidate(r["nct"], r["ctgov_type"], r) for r in recs],
                    results_like=[is_results_like(r["nct"], r["ctgov_type"], r) for r in recs])


def adjudicated(M: pd.DataFrame, must_cover: pd.DataFrame) -> pd.DataFrame:
    """Manual verdicts (data/pubmed_adjudication.tsv) joined to links; fails if a candidate that matters was not reviewed."""
    J = pd.read_csv(ROOT / "data/pubmed_adjudication.tsv", sep="\t", dtype={"pmid": str})
    assert J.verdict.isin(YES + ("not_results",)).all() and not J.duplicated(["nct", "pmid"]).any()
    gap = set(zip(must_cover.nct, must_cover.pmid)) - set(zip(J.nct, J.pmid))
    assert not gap, f"adjudicate these candidates first: {sorted(gap)}"
    return J.merge(M[["nct", "pmid", "first_public", "title"]].drop_duplicates(["nct", "pmid"]), on=["nct", "pmid"], how="left")


def coverage(M: pd.DataFrame, sets: dict, D: pd.DataFrame, A_units: set) -> dict:
    ids = {"early_71_units": set(D[D.unit_id.isin(A_units)].nct_id), "early_other_253_units": set(D[~D.unit_id.isin(A_units)].nct_id),
           "later_199_pairs": sets["later"], "prospective_61_pairs": sets["prospective"]}
    out = {}
    for k, s in ids.items():
        g = M[M.nct.isin(s)]
        out[k] = {"trials": len(s), "with_any_pmid": int(g.nct.nunique()), "with_results_like": int(g[g.results_like].nct.nunique()),
                  "with_ctgov_result_citation": int(g[g.ctgov_type == "RESULT"].nct.nunique())}
    out["n_links"], out["n_articles"] = int(len(M)), int(M.pmid.nunique())
    out["links_by_source"] = {**{f"ctgov_{t}": int((M.ctgov_type == t).sum()) for t in ("RESULT", "DERIVED", "BACKGROUND")},
                              "pubmed_search_only": int(((M.ctgov_type == "") & M.via_search).sum())}
    out["unit_level"] = {"units_71_with_results_like_early_paper": int(D[D.unit_id.isin(A_units)].nct_id.isin(M[M.results_like].nct).sum())}
    return out


def results_posted(recs: dict, ncts) -> pd.Series:
    return pd.Series({n: pd.to_datetime(((recs[n]["protocolSection"].get("statusModule") or {}).get("resultsFirstPostDateStruct") or {}).get("date"))
                      for n in sorted(ncts)})


def public_split(M: pd.DataFrame, res_post: pd.Series) -> tuple:
    """First public date = earlier of CT.gov results posting and the first adjudicated results article."""
    post = res_post[res_post >= CUT].index
    J = adjudicated(M, M[M.nct.isin(post) & M.candidate & (M.first_public < CUT)])
    first = J[J.verdict.isin(YES)].groupby("nct").first_public.min()
    strict = pd.concat([res_post, first.reindex(res_post.index)], axis=1).min(axis=1)
    moved = J[J.nct.isin(post) & J.verdict.isin(YES) & (J.first_public < CUT)].sort_values(["nct", "first_public"]).drop_duplicates("nct")
    return strict, moved, J


def temporal(post_ctgov: pd.Series, post_strict: pd.Series) -> dict:
    """s22's identity advantage (mechanism-only forecast beats Bayes, |Bayes - truth| - |mech - truth|) before/after the cut."""
    from s19_review_checks import load_pairs
    _, P, F, _ = load_pairs()
    S22 = json.loads((ROOT / "report/s22_temporal.json").read_text())
    out = {}
    for m in MODELS:
        rng = np.random.default_rng(29)
        w = F[F.model == m].pivot_table(index=["unit_id", "later_nct"], columns="cond", values="pred").reset_index().merge(P, on=["unit_id", "later_nct"])
        w = w.assign(ia=(w.shr - w.later).abs() - (w.mech_nodata_nopop - w.later).abs())
        out[m] = {}
        for name, split in (("ctgov", post_ctgov), ("ctgov_or_pubmed", post_strict)):
            x = w.assign(post=w.later_nct.map(split).astype(bool))
            out[m][name] = {"n_post": int(x.post.sum()), "drugs_post": int(x[x.post].drug.nunique()),
                            "pre": boot_drug(x[~x.post], lambda d: d.ia.mean(), rng), "post": boot_drug(x[x.post], lambda d: d.ia.mean(), rng),
                            "post_minus_pre": boot_drug(x, lambda d: d[d.post].ia.mean() - d[~d.post].ia.mean(), rng)}
        for k in ("pre", "post"):
            assert abs(out[m]["ctgov"][k][0] - S22["models"][m]["ia"][k][0]) < 1e-4, "CT.gov split must reproduce s22"
    return out


def instruction(post_strict: pd.Series) -> dict:
    """s26 evidence-weighting instruction on real data, post-cut subset under both splits."""
    from s26_evidence_sensitivity import instruction_real_data
    base = json.loads((ROOT / "report/m12_evidence_sensitivity.json").read_text())["instruction_real_data"]["models"]
    strict = instruction_real_data(post=(post_strict >= CUT).to_dict())["models"]
    return {m: {"ctgov": {k: base[m]["post_cutoff"][k] for k in ("n", "instr_vs_plain_1")},
                "ctgov_or_pubmed": {k: strict[m]["post_cutoff"][k] for k in ("n", "instr_vs_plain_1")}} for m in MODELS}


def knowledge(moved: set, post_ctgov: pd.Series) -> dict:
    """M11 probe (does the model state the later trial's ORR?) on CT.gov-post trials, split by an earlier PubMed article."""
    K = pd.read_csv(ROOT / "report/m11_outcome_knowledge.tsv", sep="\t")
    K = K[K.later_nct.map(post_ctgov).astype(bool)].assign(paper_before_cut=lambda x: x.later_nct.isin(moved))
    return {m: {("paper_before_cut" if f else "no_paper_before_cut"): {"trials": int(len(g)), "claims": round(float(g.claim.mean()), 3),
                                                                        "correct_within_5pp": round(float(g.correct.mean()), 3)}
                for f, g in K[K.model == m].groupby("paper_before_cut")} for m in MODELS}


def prospective(M: pd.DataFrame) -> dict:
    T = pd.read_csv(ROOT / "report/m5_predictions.tsv", sep="\t")
    clean = T.groupby("later_nct").clean_prospective.all()
    J = adjudicated(M, M[M.nct.isin(clean[clean].index) & M.candidate])
    hit = J[J.nct.isin(clean[clean].index) & J.verdict.isin(YES)]
    rl = set(M[M.results_like & M.nct.isin(clean.index)].nct)
    return {"trials": int(len(clean)), "pairs": int(len(T)), "flagged_by_leak_probe": int((~clean).sum()),
            "flagged_with_results_like_article": int(len(rl & set(clean[~clean].index))),
            "clean_trials": int(clean.sum()), "clean_pairs": int(T.clean_prospective.sum()),
            "clean_trials_with_candidate_article": int(M[M.nct.isin(clean[clean].index) & M.candidate].nct.nunique()),
            "clean_with_results_article": [{"nct": r.nct, "pmid": r.pmid, "first_public": str(r.first_public.date()), "verdict": r.verdict, "note": r.note,
                                            "pairs": int((T.later_nct == r.nct).sum())} for r in hit.itertuples()]}


def score() -> None:
    sets, recs, M = trial_sets(), all_records(full=False), linked_articles()
    D = pd.read_csv(ROOT / "data/units_analysis.tsv", sep="\t")
    P = pairs(D)
    res_post = results_posted(recs, sets["later"])
    strict, moved, _ = public_split(M, res_post)
    post_ctgov, post_strict = res_post >= CUT, strict >= CUT
    first_rl = M[M.results_like].sort_values("first_public").drop_duplicates("nct").set_index("nct")
    lead = (res_post - first_rl.first_public.reindex(res_post.index)).dt.days
    out = {"cut": str(CUT.date()), "coverage": coverage(M, sets, D, set(P.unit_id)),
           "later_rule_based": {"trials": int(len(res_post)), "with_results_like": int(lead.notna().sum()), "article_before_ctgov_posting": int((lead > 0).sum()),
                                "median_lead_days_when_earlier": float(lead[lead > 0].median())},
           "split": {"post_trials_ctgov": int(post_ctgov.sum()), "post_pairs_ctgov": int(P.later_nct.map(post_ctgov).sum()),
                     "trials_moved_to_pre": int(len(moved)), "pairs_moved_to_pre": int(P.later_nct.isin(moved.nct).sum()),
                     "post_trials_strict": int(post_strict.sum()), "post_pairs_strict": int(P.later_nct.map(post_strict).sum()),
                     "post_drugs_strict": int(P[P.later_nct.map(post_strict)].drug.nunique()),
                     "moved": [{"nct": r.nct, "ctgov_results_posted": str(res_post[r.nct].date()), "first_article": str(r.first_public.date()),
                                "pmid": r.pmid, "verdict": r.verdict, "title": r.title} for r in moved.itertuples()]},
           "temporal_identity_advantage": temporal(post_ctgov, post_strict), "instruction_post_cut": instruction(strict),
           "outcome_knowledge_post_ctgov": knowledge(set(moved.nct), post_ctgov), "prospective": prospective(M)}
    roles = {n: "|".join(k for k in sets if n in sets[k]) for n in sorted(set().union(*sets.values()))}
    TD = pd.DataFrame({"nct": list(roles), "roles": list(roles.values())}).assign(
        linked_pmids=lambda x: x.nct.map(M.groupby("nct").pmid.nunique()).fillna(0).astype(int),
        results_like_pmids=lambda x: x.nct.map(M[M.results_like].groupby("nct").pmid.nunique()).fillna(0).astype(int),
        first_results_like=lambda x: x.nct.map(first_rl.first_public.dt.date), first_results_like_pmid=lambda x: x.nct.map(first_rl.pmid),
        ctgov_results_posted=lambda x: x.nct.map(results_posted(recs, roles).dt.date),
        first_public_ctgov_or_pubmed=lambda x: x.nct.map(strict.dt.date))
    TD.to_csv(ROOT / "report/pubmed_trial_dates.tsv", sep="\t", index=False)
    (ROOT / "report/s29_pubmed.json").write_text(json.dumps(out, indent=2, default=str))
    print(json.dumps({k: out[k] for k in ("coverage", "later_rule_based", "split", "prospective")}, indent=1, default=str)[:6000])


if __name__ == "__main__":
    {"fetch": fetch, "score": score}[sys.argv[1]]()
