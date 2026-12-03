# Token Effort - NeuraHack 2026 Final: Kaggle GPU job template (T4 x2). Copy this folder, edit, push with kaggle/push.sh.
# Our code reaches Kaggle as a private dataset (kaggle/upload_code.sh) listed in kernel-metadata.json "dataset_sources".
import glob, os, shutil, subprocess, sys

W = "/kaggle/working"
subprocess.run(["nvidia-smi"], check=False)
subprocess.run([sys.executable, "-c", "import torch; print('torch', torch.__version__, '| cuda', torch.cuda.is_available(), '| gpus', torch.cuda.device_count())"], check=False)

# Find inputs: competition files and our code dataset (paths differ per run, so search).
print("inputs:", sorted(glob.glob("/kaggle/input/*")))
code = [os.path.dirname(p) for p in glob.glob("/kaggle/input/**/toolkit/__init__.py", recursive=True)]
if code:
    shutil.copytree(os.path.dirname(code[0]), f"{W}/repo", dirs_exist_ok=True)
    os.chdir(f"{W}/repo")
    sys.path.insert(0, f"{W}/repo")

# ---- the job: replace with the real command ----
# Example: subprocess.run([sys.executable, "-m", "toolkit.baseline_text", "--train", TRAIN, "--test", TEST,
#                          "--text-col", "text", "--target", "label", "--out-dir", f"{W}/tfidf"], check=True)
# Two GPUs: subprocess.run([sys.executable, "-m", "torch.distributed.run", "--standalone", "--nproc_per_node", "2", "scripts/train.py", ...], check=True)
print("TODO: put the training / inference command here")

# Keep only what we need in /kaggle/working (it becomes the downloadable output).
shutil.rmtree(f"{W}/repo", ignore_errors=True)
print("outputs:", os.listdir(W))
