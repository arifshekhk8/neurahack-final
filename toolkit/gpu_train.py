"""Fine-tune a transformer for text classification on Kaggle T4 x2, with the speed/memory tricks from our prelim.

    # 2 GPUs (DDP, one process per GPU) - the normal way on Kaggle:
    python -m torch.distributed.run --standalone --nproc_per_node 2 -m toolkit.gpu_train \
        --train train.csv --val val.csv --test test.csv --text-col text --target label --id-col id \
        --model FacebookAI/xlm-roberta-large --epochs 2 --bs 32 --lr 1e-5 --max-len 192 --out-dir /kaggle/working/xlmrl
    # quick speed / memory check before a long run:   ... --bench

GPU optimisations (all measured in the prelim):
  * DistributedDataParallel via torchrun: balanced memory, ~1.5x faster than DataParallel; test inference split
    across both GPUs (halved inference time, 496 s -> 238 s on 500k rows).
  * fp16 autocast + GradScaler; length-sorted batches inside shuffled chunks (less padding, still random).
  * --grad-ckpt: gradient checkpointing (big models / long texts fit, ~25% slower).
  * --lora: LoRA adapters with the frozen base in fp16 (decoder LLMs like Qwen2.5-1.5B fit on a T4: 3.9 GB vs OOM).
  * Unused pooler frozen (DDP needs every trainable weight to get a gradient); no weight decay on bias/LayerNorm.
  * --abort-if-stuck: stops a collapsed run at step 800 (XLM-R collapses at lr 4e-5; use 1e-5..2e-5 + 10% warmup).
  * --eval-each-epoch: validation score after every epoch (prelim: best at 2-3 epochs; more memorises).
  * PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True and TOKENIZERS_PARALLELISM=false are set automatically.
Outputs in --out-dir: val_probs.csv, test_probs.csv (id + one column per class, ready for toolkit.blend),
submission.csv, metrics.json, model.pt (with --save-model), train.log lines on stdout.
"""
from __future__ import annotations

import os

os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

import argparse
import json
import math
import random
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import torch.distributed as dist
from torch import nn

LORA_TARGETS = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]


class Classifier(nn.Module):
    def __init__(self, name: str, n_classes: int, lora: bool = False, half_base: bool = False, grad_ckpt: bool = False):
        super().__init__()
        from transformers import AutoModel
        kw = {"dtype": torch.float16} if half_base else {}
        self.enc = AutoModel.from_pretrained(name, **kw)
        for n, p in self.enc.named_parameters():          # mean pooling is used, so the pooler gets no gradient
            if n.startswith("pooler.") or ".pooler." in n:
                p.requires_grad = False
        if grad_ckpt:
            self.enc.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
        if lora:
            from peft import LoraConfig, get_peft_model
            self.enc = get_peft_model(self.enc, LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, target_modules=LORA_TARGETS))
            for p in self.enc.parameters():               # trainable adapters in fp32 for stable updates
                if p.requires_grad:
                    p.data = p.data.float()
        self.drop = nn.Dropout(0.1)
        self.head = nn.Linear(self.enc.config.hidden_size, n_classes)
        self.amp = False

    def forward(self, input_ids, attention_mask):
        with torch.autocast(device_type="cuda", dtype=torch.float16, enabled=self.amp and input_ids.is_cuda):
            out = self.enc(input_ids=input_ids, attention_mask=attention_mask).last_hidden_state
            m = attention_mask.unsqueeze(-1).float()
            pooled = self.drop((out.float() * m).sum(1) / m.sum(1).clamp(min=1.0))
            return self.head(pooled)


def setup_device():
    if "LOCAL_RANK" in os.environ and torch.cuda.is_available():
        local = int(os.environ["LOCAL_RANK"])
        torch.cuda.set_device(local)
        dist.init_process_group("nccl")
        return True, dist.get_rank(), dist.get_world_size(), torch.device("cuda", local)
    dev = torch.device("cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu")
    return False, 0, 1, dev


def batches(texts, tok, max_len, bs, order):
    for i in range(0, len(order), bs):
        idx = order[i:i + bs]
        yield idx, tok([texts[j] for j in idx], truncation=True, max_length=max_len, padding=True, return_tensors="pt")


@torch.no_grad()
def predict(model, tok, texts, device, max_len, n_classes, bs=256):
    model.eval()
    order = np.argsort([len(t) for t in texts])           # length-sorted: much less padding
    P = np.zeros((len(texts), n_classes), np.float32)
    for idx, enc in batches(texts, tok, max_len, bs, order):
        P[idx] = torch.softmax(model(enc["input_ids"].to(device), enc["attention_mask"].to(device)).float(), -1).cpu().numpy()
    return P


def join_text(df, cols):
    return df[cols].fillna("").astype(str).agg(" \n ".join, axis=1).tolist()


def macro_f1(y, p, n):
    from sklearn.metrics import accuracy_score, f1_score
    return f1_score(y, p, labels=list(range(n)), average="macro", zero_division=0), accuracy_score(y, p)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--train", required=True)
    ap.add_argument("--val", default=None, help="labelled validation CSV; if absent, --val-frac of train is held out")
    ap.add_argument("--val-frac", type=float, default=0.1)
    ap.add_argument("--test", default=None)
    ap.add_argument("--text-col", action="append", required=True)
    ap.add_argument("--target", required=True)
    ap.add_argument("--id-col", default="id")
    ap.add_argument("--model", default="FacebookAI/xlm-roberta-base")
    ap.add_argument("--epochs", type=float, default=2.0)
    ap.add_argument("--bs", type=int, default=32, help="global batch (split across GPUs)")
    ap.add_argument("--lr", type=float, default=2e-5)
    ap.add_argument("--warmup", type=float, default=0.1)
    ap.add_argument("--max-len", type=int, default=160)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out-dir", default="artifacts/gpu_model")
    ap.add_argument("--lora", action="store_true")
    ap.add_argument("--grad-ckpt", action="store_true")
    ap.add_argument("--eval-each-epoch", action="store_true")
    ap.add_argument("--abort-if-stuck", action="store_true")
    ap.add_argument("--save-model", action="store_true")
    ap.add_argument("--bench", action="store_true", help="20 steps on 2,000 rows: speed and peak memory only")
    a = ap.parse_args()

    from transformers import AutoTokenizer, get_linear_schedule_with_warmup
    ddp, rank, world, device = setup_device()
    is_main = rank == 0
    log = (lambda *x: print(*x, flush=True)) if is_main else (lambda *x: None)
    random.seed(a.seed); np.random.seed(a.seed); torch.manual_seed(a.seed)
    out = Path(a.out_dir)
    if is_main:
        out.mkdir(parents=True, exist_ok=True)

    tr = pd.read_csv(a.train)
    classes = sorted(tr[a.target].astype(str).unique())
    cid = {c: i for i, c in enumerate(classes)}
    if a.val:
        va = pd.read_csv(a.val)
    else:
        rng0 = np.random.default_rng(a.seed)
        mask = rng0.random(len(tr)) < a.val_frac
        va, tr = tr[mask].reset_index(drop=True), tr[~mask].reset_index(drop=True)
    if a.bench:
        tr = tr.sample(min(2000, len(tr)), random_state=a.seed).reset_index(drop=True)
    texts = join_text(tr, a.text_col)
    y = torch.tensor(tr[a.target].astype(str).map(cid).values)
    n = len(classes)

    use_amp = device.type == "cuda"
    scaler = torch.amp.GradScaler("cuda", enabled=use_amp)
    tok = AutoTokenizer.from_pretrained(a.model)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    model = Classifier(a.model, n, lora=a.lora, half_base=a.lora and use_amp, grad_ckpt=a.grad_ckpt).to(device)
    if getattr(model.enc.config, "pad_token_id", None) is None:
        model.enc.config.pad_token_id = tok.pad_token_id
    model.amp = use_amp
    if ddp:
        from torch.nn.parallel import DistributedDataParallel as DDP
        run, mode = DDP(model, device_ids=[device.index], output_device=device.index), f"DDP x{world}"
    elif torch.cuda.device_count() > 1:
        run, mode = nn.DataParallel(model), "DataParallel"
    else:
        run, mode = model, f"single {device.type}"
    trainable = [(k, p) for k, p in model.named_parameters() if p.requires_grad]
    log(f"{mode} | GPUs {torch.cuda.device_count()} | model {a.model} | trainable {sum(p.numel() for _, p in trainable)/1e6:.1f}M "
        f"| train {len(texts):,} | val {len(va):,} | classes {n}")

    per_bs = max(1, a.bs // world)
    n_use = (len(texts) // world) * world
    steps_per_epoch = max(1, math.ceil((n_use // world) / per_bs))
    total = 20 if a.bench else int(steps_per_epoch * a.epochs)
    no_decay = ("bias", "LayerNorm.weight", "layer_norm.weight", "norm.weight")
    groups = [{"params": [p for k, p in trainable if not any(s in k for s in no_decay)], "weight_decay": 0.01},
              {"params": [p for k, p in trainable if any(s in k for s in no_decay)], "weight_decay": 0.0}]
    opt = torch.optim.AdamW(groups, lr=a.lr)
    sched = get_linear_schedule_with_warmup(opt, int(a.warmup * total), total)
    ce = nn.CrossEntropyLoss()
    va_texts = join_text(va, a.text_col)
    va_y = va[a.target].astype(str).map(cid).values if a.target in va else None

    def evaluate(tag):
        if ddp:
            dist.barrier()
        if is_main and va_y is not None and len(va):
            P = predict(model, tok, va_texts, device, a.max_len, n)
            f1, acc = macro_f1(va_y, P.argmax(1), n)
            log(f"[{tag}] val macro-F1 {f1:.4f} | acc {acc:.4f}")
            return P, f1, acc
        return None, None, None

    step, t0, epoch, run_loss, loss100 = 0, time.time(), 0, None, None
    rng = np.random.default_rng(a.seed)
    run.train()
    while step < total:
        perm = rng.permutation(len(texts))[:n_use]
        chunk = a.bs * 50
        order = np.concatenate([c[np.argsort([len(texts[j]) for j in c])] for c in
                                (perm[i:i + chunk] for i in range(0, len(perm), chunk))])[rank::world]
        for idx, enc in batches(texts, tok, a.max_len, per_bs, order):
            logits = run(enc["input_ids"].to(device), enc["attention_mask"].to(device))
            loss = ce(logits.float(), y[idx].to(device))
            opt.zero_grad(set_to_none=True)
            scaler.scale(loss).backward()
            scaler.unscale_(opt)
            torch.nn.utils.clip_grad_norm_([p for _, p in trainable], 1.0)
            scaler.step(opt); scaler.update(); sched.step(); step += 1
            run_loss = loss.item() if run_loss is None else 0.98 * run_loss + 0.02 * loss.item()
            if step % 100 == 0 or (a.bench and step % 5 == 0):
                el = time.time() - t0
                mem = f" | peak gpu mem {torch.cuda.max_memory_allocated(device)/2**30:.1f} GB" if use_amp else ""
                log(f"step {step}/{total} | loss {run_loss:.4f} | {step/el:.2f} it/s | eta {(total-step)/(step/el)/60:.1f} min{mem}")
            if step == 100:
                loss100 = run_loss
            if a.abort_if_stuck and step == 800 and loss100:
                l100, cur = loss100, run_loss
                if ddp:
                    t = torch.tensor([l100, cur], device=device); dist.all_reduce(t); l100, cur = (t / world).tolist()
                if cur > 0.9 * l100:
                    raise SystemExit(f"training looks stuck (loss {l100:.3f} at step 100 -> {cur:.3f} at 800): lower --lr")
            if step >= total:
                break
        epoch += 1
        if a.eval_each_epoch and not a.bench:
            evaluate(f"epoch {epoch}")
            run.train()
    if a.bench:
        log(f"bench done: {total/(time.time()-t0):.2f} it/s at global batch {a.bs}, max_len {a.max_len}")
        if ddp:
            dist.destroy_process_group()
        return

    P, f1, acc = evaluate("final")
    if is_main:
        metrics = {"model": a.model, "val_macro_f1": f1, "val_accuracy": acc, "epochs": a.epochs, "lr": a.lr,
                   "max_len": a.max_len, "train_rows": len(texts), "minutes": round((time.time() - t0) / 60, 1)}
        (out / "metrics.json").write_text(json.dumps(metrics, indent=2))
        if P is not None and a.id_col in va:
            pd.concat([va[[a.id_col]].reset_index(drop=True), pd.DataFrame(P, columns=classes)], axis=1).to_csv(out / "val_probs.csv", index=False)
        if a.save_model:
            state = model.state_dict()
            if a.lora:
                state = {k: v for k, v in state.items() if "lora_" in k or k.startswith("head.")}
            torch.save({"state": state, "classes": classes, "model": a.model, "max_len": a.max_len}, out / "model.pt")

    if a.test:
        te = pd.read_csv(a.test)
        t1 = time.time()
        mine = np.arange(len(te))[rank::world]                    # each GPU predicts its share
        te_texts = join_text(te, a.text_col)
        Pm = predict(model, tok, [te_texts[i] for i in mine], device, a.max_len, n)
        np.savez(out / f"_part{rank}.npz", P=Pm, idx=mine)
        if ddp:
            dist.barrier()
        if is_main:
            full = np.zeros((len(te), n), np.float32)
            for r in range(world):
                z = np.load(out / f"_part{r}.npz"); full[z["idx"]] = z["P"]; os.remove(out / f"_part{r}.npz")
            pd.concat([te[[a.id_col]], pd.DataFrame(full, columns=classes)], axis=1).to_csv(out / "test_probs.csv", index=False)
            pd.DataFrame({a.id_col: te[a.id_col], a.target: np.array(classes)[full.argmax(1)]}).to_csv(out / "submission.csv", index=False)
            log(f"test inference {time.time()-t1:.0f}s on {len(te):,} rows -> {out/'submission.csv'}")
    if ddp:
        dist.barrier(); dist.destroy_process_group()


if __name__ == "__main__":
    main()
