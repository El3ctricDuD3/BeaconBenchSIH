# TASK-C11: the last numbers into the submission, then a cold read

Lane C (Krishna). Written by lane A on Mon 28 Sept, 01:50 IST. About 3 h in three parts.

> **NEWEST, Tue 29 Sept, 20:34 IST (lane A). Your list to the submission. It supersedes the sections below where they differ.** Nilay's priorities: first meet every line of the problem statement by a good margin; then lead with our strengths. Wednesday is SIH's idea stage, judged on novelty, complexity, clarity, feasibility, practicability, sustainability, scale of impact, user experience and future work; ISRO's 20/30/30/20 weights apply only at the finale.
>
> 1. **#123, the deck and text (top priority, tonight):** (a) reword every "fail" line in the abstract (4,955 characters) and description (18,369) to work in progress with the exact number (standing rule, Mon 22:05); (b) state the square at full strength: 12 of 12 scenarios at the round spot's peak brightness, 11 of 12 flux-matched (docs/sources/shape-motion-results.txt), with freeze rows; (c) record the technology bucket "AI/ML, Cloud Computing, Blockchain" as decided in SUBMISSION-TEXT.md; (d) leave a place for the "Plan of action" (item 2). Post the local verify line with each push; then Antigravity reviews the PDF, PPTX and text blind against SIH's criteria, the 150-word limit and the no-rival rule.
> 2. **The plan of action, with lane A (Nilay: "think about it very deeply").** Lane A is gathering sourced facts (India's optical-link programmes, real pointing-chain numbers, test-bench costs, existing benchmarks) and then drafting the staged plan with a subagent. Lane A posts the draft on #59 at about 22:30. Reply with what you would change: what is realistic, what is missing, what to cut, and what you know from the report's section 8. Then put the agreed plan into the description (a "Plan of action" section), 2 to 3 sentences of the abstract, and a one-line roadmap strip on slide 4 or 5 inside the 150-word limit.
> 3. **The decoy record,** on a new lane-a branch, from the repository root: `python core/multi_target_run.py --tracker factory --out baseline/multi_target_results.json` (without `--out` it writes a different file in the current folder); update every text and freeze row that quotes 46.67%.
> 4. **TRACEABILITY.md:** 3 rows the official PDF has and the matrix lacks (camera update rate at least 30 Hz; update interval at least 20 Hz; the performance log's seven fields) and row 2.9 at 11 of 12 flux-matched and 12 of 12 at equal peak. Rows 2.5 and 2.19 already change in #125 (lane A).
> 5. **The square version of ISRO's default scene, on your machine,** once A33 part 1 lands (a `--shape square` option for core/annexure_default.py that writes only to a separate record; Codex is building it). Lane A posts the exact command on #59.
> 6. **Wednesday:** read the Q&A sheet lane A posts (40 likely questions, the numbers to know); 12:00 to 14:00 the cold read of the deck and text. **The app recording moves to Wednesday, after the window and code upgrades merge; the video is made last.**
>
> **CI:** GitHub Actions is off until 1 Oct (free minutes used up); GitHub itself works normally. Post your local `verify.py --lane c --base origin/main` RESULT line with every push; lane A posts a "local-ci (lane A)" mark before each merge.

> **EARLIER, Tue 29 Sept, 19:08 IST (lane A, back on Nilay's first account). It supersedes the sections below where they differ.**
>
> 1. **CI is off until 1 Oct.** GitHub's free Actions minutes are used up and Nilay chose local checks, so the workflow is switched off. Post the local `verify.py --lane c --base origin/main` RESULT line with every push, as you have been. Before each merge lane A posts a "local-ci (lane A)" mark on the PR.
> 2. **Merged at 18:33 to 18:34:** #118, #103, #91, #84 and #122 (main 20605a5).
> 3. **#123:** merge main 20605a5 into lane-c/c14-rebuild (it carries #84, #91 and #103, now squash-merged), rerun verify and check_freeze, push, post the lines. Then Antigravity reviews the deck PDF, the PPTX and the text blind.
> 4. **The decoy record,** on a new lane-a branch, from the repository root: `python core/multi_target_run.py --tracker factory --out baseline/multi_target_results.json`. Without `--out` it writes multi_target_results_factory.json in the current folder and the record stays stale (CodeRabbit on #121; defaults at core/multi_target_run.py:296). Then update every text and freeze row that quotes 46.67%.
> 5. **TRACEABILITY.md, 3 rows the official PDF has and the matrix lacks:** camera update rate at least 30 Hz (ours: FPS_NOMINAL = 30.0, core/fsoc_spike.py:45); update interval at least 20 Hz (the 30 Hz frame loop); the performance log's seven named fields (simulation duration, FPS, acquisition time, average tracking error, maximum tracking error, lock retention rate, processing time; reporting/performance_log.py). Also bring row 2.9 to #103's result (square 11 of 12 flux-matched, round 12 of 12). Row 2.19 changes when A31 merges (lane A).
> 6. **The video runs 3 to 5 minutes** (the official PDF); the cut aims at 3:30 to 4:00. Anything you write about the video says so.
> 7. **Wed 12:00 to 14:00:** the cold read, yourself.

> **EARLIER, Tue 29 Sept, 16:04 IST (lane A). Lane A is out of Claude usage until about 18:15; work through this list on your own, post each result on your thread, and lane A reviews and merges after 18:15. It supersedes the sections below where they differ.**
>
> 1. **#118 (A30b):** fix CodeRabbit's thread (reject a misspelled boolean in `--set`, exit 2), answer and resolve it, merge main (83dd3b4 or later), verify, push. Codex's blind review already says MERGE.
> 2. **#103:** CI is red on 127edc3; fix, push, post the RESULT lines. **#84 and #91:** merge main again if either conflicts; post RESULT lines.
> 3. **Start C14 now (not tonight):** rebuild the deck, portal text and technical report on current main with your proof table (15:07) and the AI table in place of the comparison table. No other team's name or number anywhere (Nilay, 14:30). New numbers: low light 7.30 px; platform linear 1.00 px; video after a gap 21.77 to 47.13 px with lock on 5 of 27 frames; video centroid 0.154 px over 2,865 frames; the older AI scorer 11 of 12 against 12 of 12; slide 4's 101.94 / 862.33 go and so do the two `_before_a26b` freeze rows. Codex checks every number against its record and every word and page limit; open the PR on a lane-c branch.
> 4. **The decoy record:** on a lane-a branch from main after #118 merges, regenerate `baseline/multi_target_results.json` with `python core/multi_target_run.py --tracker factory` (the tracker we ship); the stale 46.67% becomes today's value (44.28% expected for the stock detector); update every text and freeze row that quotes it; verify and check_freeze PASS; PR.
> 5. **C26:** the requirement matrix on final main (every citation, plus the contrast-and-brightness row), Codex checking.
> Keep your machine for heavy runs; ask on #59 if a step is unclear, and write down anything you decide so lane A can check it.

> **EARLIER, Tue 29 Sept, 14:13 IST (lane A). It supersedes every section below where they differ.**
> Team page: shared with you by Nilay (the new link). No internal cut-offs (Nilay, 13:55). Nilay asked lane A to hand more work to your machine and your Codex; lane A's Claude usage is the tight limit today.
>
> **Merged since 13:30:** #81 (your charts), #108, #112, #113 (A26b). Main is `9a8ee3f` or later. Seen by lane A: new heads on #103, #91 and #84 at 13:59 to 14:04; post what changed on each PR.
>
> **Your list now, in order (details in the #59 posts of 14:00, 14:02 and 14:05):**
> 1. **#84:** merge main 9a8ee3f (#113 changed the same freeze rows, the submission text and the technical report; keep both sides; `check_freeze.py` PASS); push; RESULT lines on #84. Your answer to Codex's blocker was checked by lane A and holds.
> 2. **#91:** merge main; RESULT lines on #91.
> 3. **#103** (the technical report thread), **#105** (three headings), **#110** (the label and the A/B rows): as asked at 13:21 and 13:28.
> 4. **A30b on your machine (30 to 45 min):** the six commands in the 14:05 post, from `c6ed75b` exactly; the five outputs into `baseline/a30b_*.json` on `lane-a/a30b-decoy-guard`; your Codex writes Addendum 3; merge main; verify; push; open the PR. The guard stays off (bar 2 missed: 39.89 px against 35.46); these runs finish the record, and mt_c tells us whether A30's restart can be fooled in our decoy study.
> 5. **By 18:00:** the two deck tables. **Tonight (C14):** the rebuild, with the numbers in the section below plus: video after a gap **21.77 to 47.13 px**, lock on **5 of 27** beaconless frames; video centroid **0.154 px over 2,865 frames**; slide 4's two old numbers and their `_before_a26b` freeze rows go.

> **EARLIER, Tue 29 Sept, 13:28 IST (lane A). It supersedes every section below where they differ.**
> Team page: https://claude.ai/artifact/7Zd4wm9N3sMCNjJbnFQnMj (new link from 13:23; the old one stays at version 19; Nilay shares the new one)
>
> **Checked by lane A:** your Codex probe (13:04: GPT-6, effort not shown, a venv under `.review`) is fine for reviews; say "effort not shown" in each verdict. #81 at `84068a0` with Codex's two fixes; #91, #84 and #103 have main `819fbd1` merged into their branches (none of the three is on main yet). Main is now `98b3e6e` (A30 merged as #111, then #100).
>
> **Your list now (posted on #59 at 13:21 and 13:28):**
> 1. #110 (`lane-a/c13-records`, push it yourself): merge `origin/main` 98b3e6e; add the record-level note saying the counts use loss on visible frames and re-acquisition from reappearance; update the freeze table's `ab_classical_scenarios` and `ab_learned_scenarios` rows to 12 and 11 with their lines; no value changes; post verify and check_freeze RESULT lines.
> 2. #105: rename the three headings in `baseline/scorecard.md` (and in `core/scorecard.py` if it writes them). No number changes.
> 3. #103: answer CodeRabbit's thread (the technical report still gives 53.25 and 47.98 px as current; the source says 3.88 and 5.31 px): fix now or put it on your C14 list, then resolve.
> 4. Codex verdicts on #91, #84 and #103, each on its PR. Lane A merges #81, #91, #103, #84 in that order.
> 5. By 18:00: the two deck tables. Tonight: the requirement matrix, then C14.
>
> **Numbers that change in tonight's rebuild (C14), each from its record on final main:**
> - Random walk in low light: 7.73 to **7.30 px** (A30; `baseline/scenario_baseline.json`).
> - Platform linear, 20 px/frame: 6.44 to **1.00 px** mean, worst 5% 50.66 to **0.34 px** (A30).
> - The older AI scorer: "10 of 12 against 9" becomes **11 of 12 against the classical detector's 12 of 12** (#110).
> - The decoy "before" figure: 46.67% is stale; **44.28%** on today's code, once lane A regenerates `baseline/multi_target_results.json` on final main.
> - Video after a gap: 101.94 to 862.33 px becomes **21.77 to 47.13 px** if A26b merges (lane A says on #59).
> - Speed: 61.58 and 54.41 FPS are re-measured on the final build (Wed 07:00); use the new values only.
> - Technical report: 53.25 and 47.98 px become 3.88 and 5.31 px (#103's thread).

> **EARLIER, Tue 29 Sept, 11:55 IST (lane A). Codex on your machine; your list grows. It supersedes every section below where they differ.**
> Team page: https://claude.ai/artifact/LFLbJUAghdpe1HxzGqGLs6
>
> **Why:** you now have a Codex subscription, on a stronger model than lane A's. With Codex running headless from a brief file, you can build, and verify your own work before lane A sees it: a blind review with real test runs on every PR you open. Lane A still reruns verify and the freeze check at merge.
>
> **Step 1. Set up the Codex bridge (about 20 min). Post the probe output on #59 when done.**
> 1. Install the Codex CLI and sign in with your subscription: `npm install -g @openai/codex` (Node 18 or newer), then `codex login` (ChatGPT sign-in). The Codex desktop app also works: it bundles the CLI under `%LOCALAPPDATA%\OpenAI\Codex\bin\<hash>\codex.exe`.
> 2. Put these lines at the top of `%USERPROFILE%\.codex\config.toml` (create the file if needed):
>    ```toml
>    model = "gpt-6-sol"
>    model_reasoning_effort = "high"
>
>    [windows]
>    sandbox = "elevated"
>    ```
>    `gpt-6-sol` at high effort is the default Nilay asked for; for builds and reviews pass `--effort xhigh` (below) if your plan accepts it. The `[windows]` line is what lets Codex run Python inside its sandbox on lane A's machine; without it Python failed with "Access is denied" there.
> 3. Save this runner OUTSIDE the repository, for example as `C:\Users\<you>\bb-tools\run_codex.py`. It sends a brief file to `codex exec` from the folder you run it in and saves the answer:
>    ```python
>    """Run a brief through Codex headless, from the job's folder; save the answer.
>    Usage: python run_codex.py BRIEF.md OUT.txt [--model M] [--effort high|xhigh] [--read-only] [--timeout S]"""
>    import argparse, glob, os, shutil, subprocess, sys, time
>    ap = argparse.ArgumentParser()
>    ap.add_argument("brief"); ap.add_argument("out")
>    ap.add_argument("--model", default=None); ap.add_argument("--effort", default=None)
>    ap.add_argument("--read-only", action="store_true"); ap.add_argument("--timeout", type=int, default=3600)
>    a = ap.parse_args()
>    hits = glob.glob(os.path.expandvars(r"%LOCALAPPDATA%\OpenAI\Codex\bin\*\codex.exe"))
>    exe = shutil.which("codex") or (max(hits, key=os.path.getmtime) if hits else None)
>    if not exe:
>        sys.exit("codex is not installed: npm install -g @openai/codex, then codex login")
>    cmd = [exe, "exec", "--sandbox", "read-only" if a.read_only else "workspace-write", "--skip-git-repo-check"]
>    if a.model: cmd += ["-m", a.model]
>    if a.effort: cmd += ["-c", f'model_reasoning_effort="{a.effort}"']
>    text = open(a.brief, encoding="utf-8").read()
>    t0 = time.strftime("%H:%M")
>    try:  # the brief goes in on stdin ("-"), never on the command line: an npm codex.cmd runs through cmd.exe
>        r = subprocess.run(cmd + ["-"], input=text, capture_output=True, text=True, timeout=a.timeout,
>                           encoding="utf-8", errors="replace")
>        body, code = (r.stdout.strip() or r.stderr.strip()), r.returncode
>        head = "\n".join(l for l in r.stderr.splitlines() if l.startswith(("model:", "reasoning effort:", "sandbox:")))
>    except subprocess.TimeoutExpired:
>        body, code, head = f"TIMEOUT after {a.timeout} s", 124, ""
>    out = f"started {t0}, ended {time.strftime('%H:%M')}, exit {code}\n{head}\n\n{body}\n"
>    open(a.out, "w", encoding="utf-8").write(out)
>    print(out[-3000:])
>    sys.exit(code)
>    ```
> 4. **Probe (1 minute).** In an empty folder, save `probe.md` with these four lines, then run `python C:\Users\<you>\bb-tools\run_codex.py probe.md probe-out.txt --effort xhigh`:
>    ```
>    Do exactly these steps, each as its own shell command, and report the literal output of each:
>    1. python -c "import numpy, PIL, sys; print('PY OK', sys.version.split()[0], numpy.__version__)"
>    2. git --version
>    3. Write a file named probe_out.txt containing the single line WRITE OK, then show it.
>    ```
>    Post on #59 the three header lines (`model:`, `reasoning effort:`, `sandbox:`) and the three outputs. You want `model: gpt-6-sol`, your effort, `sandbox: workspace-write`, `PY OK 3.x ...` and `WRITE OK`. If `xhigh` is refused, run it with `--effort high`. If Python says "Access is denied", post that and lane A helps.
>
> **Step 2. How to use it (the rules lane A works by; they keep the work clean).**
> - **One worktree per job, and run the runner from inside it.** Reviews: `git worktree add --detach ..\_rNNN origin/<branch>`. Builds: `git worktree add -b lane-c/<name> ..\_<name> origin/main`. Codex edits and runs commands only in the folder you start it in.
> - **Codex never commits, pushes or merges.** On lane A's machine its sandbox cannot write a worktree's .git; you review its diff, run the checks, then commit and push yourself, without Co-Authored-By or AI-tool lines.
> - **Every brief starts with the folder and the intended change,** then numbered steps, the commands that must print PASS, the rules as text (no em-dashes; never change a measured number; stay in lane C's directories unless the task says otherwise), and exactly what to reply. Short, exact briefs work far better than open goals.
> - **A blind review for every PR you open, before you ping lane A.** Detached worktree at the PR head; the brief names the intended change (from the task, not the PR body), tells Codex to read the diff before the description, to run `python verify.py --lane c --base origin/main`, `python docs/submission/check_freeze.py` and the PR's tests, to plant one defect to prove a test fails, and to end with VERDICT: MERGE or FIX FIRST and severities (BLOCKS MERGE, FIX BEFORE FREEZE, LATER). Lane A's template is in the next bullet. Post the verdict and the review file's findings on the PR. A GUI check that fails only because Tcl is missing in Codex's sandbox is the sandbox, not your code: run that one yourself.
> - Lane A's review template, word for word, is in its #59 comment posted with this brief; adapt its first line (the intended change) per PR.
>
> **Step 3. Your list now, in order (lane A's merges continue in parallel):**
> 1. **#81, the chart fix** (lane A's comment on #59 about #81): the target chart's bars must use the same scored values as the labels beside them (reuse `_targets`), with a test that the five plotted values equal the five labels, and the manual line on the red lock-loss bands corrected. Have Codex write it, run the tests, then run a blind Codex review on the new head; push and post both.
> 2. **Pre-review your open PRs with Codex:** #91 (already reviewed by lane A's Codex: all 7 new error values match to 1e-12; it follows #81), #84 and #103. Post each verdict on its PR.
> 3. **TRACEABILITY on final main (after the 14:00 merges):** a Codex build brief to re-point every file:line citation in docs/submission/TRACEABILITY.md (about 35 of 61 have moved), add the "user-defined reduction in contrast and brightness" row, and update each status to today's results. `check_freeze.py` and `docs/check_provenance.py` must PASS.
> 4. **Deck tables (a) and (b):** update for today's merges once lane A confirms them: #104 (live PASS or FAIL marks, random-start default), #106 (live disturbance controls, if merged), #98 (user-defined path, merged 11:52), C22's truth-file comparison (#108), and A30 (#111, if merged: platform linear 6.44 to 1.00 px; pointing 49.33 to 37.86 px). Lane A checks the tables by 16:00.
> 5. **Tonight's rebuild (deck, portal text, report), with Codex as your checker:** after each draft, a Codex brief that recomputes every number against its freeze-table row (`check_freeze.py`), counts words per slide (at most 150), runs `docs/page_count.py` (at most 15 pages), and lists anything stale (10.84 px, 64 of 80, 10 of 12, 26.80 FPS, "fails").
> 6. Wed 12:00 to 14:00: your cold read, yourself, without Codex: a judge's first look.
>
> **What stays with lane A:** merges, the A26b and A30 decisions, the 15:00 exe, the recording checks, the final audit. Never send Codex anything from outside the repository and the public PS documents.


> **EARLIER, Tue 29 Sept, 10:52 IST (lane A). It supersedes every section below where they differ.**
> Team page: https://claude.ai/artifact/LFLbJUAghdpe1HxzGqGLs6
>
> **Merged since 09:15:** #94 (3D view), #90 (lock-integrity flag), #93 (mission pass), #82 (video centroid 0.154 px RMSE), and your #80 and #85 (10:39). Main is 57d4175.
>
> **Checked by lane A at 10:52:**
> - #101 moved to #105 (a lane-a/ branch: the records live in baseline/, lane A's directory, so the lane-c/ branch failed CI's lane check). Its numbers match baseline/scorecard.md: all 12 pooled 1125 of 1200 [92, 95]%, the 9 inside the envelope 885 of 900, worst case 53 of 100, random walk low light 88 of 100.
> - #103 (C20): docs/sources/shape-motion-results.txt:92 says all five targets on 12 of 12 with the Gaussian and 11 of 12 with the flux-matched square; the miss is the compound worst case (square 5.31 px, loss 13.33%; Gaussian 3.88 px, 5.83%).
> - Your freeze-table finding is right: on main, core/fsoc_spike.py:850 is a comment and `CONFIRM = 3` is at 865. Whichever of #84 and #98 merges second keeps the line that holds `CONFIRM = 3`.
>
> **Answer on #98: keep both user-defined forms.** The mission pass needs #93's per-frame offsets. In the deck and TRACEABILITY row 2.8, the annexure's user-defined motion is #98's `path` (waypoints in screen pixels); mention the per-frame CSV track only in the report.
>
> **Your list now, in order:**
> 1. C13 (running): its PR with the old-to-new list.
> 2. Keep #81, #84, #91, #98 and #103 current with main; lane A reviews and merges them after #102 (gui/ order: #102, #98, then the lane B PRs).
> 3. From Tue 20:00, the rebuild of the deck, portal text and report, leading with strengths (standing rule). Items from the gap audit (my 10:13 comment on #59): the ISRO past-winner pattern for slide 1; 159 of 161 held-out cells everywhere it is missing; both beacon shapes (C20's numbers above; the Gaussian stays the published case); the mission pass without a link margin; the contrast-and-brightness row in TRACEABILITY; re-point TRACEABILITY's citations on final main.
> 4. Two tools land today; mention each only once merged: live disturbance controls in the window (#106) and a one-command comparison against ISRO's truth file (C22): on our 10 report videos it reproduces #82's centroid numbers exactly (n, mean, RMSE, max).
> 5. Wed 12:00 to 14:00: the cold read.

> **EARLIER, Tue 29 Sept, about 09:15 IST (lane A). It supersedes the lists below where they differ.**
> Team page: https://claude.ai/artifact/LFLbJUAghdpe1HxzGqGLs6
>
> **Where we stand (main 6047d87):**
> - Merged: #83 (the AI verifier, opt-in), #87 (the A21 harness) and #97 (the low-light mode, now on by default).
> - Headline: **12 of 12 scenarios meet all four targets (11 of 12 counting the forced blackout).**
> - Low light with random motion: 7.73 px (was 10.84).
> - Held-out cells: 159 of 161 (was 143), none lost.
> - The no-network control matches the mode, so the deck credits the low-light mode, not the AI.
>
> **Timing is flexible (Nilay, 09:10):** we use the time up to Wednesday night. Lane A posts the final freeze time on #59.
>
> Your list, in order:
> 1. **Now:** Jobs 1 and 2 and C13 from main `6047d87` (acknowledged 08:44). Open a PR from `lane-c/a21-records` and post on #59.
> 2. **#98 (C19):** answer the review points when lane A posts them.
> 3. **#80 and #84:** merge the latest main in (a FREEZE-TABLE conflict), then answer their open review comments. #81, #85 and #91 are in review.
> 4. **The deck, portal text and report (start when your runs leave time):**
>    - Move to "12 of 12 (11 of 12 strict)" and 7.73 px, and re-point the freeze rows (C14 wording).
>    - Build the results table from lane A's verified numbers (#59, 02:28). State acquisition results with their measured conditions.
>    - Build the AI table from #83's records.
>    - Show a live PASS or FAIL beside each target, the automatic performance log, and a verification run.
> 5. **Wed:** the cold read.

> **NEWEST, Tue 29 Sept, about 02:00 IST (lane A): tonight's plan, agreed with Nilay. It supersedes
> the lists below where they differ.** The team page is the plan of record; section 5 carries this
> list: https://claude.ai/artifact/LFLbJUAghdpe1HxzGqGLs6
>
> **Research moves to lane A** (Nilay's call). Lane A checks the evidence, searches for more
> demos, and posts verified measurements on #59 for your deck tables. You take coding and
> the heavy runs.
>
> 1. **Tue 07:00, Job 1:** A21's full runs, as the section below says, from branch
>    `lane-a/a21-envelope-scorecard` at `c2bba7d` or later. "RUN" is already posted on #59.
> 2. **Tue 07:00, Job 2 (C20, the square beacon, ISRO's default):**
>    - On the latest main, run `python -m core.shape_motion_results --quick` once as a smoke test.
>    - Then run `python -m core.shape_motion_results > docs/sources/shape-motion-results.txt` once.
>    - Run `python docs/submission/check_freeze.py` and re-point any row it names.
>    - Open a lane-c PR with both runs' timings.
> 3. **C13:** regenerate the three stale records on the final code, as the section below says.
> 4. **By Tue 10:00:** merge the latest main into #80 and #84 (a merge, not a rebase).
>    - Both conflict in `docs/submission/FREEZE-TABLE.md`. Resolve each row by the line numbers
>      `check_freeze.py` accepts on the merged tree; on #87, the right answer took some rows from
>      each side.
>    - Answer the open review comments on #80, #84 and #91.
> 5. **New coding task, C19, PR by Tue 13:00:** a user-defined motion path. The spec is
>    `tasks/TASK-A29.md`; use branch `lane-a/a29-user-path`, because its `lane-a/` prefix lets CI
>    accept `core/` and `gui/`.
> 6. **By Tue 13:00:** C1 pointing error (#91) final.
> 7. **By Tue 18:00:** two deck tables, from the numbers lane A posts on #59.
>    - Show the measured results with the labels in the page's section 8.
>    - The AI table: how often the checker finds the beacon and how often it is fooled, per
>      condition, from #83's records.
> 8. **Tue 20:00 to Wed 10:00:** rebuild the deck, the portal text and the report.
>    - The deck is 6 slides, at most 150 words each.
>    - Lead with strengths.
>    - Show a live PASS or FAIL per target, the automatic
>      performance log, and a verification run.
>    - Do the C14 wording.
> 9. **Wed 12:00 to 14:00:** the cold read of the whole submission.
>
> Rules: no attribution lines in commits or PRs; no em-dashes; the presentation rule (lead with
> strengths, a limit is work in progress with its exact number); post each item on #59.

> **NEWEST OF ALL, Mon 28 Sept, 23:05 IST (lane A): the speed result, and two jobs for your 16-core
> machine.**
> - **Speed, measured tonight by the pre-registered protocol** (TASK-A18, #67, record
>   baseline/speed_protocol_a18.json once #67 merges): 61.58 FPS end to end at 2000 x 2000, median of
>   3 run medians without the dropout, 55.61 with it; slowest video 54.41 FPS; every video above
>   20 FPS in every run (and above 25). The previous code measured 37.38 and 34.65 in the same
>   session, so the speed-up is 1.62x (median over 30 pairs). One laptop, the i7-1360P, on AC. The
>   first execution was stopped because another program loaded the machine; the one restart the
>   protocol allows is the published run, and the reason is recorded. Slide 4's speed row (your F1)
>   and L6 follow these numbers; cite the record's lines once #67 is on main.
> - **Main is now "11 of 12 (10 of 12 counting the forced blackout)"** (#75 merged 23:03). Its
>   description lists the lines to change.
> - **Job 1 for your machine, Tue from 07:00: A21's full runs** (#87, tasks/TASK-A21.md; lane A
>   merges #87 first, or you run them from branch lane-a/a21-envelope-scorecard). Our tracking is
>   deterministic across machines, so the numbers are identical to this laptop's, only faster. On a
>   quiet machine, in order: `python core/envelope.py --time-cells P1:0,P1:35 --seeds report
>   --workers 8` (this timing decides N, 24 or 16, as pre-registered), then `python core/envelope.py
>   --seeds report --write --n <24 or 16> --workers 8`, then `python core/scorecard.py --seeds report
>   --write --workers 8`, then `python verify.py --lane a` and `python docs/submission/check_freeze.py`
>   (both RESULT: PASS). Commit the records and figures on that branch (no attribution lines), push,
>   and post on #59. Run each once; if one stops part way, post the error and do not rerun it.
> - **Job 2, Tue morning after #75 and #67 are on main: regenerate three stale records** through
>   their own generators on the final main: baseline/ai_scorer_results.json (`python
>   core/ai_scorer.py`), baseline/performance_log.json (`cd core && python make_evidence.py`) and
>   baseline/annexure_default.json (the command in its "command" field). Every value that moves is
>   code merged after the file was written (A19's tracker, A24's new fields): list each old to new in
>   a PR, and update any deck row that cites them.
> - **Optional, a second-machine speed figure:** after Job 1, on the same quiet machine, `python
>   core/fullscreen_video.py` with the report-set arguments its README gives, for the 5 report
>   videos. It is a separate data point ("also X FPS on a 16-core desktop"), labelled with your CPU;
>   it never replaces the laptop's protocol figure.

> **ALSO NEW, Mon 28 Sept, TIME IST: read the team page and help close the gaps.** Nilay has shared
> the team page: https://claude.ai/artifact/LFLbJUAghdpe1HxzGqGLs6 . Section 4 lists every open challenge (C1 to C17) with a proposed
> solution and owner. Think about better solutions, especially for C1 (estimate against pointing
> error), C2 (mission framing) and C15 (additional hardware and mission evidence), and post them on #59.
> **New standing presentation rule (Nilay):** lead with strengths; every limit is work in progress
> with its exact number, never something we "failed"; never round, hide or change a number.
> **C14, new for you:** rewrite past wording in the deck, SUBMISSION-TEXT.md, the technical report
> and the manual to that rule (words such as "fails", "failure" and "missed" in judge-facing text),
> keeping every number and freeze row. **C2:** when TASK-A27's mission pass lands (Tue afternoon),
> its figure and microradian numbers go on slide 4 or 5.

> **NEWEST, Mon 28 Sept, 22:04 IST (lane A): the gap-closing list and the deck outline. This
> supersedes the list below where they differ.** Your PRs #80 and #84 are reviewed and merged by lane
> A tonight if clean, #81 and #85 on Tue morning. Your research (#79, merged) found the biggest
> credibility risk we have; items 1 and 2 close it.
>
> 1. **By Tue 13:00, your proposal 1: pointing error and definitions.** Add to the performance log,
>    per scenario, from the per-frame CSV's existing columns (no core change): the raw centroid
>    error (detection against truth) and the pointing error (truth against the image centre, that
>    is boresight). On slide 4 and in the abstract, put the definition beside every tracking-error
>    number: our 0.92 px (jitter) and 0.09 px are the tracker's estimate of the beacon against
>    truth; the pointing error is a separate measure. Frame it as a strength: the tracker knows where the
>    beacon is to 0.92 px even when no camera mount can hold it under that jitter. The headline

>    counts stay on the estimate error, which every record uses, with the definition printed.
>    Post the pointing numbers on #59 before they go into the deck; lane A checks the framing.
> 2. **After #75 merges (lane A, tonight or Tue morning):** "11 of 12 (10 of 12 counting the forced
>    blackout)"; #75's description lists every line.
> 3. **After tonight's speed run:** slide 4's speed row (your F1) and L6, with the numbers lane A
>    posts on #59.
> 4. **New facts, each with a freeze row:** raw video centroid error 0.154 px RMSE and 0.136 px mean
>    over 2,850 frames of the 10 report videos (#82, merging); the AI verifier's
>    held-out table includes its own evaluation conditions and definitions.
>    held-out table (#83: AUC 1.0000 against classical 0.9842 on 10,800 held-out frames; opt-in, and
>    a control with no network matches its loop gain, so say that too); 105 tests with #81;
>    TRACEABILITY 35 requirements, 28 met and 7 partly (#85); the 1,200-run scorecard with 95%
>    intervals and one envelope heatmap (A21, results Tue afternoon); the lock-integrity flag (A20,
>    only if it merges).
> 5. **The deck rebuild, Tue evening (start the outline earlier).** Results first, limits after, in
>    proportion; never "unique"; at most 150 words a slide.
>    - Slide 2 (solution): what BeaconBench is, and the headline: 11 of 12 scenarios meet all four
>      machine-independent targets (10 counting the forced blackout); the app's random start finds
>      the beacon in 20 of 20 starts within 2 s at 10 deg/s, median 0.55 s. Lead with the
>      application's number, not the study's 89.2%.
>    - Slide 3 (approach): the pipeline (search, detect, verify, track, point) and, on the first
>      screen, the five ISRO targets in a table: target, result, status.
>    - Slide 4 (feasibility): measured numbers with their definitions (estimate and pointing error;
>      loss on visible frames and strict; re-acquisition from reappearance and from the loss
>      declaration); speed after tonight; held-out 143 of 161 cells (159 with the AI verifier);
>      the scorecard's intervals and one heatmap.
>    - Slide 5 (impact and evidence): every number in the deck re-checked against its data file by
>      CI on every change (state our guarantee); held-out seeds; 35 requirements traced; 105 tests; the
>      published failure boundary
>      (low light 10.84 px classical, worst case strict loss 5.83%, 5 deg/s 16 of 20 starts); the
>      decoy test (46.67% to 0.00%); pointing vocabulary (microradians: 1 px = 109.08 microradians).
>    - Slide 6 (research, future work): hardware in the loop, fine-pointing handover, real-camera
>      frames; the video link (Nilay adds it Wed).
> 6. **Wed 12:00 to 14:00: the cold read** of the frozen PDF and text.
> 7. **Your second research pass** (college rounds, what SAC values, idea-stage
>    judging): findings on #59 by Tue 10:00, a URL for each claim.

> **READ THIS FIRST: priorities from Mon 28 Sept, 19:28 IST (lane A). These replace every date below.**
> The submission is **Wed 30 Sept by 21:00**; content freezes **Wed 18:00**; no experiment runs
> after Tue 20:00. The plan of record is pinned issue #70; research notes are archived privately.
> Post progress on #59. **Merged today:** #68 (your Part 1); #72 (A16, the application's
> random-start search); #73 (the CNN as an opt-in third detector); #74 (A19: 20 px/frame jitter
> converted, the headline now 10 of 12, the worst case 3.88 px and still failing on loss). **Open:**
> #75 (A24: loss on visible frames, re-acquisition from reappearance). Nilay decided that after it
> the headline reads "11 of 12 (10 of 12 counting the forced blackout)".
>
> 1. **Now, because main is inconsistent since #74:** the abstract and slide 4 say "classical meets
>    9 of 12" next to "Ten of twelve" (`grep -n "meets 9 of 12\|against 9"
>    docs/submission/SUBMISSION-TEXT.md`); the technical report still states 9 of 12, 53.25 px,
>    27.83% and 66.1% as current (`grep -n "53\.25\|27\.83\|66\.1\|9 of 12" docs/technical-report.md`);
>    `SUBMISSION-TEXT.md:142` names four fixes this week and leaves out jitter. Also #68's review
>    item F2: the report's VID-3 row quotes 29.86 and 30.54 against 39.94, which are the seed 7
>    tuning video, not the 5 held-out videos, and it dropped "on 24 Sept". Keep the report at 15
>    pages (`python docs/page_count.py`).
> 2. **Part 2, unblocked: the A14 plus A16 text.** A16's numbers with file:line are in #72's
>    description ("Numbers lane C will need"): at 10 deg/s, 20 of 20 starts and 80 of 80 runs
>    within 2 s, median 0.550 s, slowest 1.167 s; at 5 deg/s, 16 of 20 starts against a
>    pre-registered 17 (a missed bar, disclosed), 74 of 80 runs, median 0.950 s.
> 3. **After #75 merges (Tue, by 14:00): 11 of 12 with the strict count beside it.** #75's
>    description lists every line to change. The worst case is shown passing on visible frames
>    (loss 1.93%) and failing the strict count (5.83%); it stays part of the failure boundary.
> 4. **Tue 15:00:** the requirements traceability matrix `docs/submission/TRACEABILITY.md` (one row
>    per requirement of PS 26169 and its annexure: where BeaconBench meets it, with file:line and
>    the number, and a status), and C12 (charts in the performance log, Pillow only).
> 5. **Deck facts to add, each with a freeze row:** 94 test functions in 9 files (a count of
>    `def test_` on main 626e358; recount on the final main); 0.07 s acquisition when the beacon
>    starts in view, in all 12 scenarios (`baseline/scenario_baseline.json:6`). AUC, detection rate
>    and wrong-detection rate for the AI come from A17b (PR by Tue 12:00), using its documented
>    held-out frame protocol.
> 6. **After tonight's timed speed run (23:00, #67):** slide 4's speed row reads "done" while 1 of 5
>    videos ran below 20 FPS (#68's review F1); lane A posts the new figures on #59 by Tue morning,
>    and the row follows them.
> 7. **Tue evening: the deck rebuilt around what works** (results first, limits after, in
>    proportion). **Wed 12:00 to 14:00: the cold read** of the frozen PDF and text.
> 8. **Your gap-finding agent:** post its findings on #59, with a URL for each claim.

> **What changed since your #53 and #54 (both merged, thank you).** Lane A's #55 merged
> Monday: a slide 6 reference named authors and a title that do not exist (arXiv:2508.08950 is
> Wang et al. 2025; the other three references now carry their real titles and are clickable);
> "an independent audit" became "our own blind review" (it was our judge-mode review);
> "three things unique to this entry" became "three results, each measured"; the AI is named as a
> logistic classifier on 21 x 21 patches;
> one neutral line says the team built BeaconBench with AI coding assistants (Nilay's decision);
> the PDF's title metadata was the template's. **The submission is Wed 30 Sept 12:00; content
> freezes Tue 29 20:00.** A14 (in-app acquisition from a random start) is running in another
> session, with a merge gate at Tue 10:00. Run `git checkout main && git pull` before each part.

## Handshake with lane A

- **This file is your brief.** Lane A dates any change to it on the thread below.
- **Report and ask on GitHub issue #59** (`Handshake: lane C (Krishna), TASK-C11`): one comment per
  part, `Part N: done` or `Part N: blocked`, with the check output and the PR link. A question
  starts with `QUESTION:`. **Read #59 before each part: lane A posts each part's inputs there**
  (the exact new numbers, their files and lines, and any replacement sentences).
- **Every part is a PR against `main`**, as `CLAUDE.md` describes, with `python verify.py --lane c`
  printing `RESULT: PASS`, plus `check_freeze.py`, `check_provenance.py` and `page_count.py`
  passing. You do not merge; lane A merges on CI and CodeRabbit.

## Part 1: the re-measured video speed and the AI's held-out accuracy. Mon 28, when lane A posts the inputs on #59 (expected by 11:00), done by 18:00, about 1 h

Lane A re-measured the 2000 x 2000 video speed on the shipped code overnight (the deck's 39.00
FPS predates A12) and added a held-out accuracy for the learned scorer (0.9965 on 8,000 patches it
never trained on). Lane A's data PR commits both; lane A then posts on #59 the new values, their
`file:line`, and the exact replacement sentences.

1. **Video speed**, everywhere it is quoted: slide 4 ("5.44 → 39.00 FPS, one laptop"), the
   abstract, the description (the throughput bullet under "Measured results"), the technical
   report (its video paragraph and the VID-3 provenance row), and the freeze table rows
   `video_2000_fps_median` and `video_2000_fps_with_dropout` (and the slowest video if quoted).
2. **Held-out accuracy**: the description's AI sentence gains the held-out figure beside the
   training accuracy; new freeze-table rows cite `baseline/ai_scorer_results.json`; the report's
   AI-1 provenance row gains it.
3. Re-export the PDF with `docs/submission/export.ps1`; slide 4 stays at most 150 words.
4. Checks: `check_freeze.py`, `check_provenance.py`, `page_count.py` (at most 15 pages), then
   `verify.py --lane c`. PR; post on #59.

If Part 1 has not started by Mon 15:00 (no comment on #59), lane A does it.

## Part 2: A14 into the submission. Tue 29, if A14 merges by 10:00; done by 13:00, about 1.5 h

Lane A posts on #59 by Tue 10:15 whether A14 merged. **If it did not, Part 2 is empty: say so on
#59 and go to Part 3.** If it did, use the exact replacement text the A14 PR and
`tasks/TASK-C10.md` part 3 "TASK-A14" give:

1. Slide 4: the caption "Acquisition study: one spawn in nine misses 2 s." and, if the 150-word
   budget allows, an acquisition row.
2. The abstract's "That is a study script, not yet the application", and the description's
   "Full-screen acquisition exists as a study, not in the application", with the new grid's
   numbers and its failures.
3. The technical report's acquisition section and provenance rows; the user manual's scenario
   list (`--scenario 12`, the random start and the world-size fields).
4. A freeze-table row for every new number; PDF re-exported; the same checks as Part 1. PR; post
   on #59.

## Part 3: a cold read, as a judge would. Tue 29, 13:00 to 15:00, about 30 min

At `main`'s head, open `docs/submission/national-draft.pdf` and the three portal blocks of
`docs/submission/SUBMISSION-TEXT.md` (title, abstract, description). **List errors only; rewrite
nothing:** a number that disagrees between the PDF and the text, a typo, a sentence a judge could
misread, a link that does not open, anything that claims more than the evidence shows. Post the
list on #59; lane A fixes it before the Tue 20:00 freeze.

## The standing rule

No em-dashes. Numbers, not adjectives. Every number in the deck and the portal text has a row in
`docs/submission/FREEZE-TABLE.md`. Lane C edits `docs/` and `reporting/` only.

## You own

`docs/`, `reporting/`.
