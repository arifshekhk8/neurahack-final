# GPU and token optimisation: a menu, chosen after we read the problem

Nothing here is applied blindly. When the problem arrives: (1) analyse it (data size, text length, number of
classes, metric, time and money limits), (2) estimate cost and time per approach on a small sample, (3) pick the
optimisations below that fit, (4) measure that each one actually helps.

## First: size the job (10 minutes)
- Rows to train on / predict, typical and 95th-percentile input length in tokens, number of classes, the metric.
- Time left and money left. For an LLM: cost per 1,000 rows = measure on 20 rows. For a GPU model: `--bench` (20 steps).
- From that, choose: classic model only, fine-tuned transformer, LLM on all rows, or a cascade (model first, LLM on the unsure rows).

## Compute: 3 Kaggle accounts × 2 GPU sessions = up to 6 T4 ×2 jobs at once
| Account | Use |
|---|---|
| `meherab32` (default) | competition data, submissions, main jobs |
| `begumluthfunnesa`, `mdsohanalikhan` | extra training runs / inference shards |
- Split big inference into shards across accounts: `bash kaggle/fanout.sh <job> <n> meherab32 begumluthfunnesa mdsohanalikhan`, collect with `kaggle/fetch.sh`.
- Run independent experiments in parallel (different models / seeds / settings), one per session; keep the Mac under ~70% CPU.

## GPU (choose what the data needs)
| Situation | Optimisation |
|---|---|
| Any fine-tune on T4 ×2 | DDP via torchrun (not DataParallel); fp16 autocast + GradScaler; split test inference across both GPUs |
| Variable-length text | Length-sorted batches inside shuffled chunks; set max length from the token-length percentiles, not a guess |
| Out of memory | Smaller per-GPU batch + same global batch, gradient checkpointing, `expandable_segments` allocator |
| Model too big to fine-tune | LoRA adapters with the frozen base in fp16 |
| Training unstable / collapses | Lower LR (1e-5 to 2e-5 for large encoders), 10% warmup, gradient clipping, abort-if-stuck check |
| Unsure how long to train | Evaluate after every epoch on validation; keep the best epoch |
| Open LLM as classifier | vLLM: 4-bit (AWQ) weights, tensor-parallel on 2 GPUs, prefix caching for the shared prompt, many rows in flight, 1-token answers with probabilities from log-probs |
Tested building blocks: `toolkit/gpu_train.py` (fine-tune) and `toolkit/vllm_classify.py` (open-LLM classifier); adapt them to the task.

## Tokens / API money (Claude)
| Lever | Effect |
|---|---|
| Prompt caching (shared system prompt first, same bytes every call) | repeated prompt costs ~10% |
| Batch API | half price; results in minutes to hours |
| Short answers (a label, a letter, or strict JSON schema); low `effort` for simple decisions | far fewer output tokens |
| Right model for the job: compare Opus 5.5 / Sonnet 5.5 / Haiku 5.5 on 20–50 validation rows | often a cheaper model is accurate enough |
| Coverage first: cheap accurate model on all rows, expensive model only on the hardest | best score per dollar |
| Cascade: our trained model decides confident rows, LLM only the unsure ones | spend only where it changes answers |
| Cache answers to disk (`toolkit/llm.py` does) and never resend finished rows | no double spending |
| Trim inputs (cleaned text, length cap) | fewer input tokens |
Always print cost after a run (`toolkit/llm.py` does) and log it in [LOG.md](LOG.md).
