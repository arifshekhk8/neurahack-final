"""Evidence card (EN), Bangla alert, optional Claude wording with a number guard and template fallback (Task 12). ARCHITECTURE.md §12."""
from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import datetime, timedelta

BANNED_WORDS: tuple[str, ...] = ("theft", "illegal", "fraud", "stolen", "culprit", "confirmed leak",
                                 "চুরি", "অবৈধ", "জালিয়াতি")

_SAFE = (("illegal_connection_review", "connection review (category only)"),
         ("illegal connection", "connection review"), ("confirmed leak", "suspected loss"),
         ("illegal", "unauthorised (needs verification)"), ("theft", "suspected loss"), ("stolen", "unaccounted"),
         ("fraud", "unusual pattern"), ("culprit", "possible cause"))

PATTERN_EN = {
    "physical_loss_suspected": "suspected physical loss",
    "physical_leak_onset": "suspected leak onset (needs verification)",
    "night_flow_drift": "night-flow uplift",
    "report_cluster": "report cluster",
    "billing_artifact": "billing artifact (not a loss)",
    "billing_batch_artifact": "billing batch artifact (not a loss)",
    "demand_surge": "demand surge",
    "heat_demand_surge": "heat-driven demand surge",
    "pressure_drop": "pressure drop",
    "unusual_pattern": "unusual pattern",
    "aged_work_order": "work order open a long time",
    "demand_driven_pressure": "demand-driven pressure dip",
    "recently_normalised": "back to normal after a suspected loss",
    "viral_repetition": "viral repetition of one complaint",
    "illegal_connection_review": "connection review (category only)",
}
PATTERN_BN = {
    "physical_loss_suspected": "সম্ভাব্য পানি অপচয়",
    "physical_leak_onset": "সম্ভাব্য লিক শুরু (যাচাই প্রয়োজন)",
    "night_flow_drift": "রাতের প্রবাহ বৃদ্ধি",
    "report_cluster": "একই এলাকা থেকে একাধিক অভিযোগ",
    "billing_artifact": "বিলিং-জনিত হিসাবের গরমিল (অপচয় নয়)",
    "billing_batch_artifact": "বিলিং-জনিত হিসাবের গরমিল (অপচয় নয়)",
    "demand_surge": "চাহিদা বৃদ্ধি",
    "heat_demand_surge": "গরমে চাহিদা বৃদ্ধি",
    "pressure_drop": "পানির চাপ কমে যাওয়া",
    "unusual_pattern": "অস্বাভাবিক ধরন",
    "aged_work_order": "অনেক দিন ধরে খোলা কাজের আদেশ",
    "demand_driven_pressure": "চাহিদার কারণে পানির চাপ কমা",
    "recently_normalised": "সম্ভাব্য অপচয়ের পর প্রবাহ আবার স্বাভাবিক",
    "viral_repetition": "সামাজিক মাধ্যমে একই অভিযোগের পুনরাবৃত্তি",
    "illegal_connection_review": "সংযোগ পর্যালোচনা (শুধু শ্রেণি)",
}
BAND_BN = {"high": "উচ্চ", "medium": "মাঝারি", "low": "কম"}
IMPACT_FIELDS = {"critical_sites_score", "name", "population_est", "sla_hours_remaining"}

_BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
_ASCII_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_NUM = re.compile(r"\d+(?:\.\d+)?")

SYSTEM_PROMPT = (
    "You write a short operator note (3-5 sentences, plain English) for a water utility control room. "
    "Input: one queue item as JSON. Rules: use only numbers that appear in the JSON, copied exactly; never calculate "
    "new numbers (no differences, sums, ratios or percentages that are not already in the JSON); cite the field "
    "names you rely on in brackets; say 'suspected loss', 'needs verification' or 'unusual pattern'; never claim a "
    "leak is confirmed and never mention theft, fraud or illegal use; the system only suggests, a human coordinator "
    "decides and assigns crews; mention review_required and any caveat about stale or missing data. data_as_of only lists the latest record "
    "of each kind; it does not mean a feed is late - only the caveats say whether data is stale. Plain text, no "
    "markdown.")

_cache: dict[tuple[str, str], tuple[str, str]] = {}


def _scrub(text: str) -> str:
    for bad, good in _SAFE:
        text = re.sub(re.escape(bad), good, text, flags=re.IGNORECASE)
    return text


def _fmt(v) -> str:
    if v is None:
        return "n/a"
    if isinstance(v, float):
        return f"{v:.10g}"
    return str(v)


def _bn(s) -> str:
    return _fmt(s).translate(_BN_DIGITS)


def _local(ts: str | None) -> str:
    """'2025-12-01T14:32:00Z' -> '14:32 UTC (20:32 local)'."""
    if not ts:
        return ""
    try:
        t = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return ts
    return f"{t:%H:%M} UTC ({t + timedelta(hours=6):%H:%M} local)"


def _ev(item, field: str = None, label: str = None):
    for e in item.evidence:
        if (field and e.field == field) or (label and label in e.label.lower()):
            return e
    return None


def _ev_text(e) -> str:
    if e.field in ("critical_sites_score", "name") or isinstance(e.value, str) and e.unit == "" and e.baseline is None \
            and not re.search(r"\d", e.value):
        return e.label if e.field != "name" else f"{e.label}: {e.value}"
    s = f"{e.label}: {_fmt(e.value)}{(' ' + e.unit) if e.unit else ''}"
    if e.baseline is not None:
        s += f" vs baseline {_fmt(e.baseline)}"
    return s


def _patterns(item, table: dict) -> list[str]:
    return [table.get(p, p.replace("_", " ")) for p in item.patterns]


def card_en(item) -> str:
    """Template evidence card. Every number comes from the item's own fields."""
    head = (f"PRIORITY CASE: {item.dma_id} ({item.dma_name}) | Rank #{item.rank} | "
            f"Confidence: {item.confidence_band} ({item.confidence:.2f})")
    if item.review_required:
        head += " | REVIEW REQUIRED"
    main = [e for e in item.evidence if e.field not in IMPACT_FIELDS and e.field != "apparent_loss_excess_kl_day"]
    impact = [e for e in item.evidence if e.field in IMPACT_FIELDS]
    excess = _ev(item, field="apparent_loss_excess_kl_day")
    if excess is not None:
        impact.insert(0, excess)
    lines = [head,
             "Pattern: " + (" + ".join(_patterns(item, PATTERN_EN)) or "no unusual pattern"),
             "Evidence: " + ("; ".join(_ev_text(e) for e in main[:6]) or "no evidence rows"),
             "Impact: " + ("; ".join(_ev_text(e) for e in impact) or "not estimated")]
    crew = item.crew_plan or "no crew suggested"
    lines.append(f"Next step: {item.next_step or 'needs verification'}. Crew: {crew}. "
                 "Suggested only; a coordinator assigns.")
    caveats = list(item.caveats)
    if item.frozen_since:
        caveats.append(f"view frozen at {_local(item.frozen_since)}")
    if item.fallback:
        caveats.append("fallback ranker in use; every item needs human review")
    lines.append("Caveat: " + ("; ".join(caveats) or "none"))
    if item.conflicts or item.alternatives:
        lines.append(f"Signals disagree: {'; '.join(item.conflicts) or 'none'} | "
                     f"Alternatives considered: {'; '.join(item.alternatives) or 'none'}")
    if item.rules_fired:
        lines.append("Rules fired: " + ", ".join(item.rules_fired))
    lines.append("Humans decide: " + ("; ".join(item.human_decides) or "whether to act on this case") + ".")
    return _scrub("\n".join(lines))


def alert_bn(item) -> str:
    """Bangla alert in the style of the brief's sample, with Bangla digits and the confidence word."""
    parts = []
    pats = _patterns(item, PATTERN_BN)
    parts.append(f"{item.dma_name} ({item.dma_id}) এলাকায় " +
                 (f"{' ও '.join(pats)} দেখা যাচ্ছে।" if pats else "এখন কোনো অস্বাভাবিক ধরন দেখা যাচ্ছে না।"))
    nf = _ev(item, field="night_flow_kl_h")
    if nf is not None and isinstance(nf.value, (int, float)) and nf.baseline:
        m = re.search(r"([+-]?\d+(?:\.\d+)?)%", nf.label)
        pct = m.group(1).lstrip("+") if m else f"{100 * (nf.value - nf.baseline) / nf.baseline:.0f}"
        word = "বেশি" if not pct.startswith("-") else "কম"
        parts.append(f"রাতে পানির প্রবাহ স্বাভাবিকের চেয়ে {_bn(pct.lstrip('-'))}% {word} "
                     f"({_bn(nf.value)} বনাম {_bn(nf.baseline)} কিলোলিটার/ঘণ্টা)।")
    loss = _ev(item, field="apparent_loss_kl_day")
    if loss is not None and loss.value is not None:
        parts.append(f"আজ হিসাববহির্ভূত পানির পরিমাণ {_bn(loss.value)} কিলোলিটার/দিন"
                     + (f" (স্বাভাবিক {_bn(loss.baseline)})।" if loss.baseline is not None else "।"))
    rep = _ev(item, label="report")
    if rep is not None and rep.value not in (None, "", 0):
        parts.append(f"সাম্প্রতিক সময়ে {_bn(rep.value)}টি আলাদা অভিযোগ এসেছে।")
    if item.frozen_since:
        parts.append(f"সেন্সরের তথ্য {_bn(_local(item.frozen_since).split(' UTC')[0])} UTC থেকে আপডেট হয়নি।")
    if item.caveats:
        parts.append(f"{_bn(len(item.caveats))}টি সতর্কতা আছে: কিছু তথ্য দেরিতে, অসম্পূর্ণ বা পাওয়া যায়নি।")
    if item.conflicts:
        parts.append("বিভিন্ন সংকেতের মধ্যে অমিল আছে।")
    parts.append(f"তাই এই মূল্যায়নের ওপর আস্থা {BAND_BN.get(item.confidence_band, item.confidence_band)} "
                 f"({_bn(f'{item.confidence:.2f}')})।")
    step = (item.next_step or "").lower()
    if "acoustic" in step:
        nxt = "শব্দ শনাক্তকারী যন্ত্র দিয়ে পাইপে লিক আছে কি না যাচাই করতে মাঠে দল পাঠানো"
    elif "monitor" in step or "no field action" in step:
        nxt = "নজর রাখা; এখন মাঠে দল পাঠানোর দরকার নেই"
    else:
        nxt = "মাঠে গিয়ে বিষয়টি যাচাই করা"
    parts.append(f"পরবর্তী নিরাপদ পদক্ষেপ হলো {nxt}। এটি শুধু পরামর্শ; সিদ্ধান্ত নেবেন দায়িত্বপ্রাপ্ত সমন্বয়ক।")
    if item.review_required:
        parts.append("মানুষের পর্যালোচনা প্রয়োজন।")
    return _scrub(" ".join(parts))


BAND_BANGLISH = {"high": "beshi", "medium": "majhari", "low": "kom"}


def alert_banglish(item) -> str:
    """Banglish alert (Bangla written in Latin letters, as many people text it). Numbers come only from the item."""
    parts = [f"{item.dma_name} ({item.dma_id}) elakay:"]
    nf = _ev(item, field="night_flow_kl_h")
    if nf is not None and isinstance(nf.value, (int, float)) and nf.baseline:
        m = re.search(r"([+-]?\d+(?:\.\d+)?)%", nf.label)
        pct = m.group(1).lstrip("+") if m else None
        more = "beshi" if not (pct or "").startswith("-") else "kom"
        parts.append(f"raate panir probaho shabhabik er cheye {pct.lstrip('-') + '% ' if pct else ''}{more} "
                     f"({_fmt(nf.value)} vs {_fmt(nf.baseline)} kL/h).")
    rep = _ev(item, field="unique_complaints")
    if rep is not None and rep.value not in (None, "", 0):
        parts.append(f"Shesh koyek ghontay {_fmt(rep.value)} ta alada obhijog esheche.")
    if "billing_artifact" in item.patterns:
        parts.append("Eta billing er hishab er bhul, panir opochoy na.")
    if item.frozen_since:
        parts.append(f"Pressure sensor er data {_local(item.frozen_since).split(' UTC')[0]} UTC theke update hoyni.")
    if item.conflicts:
        parts.append("Bivinno shonket er moddhe mil nei.")
    parts.append(f"Tai ei mullayon e astha {BAND_BANGLISH.get(item.confidence_band, item.confidence_band)} "
                 f"({item.confidence:.2f}).")
    step = (item.next_step or "").lower()
    if "acoustic" in step:
        nxt = "acoustic crew pathiye pipe e leak ache kina jachai kora"
    elif "verify" in step:
        nxt = "age phone kore obhijog jachai kora, tarpor dorkar hole team pathano"
    elif "meter" in step or "billing" in step:
        nxt = "meter o billing er data check kora"
    elif "monitor" in step or "no field action" in step:
        nxt = "nojor rakha; ekhon team pathanor dorkar nei"
    else:
        nxt = "mathe giye bishoyta jachai kora"
    parts.append(f"Porer nirapod podokkhep: {nxt}. Eta shudhu poramorsho; siddhanto neben coordinator.")
    if item.review_required:
        parts.append("Manush er review dorkar.")
    return _scrub(" ".join(parts))


def _numbers(text: str) -> list[str]:
    text = text.translate(_ASCII_DIGITS)
    text = re.sub(r"(?<=\d),(?=\d{3})", "", text)
    return _NUM.findall(text)


def _allowed(item) -> set[float]:
    data = item.model_dump(exclude={"roles"}) if hasattr(item, "model_dump") else dict(item)
    return {float(n) for n in _numbers(json.dumps(data, ensure_ascii=False, default=str))}


def number_guard(text: str, item) -> bool:
    """True only if every number in the text (Bangla digits too) appears in the item, allowing display rounding."""
    allowed = _allowed(item)
    for n in _numbers(text):
        v = float(n)
        places = len(n.split(".")[1]) if "." in n else 0
        if not any(abs(round(a, places) - v) < 1e-9 for a in allowed):
            return False
    return True


def _log(result: str, **fields) -> None:
    try:
        from nrw.observability import log_event
        log_event("llm_call", result=result, **fields)
    except Exception:
        pass


def _invented(text: str, item) -> list[str]:
    allowed = _allowed(item)
    return [n for n in _numbers(text)
            if not any(abs(round(a, len(n.split(".")[1]) if "." in n else 0) - float(n)) < 1e-9 for a in allowed)]


def llm_text(item, settings, client=None) -> tuple[str, str]:
    """(text, source): Claude wording when enabled and it passes the guards, else the template card."""
    template = card_en(item)
    try:
        from nrw import faults
        llm_down = "llm" in faults.active()
    except Exception:
        llm_down = False
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not getattr(settings, "llm_enabled", False) or llm_down or (client is None and not key):
        return template, "template"
    payload = item.model_dump_json(exclude={"roles"})
    ck = (item.dma_id, hashlib.sha1(payload.encode()).hexdigest())
    if ck in _cache:
        return _cache[ck]
    if client is None:
        import anthropic
        client = anthropic.Anthropic(api_key=key, timeout=20.0, max_retries=0)
    for attempt in (1, 2):   # one retry: Claude occasionally computes a number that is not in the evidence
        try:
            # Claude Haiku 5.5 thinks by default (effort "medium"); low effort keeps the note quick and cheap, and
            # max_tokens leaves room for the answer after the thinking (a small cap returned thinking only).
            msg = client.messages.create(model=settings.llm_model, max_tokens=2000, system=SYSTEM_PROMPT,
                                         output_config={"effort": "low"},
                                         messages=[{"role": "user", "content": payload}])
            text = "".join(getattr(b, "text", "") for b in msg.content if getattr(b, "type", "text") == "text").strip()
        except Exception as e:
            _log("error", attempt=attempt, error=type(e).__name__)
            return template, "template"
        banned = [w for w in BANNED_WORDS if w in text.lower()]
        invented = _invented(text, item) if text else []
        if text and not banned and not invented:
            _log("ok", attempt=attempt)
            _cache[ck] = (text, "llm")
            return _cache[ck]
        _log("empty" if not text else "rejected", attempt=attempt, invented_numbers=invented[:5], banned_words=banned)
    return template, "template"   # not cached: the next click tries again
