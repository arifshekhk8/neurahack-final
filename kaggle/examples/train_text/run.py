# Example / smoke test: DDP fine-tune on T4 x2 with toolkit.gpu_train (synthetic data; swap in the real CSVs).
import glob, os, shutil, subprocess, sys
import numpy as np, pandas as pd
W = "/kaggle/working"
code = os.path.dirname(os.path.dirname(glob.glob("/kaggle/input/**/toolkit/__init__.py", recursive=True)[0]))
shutil.copytree(code, f"{W}/repo", dirs_exist_ok=True)
subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv"], check=False)
# synthetic data (replace with the competition files, e.g. /kaggle/input/<comp>/train.csv)
rng = np.random.default_rng(0)
words = {"spam": "win prize free click offer cash bonus".split(), "ham": "meeting lunch report tomorrow thanks call home".split(),
         "promo": "sale discount shop new store deal eid".split()}
def make(n):
    lab = rng.choice(list(words), n)
    return pd.DataFrame({"id": range(n), "text": [" ".join(rng.choice(words[l], 12)) for l in lab], "label": lab})
make(6000).to_csv(f"{W}/train.csv", index=False); make(600).to_csv(f"{W}/val.csv", index=False)
make(3000).drop(columns="label").to_csv(f"{W}/test.csv", index=False)
cmd = [sys.executable, "-m", "torch.distributed.run", "--standalone", "--nproc_per_node", "2", "-m", "toolkit.gpu_train",
       "--train", f"{W}/train.csv", "--val", f"{W}/val.csv", "--test", f"{W}/test.csv", "--text-col", "text", "--target", "label",
       "--model", "FacebookAI/xlm-roberta-base", "--epochs", "1", "--bs", "64", "--lr", "2e-5", "--max-len", "64",
       "--eval-each-epoch", "--abort-if-stuck", "--out-dir", f"{W}/out"]
subprocess.run(cmd, cwd=f"{W}/repo", check=True)
for f in ("train.csv", "val.csv", "test.csv"):
    os.remove(f"{W}/{f}")
shutil.rmtree(f"{W}/repo", ignore_errors=True)
print("outputs:", os.listdir(f"{W}/out"))
