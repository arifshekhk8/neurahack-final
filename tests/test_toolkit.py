"""Smoke tests: every tool runs end to end on tiny synthetic data, with no network and no API calls.
Run:  .venv/bin/python -m pytest -q
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable


def run(*args):
    r = subprocess.run([PY, "-m", *args], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout


@pytest.fixture()
def text_data(tmp_path):
    rng = np.random.default_rng(0)
    words = {"spam": ["win", "prize", "free", "click", "offer"], "ham": ["meeting", "lunch", "report", "tomorrow", "thanks"]}
    rows = []
    for i in range(120):
        lab = "spam" if i % 2 else "ham"
        rows.append({"id": i, "text": " ".join(rng.choice(words[lab], 6)), "label": lab})
    df = pd.DataFrame(rows)
    df.iloc[:90].to_csv(tmp_path / "train.csv", index=False)
    df.iloc[90:][["id", "text"]].to_csv(tmp_path / "test.csv", index=False)
    df.iloc[90:][["id", "label"]].to_csv(tmp_path / "truth.csv", index=False)
    pd.DataFrame({"id": df.iloc[90:]["id"], "label": "ham"}).to_csv(tmp_path / "sample.csv", index=False)
    return tmp_path


def test_text_baseline_validate_evaluate(text_data):
    out = text_data / "tfidf"
    run("toolkit.baseline_text", "--train", str(text_data / "train.csv"), "--test", str(text_data / "test.csv"),
        "--text-col", "text", "--target", "label", "--out-dir", str(out))
    assert json.loads((out / "metrics.json").read_text())["macro_f1"] > 0.9
    assert "VALID" in run("toolkit.validate_submission", str(out / "submission.csv"), "--sample", str(text_data / "sample.csv"),
                          "--allowed", "label=spam,ham")
    s = run("toolkit.evaluate", "--truth", str(text_data / "truth.csv"), "--pred", str(out / "submission.csv"), "--target", "label")
    assert json.loads(s.strip().splitlines()[-1])["macro_f1"] > 0.9
    s = run("toolkit.blend", "--probs", f"{out/'oof_probs.csv'}:1", f"{out/'oof_probs.csv'}:1",
            "--truth", str(text_data / "train.csv"), "--target", "label")
    assert "macro-F1" in s


def test_validator_catches_problems(text_data):
    bad = pd.read_csv(text_data / "sample.csv")
    bad.loc[0, "label"] = "maybe"
    bad = pd.concat([bad, bad.iloc[[1]]])
    bad.to_csv(text_data / "bad.csv", index=False)
    r = subprocess.run([PY, "-m", "toolkit.validate_submission", str(text_data / "bad.csv"), "--sample", str(text_data / "sample.csv"),
                        "--allowed", "label=spam,ham"], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 1 and "INVALID" in r.stdout and "duplicate" in r.stdout and "outside" in r.stdout


def test_tabular_classification_and_regression(tmp_path):
    rng = np.random.default_rng(1)
    n = 300
    df = pd.DataFrame({"id": range(n), "x1": rng.normal(size=n), "x2": rng.normal(size=n),
                       "city": rng.choice(["Dhaka", "Khulna", "Sylhet"], n)})
    df.loc[rng.choice(n, 20), "x2"] = np.nan
    df["cls"] = np.where(df.x1 + (df.city == "Dhaka") > 0.5, "yes", "no")
    df["reg"] = 3 * df.x1 + rng.normal(scale=0.1, size=n)
    df.iloc[:240].to_csv(tmp_path / "train.csv", index=False)
    df.iloc[240:].drop(columns=["cls", "reg"]).to_csv(tmp_path / "test.csv", index=False)
    run("toolkit.baseline_tabular", "--train", str(tmp_path / "train.csv"), "--test", str(tmp_path / "test.csv"),
        "--target", "cls", "--drop", "reg", "--out-dir", str(tmp_path / "c"))
    assert json.loads((tmp_path / "c" / "metrics.json").read_text())["macro_f1"] > 0.8
    run("toolkit.baseline_tabular", "--train", str(tmp_path / "train.csv"), "--test", str(tmp_path / "test.csv"),
        "--target", "reg", "--drop", "cls", "--out-dir", str(tmp_path / "r"))
    assert json.loads((tmp_path / "r" / "metrics.json").read_text())["r2"] > 0.8
    assert len(pd.read_csv(tmp_path / "r" / "submission.csv")) == 60


def test_llm_dry_run_sends_nothing(text_data):
    s = run("toolkit.llm", "classify", "--input", str(text_data / "test.csv"), "--labels", "spam,ham",
            "--out", str(text_data / "llm.jsonl"), "--limit", "3", "--dry-run")
    assert "dry run: nothing sent" in s and "json_schema" in s and "cache_control" in s
    assert not (text_data / "llm.jsonl").exists()
    s = run("toolkit.llm", "batch-submit", "--input", str(text_data / "test.csv"), "--labels", "spam,ham",
            "--tag", "t", "--dry-run")
    assert "would submit 30 requests" in s


def test_llm_param_shapes_match_sdk():
    from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
    from toolkit.llm import build_params, label_schema, Cost
    p = build_params("sys", "user", schema=label_schema(["a", "b"]))
    MessageCreateParamsNonStreaming(**p)  # batch request accepts the same params
    assert p["output_config"]["format"]["schema"]["properties"]["label"]["enum"] == ["a", "b"]

    class U:  # fake usage object
        input_tokens, output_tokens, cache_read_input_tokens, cache_creation_input_tokens = 1000, 100, 9000, 0
    c = Cost("claude-opus-5-5")
    c.add(U())
    assert abs(c.dollars() - (1000 * 4 + 9000 * 0.4 + 100 * 20) / 1e6) < 1e-9
