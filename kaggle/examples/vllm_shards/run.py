# Example / smoke test: vLLM label-only classifier, one shard of __NSHARDS__ (fanout.sh fills in __SHARD__).
import glob, importlib.util, os, shutil, subprocess, sys
import numpy as np, pandas as pd
W = "/kaggle/working"
SHARD, NSHARDS = __SHARD__, __NSHARDS__
code = os.path.dirname(os.path.dirname(glob.glob("/kaggle/input/**/toolkit/__init__.py", recursive=True)[0]))
shutil.copytree(code, f"{W}/repo", dirs_exist_ok=True)
if importlib.util.find_spec("vllm") is None:
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "vllm"], timeout=1500, check=True)
rng = np.random.default_rng(0)
ex = {"spam": ["You won 50000 taka! Click the link to claim now.", "Free cash bonus, send your PIN to receive it."],
      "ham": ["Can we move the meeting to 3pm tomorrow?", "Reached home, call you after dinner."],
      "promo": ["Eid sale: 30% off all shirts at our store this week.", "New cafe opening, buy one get one free on Friday."]}
rows = [(i, t, l) for i, (l, t) in enumerate((l, t) for l in ex for t in ex[l] for _ in range(40))]
pd.DataFrame(rows, columns=["id", "text", "label"]).to_csv(f"{W}/rows.csv", index=False)
subprocess.run([sys.executable, "-m", "toolkit.vllm_classify", "--input", f"{W}/rows.csv", "--labels", "spam,ham,promo",
                "--prompt", "prompts/vllm_classify.md", "--model", "Qwen/Qwen2.5-1.5B-Instruct",
                "--shard", str(SHARD), "--nshards", str(NSHARDS), "--max-model-len", "1024", "--out", f"{W}/vllm_s{SHARD}.csv"],
               cwd=f"{W}/repo", check=True, env=dict(os.environ, VLLM_WORKER_MULTIPROC_METHOD="spawn", TOKENIZERS_PARALLELISM="false"))
truth = pd.read_csv(f"{W}/rows.csv").set_index("id")["label"]
res = pd.read_csv(f"{W}/vllm_s{SHARD}.csv")
print("accuracy on this shard:", round((res["pred"].values == truth.loc[res["id"]].values).mean(), 3))
os.remove(f"{W}/rows.csv"); shutil.rmtree(f"{W}/repo", ignore_errors=True)
