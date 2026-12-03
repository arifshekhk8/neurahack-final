"""Claude helpers for the day: one call, many rows in parallel, or the Message Batches API (half price).

Quick use in Python / a notebook:
    from toolkit.llm import ask
    print(ask("Summarise this problem statement in 5 bullets: ..."))

Label rows of a CSV (JSON answers, cached to a .jsonl file so reruns skip finished rows):
    python -m toolkit.llm ping
    python -m toolkit.llm classify --input data/dev.csv --id-col id --text-col text \
        --labels "spam,ham" --prompt prompts/classify.md --out artifacts/llm/dev_opus.jsonl --limit 20
    python -m toolkit.llm classify ... --dry-run          # print the request, call nothing, spend nothing
    python -m toolkit.llm batch-submit ... --tag test_v1  # same arguments; 50% cheaper, minutes to hours
    python -m toolkit.llm batch-collect --tag test_v1 --out artifacts/llm/test_v1.jsonl

Rules: test rows may be sent for PREDICTION only, never used to train or tune (no pseudo-labelling).
Every call costs money: check the cost line printed at the end, and run --limit 20 on dev data first.
The API key is read from .env (ANTHROPIC_API_KEY); never hard-code it.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import threading
import time
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL = "claude-opus-5-5"
# $ per million tokens (input, output). Cache reads cost 0.1x input, cache writes 1.25x input; Batch API halves everything.
PRICES = {"claude-opus-5-5": (4.0, 20.0), "claude-sonnet-5-5": (2.0, 10.0), "claude-haiku-5-5": (0.10, 0.50),
          "claude-fable-5-2": (8.0, 40.0)}
FALLBACK_BETA = "server-side-fallback-2026-07-01"


def get_client(max_retries: int = 4):
    import anthropic
    load_dotenv(ROOT / ".env")
    return anthropic.Anthropic(max_retries=max_retries)


class Cost:
    """Running token and dollar tally (thread-safe)."""

    def __init__(self, model: str, batch: bool = False):
        self.model, self.batch, self.lock = model, batch, threading.Lock()
        self.inp = self.out = self.cread = self.cwrite = self.calls = 0

    def add(self, usage) -> None:
        with self.lock:
            self.calls += 1
            self.inp += usage.input_tokens or 0
            self.out += usage.output_tokens or 0
            self.cread += getattr(usage, "cache_read_input_tokens", 0) or 0
            self.cwrite += getattr(usage, "cache_creation_input_tokens", 0) or 0

    def dollars(self) -> float:
        pi, po = PRICES.get(self.model, (4.0, 20.0))
        d = (self.inp * pi + self.cread * pi * 0.1 + self.cwrite * pi * 1.25 + self.out * po) / 1e6
        return d * (0.5 if self.batch else 1.0)

    def __str__(self) -> str:
        return (f"{self.calls} calls | input {self.inp:,} + cache read {self.cread:,} + cache write {self.cwrite:,} | "
                f"output {self.out:,} | ≈ ${self.dollars():.2f}{' (batch price)' if self.batch else ''}")


def build_params(system: str, user: str, model: str = DEFAULT_MODEL, max_tokens: int = 4096,
                 effort: str = "low", schema: dict | None = None) -> dict:
    """One request. The system prompt is marked for caching, so repeated rows pay ~10% for it."""
    output_config: dict = {"effort": effort}
    if schema:
        output_config["format"] = {"type": "json_schema", "schema": schema}
    return {
        "model": model,
        "max_tokens": max_tokens,
        "system": [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
        "messages": [{"role": "user", "content": user}],
        "output_config": output_config,
    }


def text_of(msg) -> str:
    return next((b.text for b in msg.content if b.type == "text"), "")


def call(client, params: dict, cost: Cost | None = None, fallback: bool = True):
    """Send one request. With fallback=True a safety decline is retried server-side on another model."""
    if fallback:
        msg = client.beta.messages.create(betas=[FALLBACK_BETA], fallbacks="default", **params)
    else:
        msg = client.messages.create(**params)
    if cost is not None:
        cost.add(msg.usage)
    return msg


def ask(prompt: str, system: str = "You are a precise, concise assistant.", model: str = DEFAULT_MODEL,
        effort: str = "medium", max_tokens: int = 16000) -> str:
    """One-off question -> answer text."""
    client = get_client()
    msg = call(client, build_params(system, prompt, model, max_tokens, effort))
    if msg.stop_reason == "refusal":
        return f"[refused: {getattr(msg.stop_details, 'category', None)}]"
    return text_of(msg)


# ---------- row-wise labelling ----------

def label_schema(labels: list[str]) -> dict:
    return {
        "type": "object",
        "properties": {
            "label": {"type": "string", "enum": labels},
            "confidence": {"type": "number"},
            "reason": {"type": "string"},
        },
        "required": ["label", "confidence", "reason"],
        "additionalProperties": False,
    }


def load_prompt(path: str, labels: list[str]) -> str:
    return Path(path).read_text().replace("{labels}", ", ".join(labels))


def parse_answer(msg) -> dict:
    if msg.stop_reason == "refusal":
        return {"label": None, "confidence": None, "reason": "refusal", "error": "refusal"}
    try:
        return json.loads(text_of(msg))
    except json.JSONDecodeError:
        return {"label": None, "confidence": None, "reason": text_of(msg)[:200], "error": f"unparsed ({msg.stop_reason})"}


def done_ids(out: Path) -> set:
    if not out.exists():
        return set()
    return {str(json.loads(l)["id"]) for l in out.read_text().splitlines() if l.strip()}


def rows_from_args(a) -> tuple[pd.DataFrame, list[str], str, dict]:
    df = pd.read_csv(a.input)
    if a.limit:
        df = df.head(a.limit)
    labels = [s.strip() for s in a.labels.split(",")]
    system = load_prompt(a.prompt, labels)
    return df, labels, system, label_schema(labels)


def cmd_classify(a) -> None:
    df, labels, system, schema = rows_from_args(a)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    skip = done_ids(out)
    todo = df[~df[a.id_col].astype(str).isin(skip)]
    print(f"{len(df):,} rows, {len(skip):,} already answered, {len(todo):,} to send | model {a.model}, effort {a.effort}")
    if a.dry_run:
        if len(todo):
            p = build_params(system, str(todo.iloc[0][a.text_col]), a.model, a.max_tokens, a.effort, schema)
            p["messages"][0]["content"] = "<first row text, not printed>"
            print(json.dumps(p, indent=2, ensure_ascii=False)[:4000])
        print("dry run: nothing sent")
        return
    client, cost, lock = get_client(), Cost(a.model), threading.Lock()

    def work(row):
        msg = call(client, build_params(system, str(row[a.text_col]), a.model, a.max_tokens, a.effort, schema), cost, fallback=not a.no_fallback)
        rec = {"id": row[a.id_col], **parse_answer(msg), "model": msg.model, "stop_reason": msg.stop_reason}
        with lock, out.open("a") as f:
            f.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
        return rec

    t0, n_err = time.time(), 0
    with cf.ThreadPoolExecutor(a.workers) as ex:
        futs = [ex.submit(work, r) for _, r in todo.iterrows()]
        for i, fu in enumerate(cf.as_completed(futs), 1):
            try:
                if fu.result().get("error"):
                    n_err += 1
            except Exception as e:  # network / API error after SDK retries: leave the row for a rerun
                n_err += 1
                print("error:", type(e).__name__, str(e)[:200])
            if i % 50 == 0 or i == len(futs):
                print(f"  {i:,}/{len(futs):,} | {time.time()-t0:.0f}s | {cost}", flush=True)
    print(f"done: {out} | problems: {n_err} | {cost}")


def cmd_batch_submit(a) -> None:
    from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
    from anthropic.types.messages.batch_create_params import Request
    df, labels, system, schema = rows_from_args(a)
    reqs = [Request(custom_id=str(r[a.id_col]), params=MessageCreateParamsNonStreaming(
        **build_params(system, str(r[a.text_col]), a.model, a.max_tokens, a.effort, schema))) for _, r in df.iterrows()]
    if a.dry_run:
        print(f"dry run: would submit {len(reqs):,} requests in {(len(reqs)-1)//a.chunk+1} batch(es)")
        return
    client, ids = get_client(), []
    for i in range(0, len(reqs), a.chunk):
        b = client.messages.batches.create(requests=reqs[i:i + a.chunk])
        ids.append(b.id)
        print("submitted", b.id, b.processing_status, len(reqs[i:i + a.chunk]), "requests")
    rec = ROOT / "artifacts" / "llm" / f"batches_{a.tag}.json"
    rec.parent.mkdir(parents=True, exist_ok=True)
    rec.write_text(json.dumps({"tag": a.tag, "model": a.model, "batch_ids": ids, "n": len(reqs), "submitted": time.strftime("%Y-%m-%d %H:%M:%S")}, indent=2))
    print("batch ids saved to", rec)


def cmd_batch_collect(a) -> None:
    rec = json.loads((ROOT / "artifacts" / "llm" / f"batches_{a.tag}.json").read_text())
    client, cost = get_client(), Cost(rec["model"], batch=True)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    for bid in rec["batch_ids"]:
        b = client.messages.batches.retrieve(bid)
        print(bid, b.processing_status, b.request_counts)
        if b.processing_status != "ended":
            print("not finished yet; run batch-collect again later")
            return
    n = bad = 0
    with out.open("w") as f:
        for bid in rec["batch_ids"]:
            for r in client.messages.batches.results(bid):  # results come in any order: key by custom_id
                if r.result.type == "succeeded":
                    cost.add(r.result.message.usage)
                    ans = parse_answer(r.result.message)
                else:
                    ans = {"label": None, "confidence": None, "reason": r.result.type, "error": r.result.type}
                bad += bool(ans.get("error"))
                f.write(json.dumps({"id": r.custom_id, **ans}, ensure_ascii=False) + "\n")
                n += 1
    print(f"wrote {n:,} answers to {out} | problems: {bad} | {cost}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("ping", help="one tiny call to check the key and model")

    def rows_args(p):
        p.add_argument("--input", required=True)
        p.add_argument("--id-col", default="id")
        p.add_argument("--text-col", default="text")
        p.add_argument("--labels", required=True, help="comma-separated label names")
        p.add_argument("--prompt", default=str(ROOT / "prompts" / "classify.md"))
        p.add_argument("--model", default=DEFAULT_MODEL)
        p.add_argument("--effort", default="low", choices=["low", "medium", "high", "xhigh", "max"])
        p.add_argument("--max-tokens", type=int, default=4096)
        p.add_argument("--limit", type=int, default=0)
        p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("classify")
    rows_args(p)
    p.add_argument("--out", required=True)
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--no-fallback", action="store_true")
    p = sub.add_parser("batch-submit")
    rows_args(p)
    p.add_argument("--tag", required=True)
    p.add_argument("--chunk", type=int, default=10_000)
    p = sub.add_parser("batch-collect")
    p.add_argument("--tag", required=True)
    p.add_argument("--out", required=True)
    a = ap.parse_args()

    if a.cmd == "ping":
        cost = Cost(DEFAULT_MODEL)
        msg = call(get_client(), build_params("Reply with one word.", "Say OK.", max_tokens=1024), cost)
        print(repr(text_of(msg)), "| model:", msg.model, "| stop:", msg.stop_reason, "|", cost)
    elif a.cmd == "classify":
        cmd_classify(a)
    elif a.cmd == "batch-submit":
        cmd_batch_submit(a)
    else:
        cmd_batch_collect(a)


if __name__ == "__main__":
    main()
