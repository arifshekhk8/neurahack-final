"""Free LLM-as-classifier on Kaggle GPUs with vLLM (open models such as Qwen2.5-32B-Instruct-AWQ), tuned like our prelim.

    python -m toolkit.vllm_classify --input rows.csv --text-col text --labels "spam,ham,promo" \
        --prompt prompts/vllm_classify.md --model Qwen/Qwen2.5-32B-Instruct-AWQ --out /kaggle/working/q32.csv
    # split a big input across accounts / sessions:  --shard 0 --nshards 4   (then concatenate the outputs)
    # only some rows (e.g. our model's least-confident ones):  --ids low_conf_ids.csv

Token / speed optimisations (prelim numbers: 32B AWQ on T4 x2, ~4.3 rows/s, 0 unparseable answers):
  * The model answers with ONE letter (A, B, C, ...) per label: 1 output token (max_tokens=1), ~10x faster than text.
  * Class probabilities come from that token's log-probabilities -> blendable with our other models.
  * One shared system prompt for every row + enable_prefix_caching: the long guide is computed once.
  * AWQ 4-bit weights, tensor_parallel over both T4s, fp16, gpu_memory_utilization 0.94, up to 256 rows in flight.
    A 4-bit 32B is the largest that fits on 2 x 15 GB; 14B was much weaker in the prelim (dev 0.76 vs 0.88).
  * Qwen3-style "thinking" switched off; inputs cleaned (NFKC, zero-width chars) and cut to --max-chars.
Writes: id, one probability column per label, pred, raw answer.
Rule: test rows may be classified here (prediction), never used to train or tune anything.
"""
from __future__ import annotations

import argparse
import math
import re
import string
import time
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

ZW = re.compile("[\u200b-\u200f\u2060-\u2064\ufeff\u00ad]")  # zero-width / soft-hyphen characters


def clean(t, max_chars: int) -> str:
    return ZW.sub("", unicodedata.normalize("NFKC", str(t)))[:max_chars]


def build_system(prompt_path: str, labels: list[str]) -> tuple[str, list[str]]:
    codes = list(string.ascii_uppercase[:len(labels)])
    table = "\n".join(f"{c} = {l}" for c, l in zip(codes, labels))
    text = Path(prompt_path).read_text().replace("{label_codes}", table)
    return text, codes


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", required=True)
    ap.add_argument("--id-col", default="id")
    ap.add_argument("--text-col", default="text")
    ap.add_argument("--labels", required=True, help="comma-separated label names (up to 26)")
    ap.add_argument("--prompt", default="prompts/vllm_classify.md")
    ap.add_argument("--model", default="Qwen/Qwen2.5-32B-Instruct-AWQ")
    ap.add_argument("--out", required=True)
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--nshards", type=int, default=1)
    ap.add_argument("--ids", default=None, help="CSV with an id column: classify only these rows")
    ap.add_argument("--max-chars", type=int, default=1500)
    ap.add_argument("--max-model-len", type=int, default=3072)
    ap.add_argument("--max-num-seqs", type=int, default=256)
    a = ap.parse_args()

    labels = [s.strip() for s in a.labels.split(",")]
    system, codes = build_system(a.prompt, labels)
    df = pd.read_csv(a.input)
    if a.ids:
        df = df[df[a.id_col].isin(set(pd.read_csv(a.ids)[a.id_col]))]
    df = df.iloc[a.shard::a.nshards].reset_index(drop=True)
    msgs = [[{"role": "system", "content": system}, {"role": "user", "content": clean(t, a.max_chars)}] for t in df[a.text_col]]
    print(f"{len(df):,} rows (shard {a.shard}/{a.nshards}) | model {a.model} | labels {dict(zip(codes, labels))}", flush=True)

    import torch
    from vllm import LLM, SamplingParams
    llm = LLM(model=a.model, dtype="half", tensor_parallel_size=max(1, torch.cuda.device_count()),
              max_model_len=a.max_model_len, gpu_memory_utilization=0.94, enable_prefix_caching=True,
              max_num_seqs=a.max_num_seqs, seed=0)
    sp = SamplingParams(temperature=0.0, max_tokens=1, logprobs=20)
    t0 = time.time()
    outs = llm.chat(msgs, sp, use_tqdm=False, chat_template_kwargs={"enable_thinking": False})
    el = time.time() - t0
    print(f"{len(outs):,} rows in {el:.0f}s ({len(outs)/max(el,1e-9):.1f} rows/s)", flush=True)

    P = np.full((len(df), len(codes)), 1.0 / len(codes))
    raw, bad = [], 0
    for i, o in enumerate(outs):
        g = o.outputs[0]
        raw.append(g.text.strip())
        p = np.zeros(len(codes))
        for v in (g.logprobs[0].values() if g.logprobs else []):
            tok = (v.decoded_token or "").strip().upper()
            if tok in codes:
                p[codes.index(tok)] += math.exp(v.logprob)
        if p.sum() > 0:
            P[i] = p / p.sum()
        else:
            bad += 1
    print(f"unparseable answers: {bad}", flush=True)
    res = pd.concat([df[[a.id_col]], pd.DataFrame(P, columns=labels)], axis=1)
    res["pred"] = np.array(labels, dtype=object)[P.argmax(1)]
    res["raw"] = raw
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    res.to_csv(a.out, index=False)
    print("wrote", a.out, "| predicted shares:", res["pred"].value_counts(normalize=True).round(3).to_dict(), flush=True)


if __name__ == "__main__":
    main()
