# Checklists

## Tonight (Thu 3 Dec)

### ⚠️ Before 10:00 PM: Puku enrollment (each of us, separately)
- [ ] Meherab filled in the Puku enrollment form: https://forms.gle/3fkpsyRT8PUgbHoQ7
- [ ] Saikat filled it in
- [ ] Arif filled it in
- [ ] Each of us installed Puku and checked it opens: `npm install -g @puku/puku-cli` (needs Node 20+), or the native installer from https://puku.sh/docs/puku-cli/introduction. The editor is a VS Code fork: https://puku.sh/docs/puku-editor/introduction
- [ ] Each of us tried one small task with it inside this repo (for example "explain toolkit/evaluate.py"), so we know how sign-in and tool approval work

### Laptops (each of us)
- [ ] Repo cloned and `bash setup.sh` run; `.venv/bin/python -m pytest -q` shows **5 passed**
- [ ] Logged in and tested: GitHub (`gh auth status`), Kaggle CLI (`kaggle competitions list` works), Google account (Slides/Drive)
- [ ] Optional: CPU PyTorch for local transformer tests: `bash setup.sh --torch` (~1 GB download, do it on home Wi-Fi)
- [ ] Claude Code / VS Code updated; laptop OS updates done tonight, **not** in the morning
- [ ] Free disk space ≥ 20 GB (data + models)
- [ ] Phone hotspot works with the laptop (backup internet)

### API keys and money (Arif)
- [ ] **Create a NEW Anthropic API key for the Final** with a spending limit (the prelim key sits in a ZIP shared by link). Put it in `.env` on the laptop that runs API calls. Decide the budget tonight: $____
- [ ] `python -m toolkit.llm ping` prints `'OK'` and a cost line
- [ ] Revoke the prelim key once the organisers confirm prelim verification is over
- [ ] Note which paid services we are allowed to use, if the rules say anything (check again on the day)

### Team (all)
- [ ] Agree roles in [TEAM.md](TEAM.md) (proposal is there; change it if you like)
- [ ] Teammates added to this GitHub repo and able to push
- [ ] One group chat for the day (files, links, decisions)
- [ ] Read [LESSONS.md](LESSONS.md) and [GAMEPLAN.md](GAMEPLAN.md) once (10 minutes)
- [ ] Sleep. The day runs 8:00 AM – 9:00 PM.

## Bag list (pack tonight)

- [ ] **University student ID card** (mandatory: no ID, no entry)
- [ ] **At least one power strip** for the team (required by the organisers) + one extension cable if we have one
- [ ] Laptops + chargers (all three), phone chargers, power bank
- [ ] Mouse, USB-C hub / HDMI adapter (for presenting from our own laptop)
- [ ] Headphones (to watch tutorials or record a demo without noise)
- [ ] Water, snacks
- [ ] A pen and a notebook (sketching the architecture and slides is faster on paper)

## Morning (Fri 4 Dec)

- [ ] Leave in time to be at NSU for **check-in 8:00–8:30 AM** (traffic!). Seated in the arena **by 9:00**
- [ ] Laptops charged to 100%, power strip plugged in
- [ ] Connect to the venue Wi-Fi; test `git pull`, Kaggle and the API on each laptop
- [ ] `git pull` on all laptops; Puku and Claude Code open
- [ ] Open [GAMEPLAN.md](GAMEPLAN.md), [PROBLEM.md](PROBLEM.md) and [RULES.md](RULES.md) on the leader's screen
- [ ] Silence phones except the leader's (organisers may call the team leader)

## End of day: before we submit (from 15:45)

Do **every** line, in order. The leader ticks.

- [ ] Feature freeze respected since 15:00 (only fixes)
- [ ] **Fresh-clone test:** someone who did not write the code clones the repo into a new folder, follows our README, and gets the same output
- [ ] Final predictions/output produced by code only; validator says **VALID**
- [ ] Submission matches the format in [PROBLEM.md](PROBLEM.md) exactly (file names, columns, ZIP layout, naming like `Team_Name`)
- [ ] [DECLARATIONS.md](DECLARATIONS.md) complete; the same list is in the README / notebook that we hand in
- [ ] No key, password or token in any committed file (`git grep -n -i "sk-ant\|api_key\s*=" -- ':!*.example'` finds nothing)
- [ ] If the organisers need to re-run with our API key: key in the `.env` they asked for, **with enough credit left for their run**
- [ ] README explains in plain English: problem, approach, validation, results, how to run, limitations
- [ ] Slides draft + demo backup video ready ([PRESENTATION.md](PRESENTATION.md))
- [ ] Everything committed and pushed; screenshot of the submission confirmation
- [ ] Submitted **before 16:20** (10 minutes of margin)
