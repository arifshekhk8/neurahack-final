"""Task 12: English evidence card, Bangla alert, number guard and LLM fallback."""
from __future__ import annotations

import dataclasses
from types import SimpleNamespace

import pytest

from conftest import item
from nrw import explain
from nrw.contracts import QueueItem

BN_DIGITS = set("০১২৩৪৫৬৭৮৯")


@pytest.fixture
def sample_items(queue_sample):
    return [QueueItem(**i) for i in queue_sample["items"]]


@pytest.fixture
def gul(sample_items):
    return next(i for i in sample_items if i.dma_id == "DMA-GUL-014")


def _client(reply: str):
    msg = SimpleNamespace(content=[SimpleNamespace(type="text", text=reply)])
    return SimpleNamespace(messages=SimpleNamespace(create=lambda **kw: msg))


def test_card_numbers_from_evidence(gul):
    card = explain.card_en(gul)
    for s in ("21.5", "18.2", "WO-8831", "DMA-GUL-014", "Rank #2"):
        assert s in card
    assert ("REVIEW REQUIRED" in card) == gul.review_required
    review = gul.model_copy(update={"review_required": True})
    assert "REVIEW REQUIRED" in explain.card_en(review)


def test_card_on_live_pipeline(result):
    g = item(result, "DMA-GUL-014")
    card = explain.card_en(g)
    assert "21.5" in card and "Suggested only" in card and "Humans decide" in card
    assert ("REVIEW REQUIRED" in card) == g.review_required


def test_card_shows_frozen_view(gul):
    stale = gul.model_copy(update={"frozen_since": "2025-12-01T14:32:00Z", "caveats": ["pressure feed stale"],
                                   "confidence_band": "low", "review_required": True})
    card = explain.card_en(stale)
    assert "14:32 UTC (20:32 local)" in card and "pressure feed stale" in card


def test_bangla_alert(gul, result):
    for it in (gul, item(result, "DMA-GUL-014")):
        bn = explain.alert_bn(it)
        assert "DMA-GUL-014" in bn
        assert BN_DIGITS & set(bn)
        assert explain.BAND_BN[it.confidence_band] in bn


def test_banned_words_absent(sample_items, result):
    risky = sample_items[0].model_copy(update={
        "patterns": ["illegal_connection_review"], "caveats": ["not a confirmed leak; no theft finding"]})
    for it in [*sample_items, *result.items, risky]:
        for text in (explain.card_en(it), explain.alert_bn(it)):
            low = text.lower()
            assert not [w for w in explain.BANNED_WORDS if w in low], text


def test_number_guard(gul):
    assert explain.number_guard("night flow up 99%", gul) is False
    assert explain.number_guard("night flow 21.5 kL/h", gul) is True
    assert explain.number_guard("রাতে প্রবাহ ২১.৫", gul) is True
    assert explain.number_guard("রাতে প্রবাহ ৯৯৯", gul) is False


def test_no_key_uses_template(gul, settings, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    on = dataclasses.replace(settings, llm_enabled=True)
    assert explain.llm_text(gul, on)[1] == "template"
    assert explain.llm_text(gul, dataclasses.replace(settings, llm_enabled=False), client=_client("ok"))[1] == "template"


def test_invented_number_falls_back(gul, settings):
    on = dataclasses.replace(settings, llm_enabled=True)
    text, src = explain.llm_text(gul, on, client=_client("Night flow is up 999% [night_flow_kl_h]."))
    assert src == "template" and text == explain.card_en(gul)


def test_banned_llm_reply_falls_back(gul, settings):
    on = dataclasses.replace(settings, llm_enabled=True)
    bad = gul.model_copy(update={"rank": 3})
    assert explain.llm_text(bad, on, client=_client("Likely theft at 21.5 kL/h."))[1] == "template"


def test_good_llm_reply_used(gul, settings):
    on = dataclasses.replace(settings, llm_enabled=True)
    good = gul.model_copy(update={"rank": 4})
    reply = "Suspected loss: night flow 21.5 kL/h vs 18.2 [night_flow_kl_h]; needs verification."
    assert explain.llm_text(good, on, client=_client(reply)) == (reply, "llm")


def test_client_error_falls_back(gul, settings):
    def boom(**kw):
        raise TimeoutError("8 s")
    on = dataclasses.replace(settings, llm_enabled=True)
    err = gul.model_copy(update={"rank": 5})
    client = SimpleNamespace(messages=SimpleNamespace(create=boom))
    assert explain.llm_text(err, on, client=client)[1] == "template"


ALL_PATTERNS = {"physical_loss_suspected", "night_flow_drift", "billing_artifact", "demand_surge", "recently_normalised",
                "unusual_pattern", "pressure_drop", "aged_work_order", "demand_driven_pressure", "report_cluster",
                "viral_repetition"}


def test_every_role_pattern_has_bangla_and_english(gul):
    assert ALL_PATTERNS <= set(explain.PATTERN_BN) and ALL_PATTERNS <= set(explain.PATTERN_EN)
    bn = explain.alert_bn(gul.model_copy(update={"patterns": sorted(ALL_PATTERNS)}))
    for english in ("aged work order", "viral repetition", "recently normalised", "demand driven"):
        assert english not in bn


def test_banglish_alert(gul, result):
    """Recommended in the brief: a Banglish (Bangla in Latin letters) alert sample."""
    for it in (gul, item(result, "DMA-GUL-014")):
        txt = explain.alert_banglish(it)
        assert "DMA-GUL-014" in txt and "panir" in txt and "astha" in txt
        assert not any("ঀ" <= ch <= "৿" for ch in txt)          # Latin letters only
        assert not [w for w in explain.BANNED_WORDS if w in txt.lower()]
        assert explain.number_guard(txt, it)                               # every number comes from the item


def test_llm_request_uses_low_effort_and_room_to_answer(gul, settings):
    """Haiku 5.5 thinks by default; with a small max_tokens it spent everything on thinking and returned no text."""
    seen = {}
    msg = SimpleNamespace(content=[SimpleNamespace(type="text", text="Suspected loss at 21.5 kL/h [night_flow_kl_h].")],
                          stop_reason="end_turn")
    client = SimpleNamespace(messages=SimpleNamespace(create=lambda **kw: seen.update(kw) or msg))
    on = dataclasses.replace(settings, llm_enabled=True)
    assert explain.llm_text(gul.model_copy(update={"rank": 6}), on, client=client)[1] == "llm"
    assert seen["output_config"] == {"effort": "low"} and seen["max_tokens"] >= 2000


def test_failed_llm_reply_is_not_cached(gul, settings):
    """A thinking-only (empty) reply falls back to the template, and the next click tries Claude again."""
    on = dataclasses.replace(settings, llm_enabled=True)
    it = gul.model_copy(update={"rank": 7})
    empty = SimpleNamespace(content=[SimpleNamespace(type="thinking", thinking="")], stop_reason="max_tokens")
    bad = SimpleNamespace(messages=SimpleNamespace(create=lambda **kw: empty))
    assert explain.llm_text(it, on, client=bad)[1] == "template"
    assert explain.llm_text(it, on, client=_client("Suspected loss: 21.5 kL/h [night_flow_kl_h]."))[1] == "llm"


def test_rejected_reply_is_retried_once(gul, settings):
    """Claude sometimes computes a new number (e.g. a difference); the guard rejects it and we ask once more."""
    replies = iter(["Night flow rose by 3.12 kL/h [night_flow_kl_h].", "Night flow 21.5 vs 18.2 kL/h [night_flow_kl_h]."])
    calls = []

    def create(**kw):
        calls.append(kw)
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=next(replies))], stop_reason="end_turn")

    on = dataclasses.replace(settings, llm_enabled=True)
    text, src = explain.llm_text(gul.model_copy(update={"rank": 8}), on,
                                 client=SimpleNamespace(messages=SimpleNamespace(create=create)))
    assert src == "llm" and "21.5" in text and len(calls) == 2
