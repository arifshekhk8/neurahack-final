"""Role 3, Citizen reports NLP (Task 6). ARCHITECTURE.md §9.3.

Reads complaints in Bangla, English and Banglish without mistaking a viral post for the truth:
normalise (Bangla digits, case, punctuation) -> fix the language label -> map to a DMA (hint, landmark alias, location)
-> issue type -> dedup/cluster (duplicate_of, TF-IDF char n-grams, cross-language social copies) -> credibility
(social posts count less) -> score on unique complaints, not raw volume.
"""
from __future__ import annotations

import re
import unicodedata

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from nrw.contracts import Evidence, RoleOutput
from nrw.roles.impact import haversine_m
from nrw.state import WorldState

BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
BANGLISH = {"pani", "kom", "nai", "nei", "chap", "e", "matro", "ase", "asena", "ashe", "na", "ekdom", "khub", "hocche",
            "jacche", "bhai", "ar", "te", "theke", "kintu"}
CHANNEL_WEIGHT = {"app": 1.0, "call_center": 1.0, "ward_booth": 1.0, "social": 0.4}
ISSUES = [  # checked in order on normalised text
    ("leak_visible", [r"লিক", r"পাইপ\s*ফাট", r"\bleak", r"\bburst", r"পানি\s*পড়ছে"]),
    ("no_water", [r"পানি\s*নেই", r"পানি\s*নাই", r"পানি\s*আসে\s*না", r"\bno water\b", r"\bdry\b", r"\bpani\s*(nai|nei|ase\s*na)\b",
                  r"\bwater\s*nai\b"]),
    ("low_pressure", [r"চাপ(\s+\S+)?\s+কম", r"\blow pressure\b", r"\bpressure\s*(is\s*)?low\b", r"\bpani\s*kom\b",
                      r"\btrickle\b", r"\bchap\s*kom\b"]),
    ("dirty_water", [r"ময়লা\s*পানি", r"ঘোলা", r"\bdirty\b", r"\bsmell", r"\bmoyla\b"]),
]
NEGATED = [r"জলাবদ্ধতা\s+না", r"\bnot\s+waterlogg\w*"]
WINDOW = pd.Timedelta(hours=6)


def normalise_text(s: str | None) -> str:
    s = unicodedata.normalize("NFC", s or "").translate(BN_DIGITS).lower()
    s = re.sub(r"[^\wঀ-৿]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def detect_language(text: str | None) -> str:
    t = unicodedata.normalize("NFC", text or "")
    bn = sum(1 for ch in t if "ঀ" <= ch <= "৿" and ch.isalpha())
    latin = sum(1 for ch in t if ch.isascii() and ch.isalpha())
    if bn and latin:
        return "mixed" if min(bn, latin) / (bn + latin) >= 0.2 else ("bn" if bn > latin else "en")
    if bn:
        return "bn"
    tokens = set(normalise_text(t).split())
    return "banglish" if tokens & BANGLISH else "en"


def issue_type(text: str | None) -> str:
    t = normalise_text(text)
    for pat in NEGATED:
        t = re.sub(pat, " ", t)
    for name, pats in ISSUES:
        if any(re.search(p, t) for p in pats):
            return name
    return "other"


def _alias_table(landmarks: pd.DataFrame) -> tuple[list[tuple[str, str]], dict[str, set[str]]]:
    aliases, heads = [], {}
    for _, lm in landmarks.iterrows():
        for a in str(lm.aliases).split("|"):
            na = normalise_text(a)
            if na:
                aliases.append((na, lm.dma_id))
                heads.setdefault(na.split()[0], set()).add(lm.dma_id)
    aliases.sort(key=lambda t: -len(t[0]))
    return aliases, {h: d for h, d in heads.items() if len(d) > 1}


def _contains(text: str, alias: str) -> bool:
    if re.search(r"[ঀ-৿]", alias):  # Bangla words take suffixes (বেড়িবাধে), so substring match
        return alias in text
    return re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", text) is not None


def _point_in_polygon(lon: float, lat: float, poly: list[tuple[float, float]]) -> bool:
    inside, j = False, len(poly) - 1
    for i in range(len(poly)):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def resolve_dma(report: dict, landmarks: pd.DataFrame, dma_master: pd.DataFrame, polygons: dict) -> tuple[str | None, str]:
    known = set(dma_master.dma_id)
    hint = report.get("dma_id_hint")
    if hint and hint in known:
        return hint, "hint"
    aliases, ambiguous_heads = _alias_table(landmarks)
    for field in ("landmark", "text"):
        t = normalise_text(report.get(field))
        if not t:
            continue
        hits = {dma for alias, dma in aliases if _contains(t, alias)}
        if len(hits) == 1:
            return hits.pop(), "landmark"
        if len(hits) > 1:
            return None, "ambiguous_location"
    lat, lon = report.get("lat"), report.get("lon")
    if lat is not None and lon is not None and not (isinstance(lat, float) and np.isnan(lat)):
        for dma, poly in polygons.items():
            if _point_in_polygon(float(lon), float(lat), poly):
                return dma, "geo"
        dists = [(haversine_m(lat, lon, d.centroid_lat, d.centroid_lon), d.dma_id) for _, d in dma_master.iterrows()]
        best = min(dists)
        if best[0] <= 1500:
            return best[1], "geo"
    words = set(normalise_text(f"{report.get('landmark') or ''} {report.get('text') or ''}").split())
    if words & set(ambiguous_heads):
        return None, "ambiguous_location"
    return None, "unresolved"


def enrich(state: WorldState) -> pd.DataFrame:
    """Reports up to the replay clock with derived columns: language_detected, dma_resolved, resolve_method, issue,
    norm_text, cluster_id."""
    df = state.reports[state.reports.ts <= state.as_of].copy()
    if df.empty:
        return df.assign(language_detected=[], dma_resolved=[], resolve_method=[], issue=[], norm_text=[], cluster_id=[])
    df["norm_text"] = df.text.map(normalise_text)
    df["language_detected"] = df.text.map(detect_language)
    res = [resolve_dma(r, state.landmarks, state.dma_master, state.polygons) for r in df.to_dict("records")]
    df["dma_resolved"] = [r[0] for r in res]
    df["resolve_method"] = [r[1] for r in res]
    df["issue"] = df.text.map(issue_type)
    df["cluster_id"] = cluster_reports(df).values
    return df


def cluster_reports(df: pd.DataFrame) -> pd.Series:
    """Union-find over (a) duplicate_of links, (b) TF-IDF char 2-4-gram cosine >= 0.6 within 2 h in the same DMA,
    (c) same DMA + same issue + both social + within 30 min (cross-language copies of one post)."""
    ids = list(df.report_id)
    parent = {i: i for i in ids}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        parent[find(a)] = find(b)

    rows = df.reset_index(drop=True)
    for _, r in rows.iterrows():
        if r.duplicate_of and r.duplicate_of in parent:
            union(r.report_id, r.duplicate_of)
    texts = rows.norm_text.fillna("").tolist()
    sim = np.zeros((len(rows), len(rows)))
    if len(rows) > 1 and any(texts):
        try:
            tf = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4)).fit_transform(texts)
            sim = cosine_similarity(tf)
        except ValueError:
            pass
    for i in range(len(rows)):
        for j in range(i + 1, len(rows)):
            a, b = rows.iloc[i], rows.iloc[j]
            if a.dma_resolved is None or a.dma_resolved != b.dma_resolved:
                continue
            gap = abs((a.ts - b.ts).total_seconds())
            if sim[i, j] >= 0.6 and gap <= 7200:
                union(a.report_id, b.report_id)
            elif a.issue == b.issue and a.issue != "other" and a.channel == b.channel == "social" and gap <= 1800:
                union(a.report_id, b.report_id)
    return pd.Series([find(i) for i in ids], index=df.index)


def run(state: WorldState) -> dict[str, RoleOutput]:
    df = enrich(state)
    recent = df[df.ts > state.as_of - WINDOW] if len(df) else df
    out = {}
    for dma in state.dma_master.dma_id:
        r = recent[recent.dma_resolved == dma] if len(recent) else recent
        ctx = df[(df.dma_resolved == dma) & (df.ts > state.as_of - pd.Timedelta(hours=24))] if len(df) else df
        out[dma] = _assess(dma, r, ctx, df)
    return out


def _assess(dma: str, r: pd.DataFrame, ctx: pd.DataFrame, all_df: pd.DataFrame) -> RoleOutput:
    if r.empty:
        notes = [f"{len(ctx)} report(s) in the last 24 h, none in the last 6 h."] if len(ctx) else []
        return RoleOutput(role="reports", dma_id=dma, score=0.0, confidence=0.8, notes=notes,
                          evidence=[Evidence(label="reports in the last 6 h", value=0, source="citizen_reports",
                                             field="unique_complaints")])
    raw = len(r)
    clusters = r.groupby("cluster_id")
    weights = [max(CHANNEL_WEIGHT.get(c, 0.4) for c in g.channel) + (0.1 if g.lat.notna().any() else 0.0)
               for _, g in clusters]
    uniq = len(weights)
    score = min(1.0, sum(weights) / 4)
    social = int((r.channel == "social").sum())
    confidence = 0.8 * (0.5 if social / raw > 0.6 else 1.0) + (0.1 if r.channel.nunique() >= 2 else 0.0)
    span = int((r.ts.max() - r.ts.min()).total_seconds() // 60)
    no_hint = int(r.dma_id_hint.isna().sum())
    fixed = int(((r.language_detected != r.language) & ~((r.language == "mixed") & (r.language_detected == "bn"))).sum())
    patterns = []
    if uniq >= 2:
        patterns.append("report_cluster")
    if raw / uniq >= 2 and social / raw > 0.6:
        patterns.append("viral_repetition")
    issues = r.issue.value_counts()
    ts = r.ts.max().strftime("%Y-%m-%dT%H:%M:%SZ")
    label = (f"{raw} reports in {span} min -> {uniq} unique complaints; {social} of {raw} from social media; "
             f"{no_hint} had no area hint (mapped by landmark or location)")
    evidence = [
        Evidence(label=label, value=uniq, ts=ts, source="citizen_reports", field="unique_complaints"),
        Evidence(label="complaint types", value=", ".join(f"{k} x{v}" for k, v in issues.items()), ts=ts,
                 source="citizen_reports", field="issue_type"),
        Evidence(label="channels", value=", ".join(sorted(r.channel.unique())), ts=ts, source="citizen_reports",
                 field="channel"),
        Evidence(label="language labels corrected (e.g. Banglish marked as en)", value=fixed, ts=ts,
                 source="citizen_reports", field="language"),
    ]
    notes = []
    if "viral_repetition" in patterns:
        notes.append(f"Many near-identical social posts ({raw} reports, {uniq} unique): treated as one signal, not {raw}.")
    amb = int((all_df.resolve_method == "ambiguous_location").sum()) if len(all_df) else 0
    if amb:
        notes.append(f"{amb} report(s) mention an ambiguous place (e.g. 'Mirpur' alone) and need manual review.")
    return RoleOutput(role="reports", dma_id=dma, score=round(score, 3), confidence=round(min(confidence, 1.0), 3),
                      patterns=patterns, evidence=evidence, notes=notes)
