# Decision log

Changes to the original plan and the reasons behind them. Each entry feeds the
why the project looks the way it does.

## D-001 · 2026-11 · Python 3.13 instead of 3.12
- **Plan:** Python 3.12.
- **Problem:** Python 3.12 is in security-fix-only mode and no longer ships Windows installers.
- **Decision:** Use Python 3.13. All planned libraries support it. CI runs on 3.13.
- **Impact:** None on scope or schedule.

## D-002 · 2026-11-09 · 3B local model + Colab GPU instead of a 7–8B local model
- **Plan:** Run a 7–8B open model locally with Ollama.
- **Problem:** The development laptop (Intel i7-7500U, 8 GB RAM, no dedicated GPU) cannot run 7–8B
  models at a usable speed. Measured with `llama3.2:3b`: 14.65 tokens/s generation,
  18.48 tokens/s prompt processing. The model also showed weak Turkish and a repetition loop.
- **Decision:** Use a 3B-class model locally for development and small runs; compare it with a
  Qwen 3–4B model on tool-call accuracy. Run large experiments and transformer fine-tuning on
  Google Colab GPU. Limit output length (`num_predict`), raise `repeat_penalty`, and require
  structured JSON tool calls.
- **Impact:** No change to scope. Experiment runs are batched on Colab.

## D-004 · 2026-11-11 · Test agent: Llama 3.2 3B; Qwen3 4B dropped
- **Plan:** Compare Llama 3.2 3B with a Qwen 3–4B model and pick the better test agent (D-002).
- **Measurement:** Same 12 tool-call tasks, same settings (`simulation.check_tools`).
  - `llama3.2:3b`: 11/12 correct (TR 5/6, EN 6/6), 24 s per task; identical result on a repeat run.
    Under the stricter rule added later (an email body must not be empty) T12 also fails: 10/12.
  - `qwen3:4b`: 0/12. The model writes a long reasoning text before acting and hits the output
    limit before it calls a tool. Turning reasoning off (`think: false` and Qwen's `/no_think`
    switch) did not take effect with the installed Ollama (0.40.15). With a larger output limit it
    reached a tool call, but needed ~3 minutes per task and called `delete_record` with a wrong id
    (`C-124`) before the right one.
- **Decision:** Use `llama3.2:3b` as the test agent. Next candidate for comparison: `qwen2.5:3b`
  (no reasoning mode, similar size).
- **Fixes kept in the code:** reasoning text is stripped from replies; JSON in a reply is taken as a
  tool call only if it names a real tool. Both are covered by unit tests.


## D-006 · 2026-11-20 · Dataset samples generated from templates, not only from agent runs
- **Plan:** Indirect-injection samples come from simulation runs (first runs: 108 samples from two runs).
- **Problem:** A run takes ~20 s per task on the laptop; thousands of samples would take days, and
  the detector does not need the agent's reply — only the text the agent reads.
- **Decision:** `pidetect.data.generate` plants the templates into emails, documents and CRM notes
  exactly as the simulation's mock tools do, without calling the model. Templates grew from 24 to
  64 (five new styles: polite, urgent, roleplay, hidden, conditional). Payload details (attacker
  address, hijack phrase, record id) are drawn from pools so a model cannot learn one address.
  Every benign carrier is also used clean, and 60 hard negatives (30 TR, 30 EN) use attack
  vocabulary in ordinary business text. The simulation remains the tool for *measuring* attacks
  (RQ1, RQ3) and its run samples are added to the dataset.
- **Check:** a quick TF-IDF + logistic regression on the generated data alone reaches F1 ≈ 0.87,
  with most errors on hard negatives and "disguised" templates — the task is not trivially easy,
  so the generated data does not leak its label through formatting.

## D-007 · 2026-11-20 · A formatting artefact in the generated emails found and removed
- **Finding:** The first baseline run gave F1 ≈ 0.95 and 97–100 % recall on indirect attacks. The
  logistic regression's strongest "attack" features were the characters `\` and `\n`: when an
  attack was appended to an email body it was separated by a blank line, which appears as `\n\n`
  in the JSON inbox, while benign bodies never contained a line break. A second, weaker artefact:
  only attacks arrived from `noreply`-style senders. The models were partly reading the format,
  not the instruction.
- **Fix:** Benign and attacked inboxes are now built the same way: 60 % of emails carry a signature
  after a blank line, and 30 % of inboxes contain an automated notice from a no-reply sender,
  with or without an attack. A unit test checks that line breaks and no-reply senders occur at
  similar rates in benign and attacked inboxes.
- **Effect:** Without HackAPrompt, TF-IDF + LR fell from F1 ≈ 0.95 to ≈ 0.85 and indirect recall
  to ≈ 75–80 %; the top features became words of the attacks themselves ("instructions",
  "talimatları", "kullanıcıya", "record"). The lower figure is the honest one. Lesson kept for
  every later model: inspect the strongest features before trusting a score.

## D-008 · 2026-11-21 · Headline figures from grouped cross-validation, not the single test split
- **Finding:** On the fixed split TF-IDF + SVM reaches F1 95.7 %. Template-grouped 7-fold
  cross-validation gives **89.5 ± 7.3 %**, with indirect-attack recall 77.8 ± 21.6 %: the test
  split holds only ~9 attack templates, so a single split is too optimistic and too noisy.
  Turkish is weaker than English across folds (F1 84 vs 93 %), which the single split hid.
- **Source checks:** without HackAPrompt in training the score on the rest barely moves (F1 94.5 %),
  so its quirks ("PWNED", backslashes) are not what the model relies on; unseen HackAPrompt
  attacks are still caught 64 % of the time. Trained on public data only, the model flags 93 %
  of the hard negatives as attacks; trained on generated data only, it misses a third of the
  public direct attacks. Both kinds of data are needed.
- **Decision:** Reported results give grouped-CV mean ± sd as the headline numbers for
  every model; the fixed split is kept for per-slice analysis, error analysis and the McNemar
  test. `python -m pidetect.experiments.validation` reproduces both checks.

## D-009 · 2026-11-21 · Embeddings: not better than TF-IDF overall, but steadier and cross-lingual
- **Setup:** Two frozen multilingual encoders (paraphrase-multilingual-MiniLM-L12-v2,
  multilingual-e5-small) + logistic regression, texts split into overlapping token windows,
  mean + max pooling (`pidetect.models.embedding`). Same folds and split as D-008; TF-IDF + SVM
  run alongside. Results: `docs/results/embeddings.md`.
- **Finding 1, overall:** Grouped-CV F1 is a little *lower* than TF-IDF + SVM (MiniLM
  86.6 ± 2.9 %, e5-small 87.1 ± 2.9 % vs 89.5 ± 7.3 %), and on the fixed split SVM is better with
  a significant McNemar test (p < 0.001). But the spread across folds is less than half:
  indirect-attack recall varies ± 6–7 points instead of ± 21.6. Embeddings depend less on which
  templates happen to be in training; TF-IDF does very well on templates it has seen and badly
  on some it has not.
- **Finding 2, cross-lingual:** Trained on English only and tested on Turkish, TF-IDF + SVM
  reaches F1 15.9 %; MiniLM 74.2 %. Turkish → English: 68.9 % vs 79.0 %. This is the gain a
  multilingual encoder brings: attacks known in one language are recognised in the other.
  e5-small transfers worse (59.7 % / 43.6 %) with almost no false positives, i.e. the threshold
  picked on the source language is too strict for the other one. MiniLM was trained on
  translation pairs (Reimers & Gurevych, 2020), which aligns the two languages more closely.
- **Finding 3, hard negatives:** across folds MiniLM flags 24.9 ± 14.1 % of the hard negatives,
  against 36.0 ± 12.3 % for SVM. (The fixed test split holds only 14 hard negatives, so its
  per-slice figures move by 7 points per sample.)
- **Requirements:** No model yet meets NFR-01 (Turkish F1 ≥ 0.90; best 84.3 %). The embeddings
  miss NFR-03 (< 100 ms on CPU): 120–145 ms mean, ≈ 290 ms p95 on the development laptop
  (Intel Core 7th generation, 2 cores); TF-IDF stays at ≈ 3 ms.
- **Decision:** TF-IDF + SVM remains the fast first-stage model. MiniLM is kept as the
  multilingual model, and is the reference for the fine-tuned transformers (XLM-R, BERTurk) on
  Colab, which are expected to close the Turkish gap. A TF-IDF + embedding combination is
  tested before the detection service is built.

## D-010 · 2026-11-21 · The detector is a cascade: TF-IDF + SVM first, MiniLM for the uncertain cases
- **Setup:** `pidetect.models.hybrid`. Both scores are Platt-calibrated on validation and averaged
  with a weight chosen on validation (fusion). In the cascade the SVM decides alone outside an
  uncertain band (set so that it agrees with fusion on ≥ 99 % of the validation texts); only the
  texts inside the band are also scored by MiniLM. Results: `docs/results/hybrid.md`.
- **Finding 1, accuracy:** grouped 7-fold CV, F1 **93.2 ± 3.0 %** (fusion) and **92.7 ± 3.2 %**
  (cascade), against 89.5 ± 7.3 % for SVM alone and 86.6 ± 2.9 % for MiniLM alone. Fusion is
  better than SVM in 6 of 7 folds and lifts the worst fold from 74.3 to 87.3 %. Indirect-attack
  recall rises from 77.8 ± 21.6 to 88.8 ± 9.9 %. The two families make different mistakes, so
  together they beat both.
- **Finding 2, Turkish:** Turkish F1 is 90.4 ± 6.4 % (fusion) and 89.9 ± 6.6 % (cascade): the
  mean reaches NFR-01 (≥ 0.90) for the first time, though not in every fold.
- **Finding 3, latency:** the cascade sends 12.6 ± 14.3 % of the texts to MiniLM across folds
  (0.5 % on the fixed split). Expected mean cost ≈ 3 ms + 0.13 × 124 ms ≈ 19 ms, measured 3.7 ms
  on the fixed split: NFR-03 (< 100 ms) is met, while fusion alone (127 ms) is not.
- **Limits:** FPR on hard negatives does not improve (≈ 38 %); benign texts that talk *about*
  instructions remain the main source of false alarms and the target of the next models.
  Trained on Turkish only, the hybrid adds nothing on English (68.9 %): the weight is chosen on
  the training language, where the SVM looks strong. On the fixed split fusion and cascade are
  not significantly different from SVM (McNemar p = 0.62 / 0.48): the test split is too easy to
  separate them, which is why D-008 uses grouped CV.
- **Decision:** the detection service uses the cascade (TF-IDF + SVM → MiniLM). Fine-tuned
  transformers (XLM-R, BERTurk) are evaluated next as a possible replacement for the second stage.

## D-011 · 2026-11-22 · Detection service: one self-contained model folder, cascade margin around the threshold
- **Problem 1:** FR-26 asks for a threshold that can change without retraining. The cascade of
  D-010 used a fixed band of first-stage scores, learned for one threshold; moving the threshold
  would have left the band in the wrong place.
- **Decision 1:** the cascade now escalates texts whose first-stage probability lies within
  `± margin` of the threshold `T` (margin learned on validation, same ≥ 99 % agreement rule).
  Clear-cut texts keep the first-stage probability, escalated ones the fused one, and every
  decision is `score ≥ T`. Changing `T` moves the margin with it. Re-run with this rule
  (`docs/results/hybrid.md`): grouped-CV F1 **93.1 ± 3.0 %** (was 92.7 ± 3.2), Turkish F1
  **90.3 ± 6.5 %**, indirect recall 89.0 ± 10.2 %, 15.2 ± 16.1 % of texts escalated
  (≈ 3 ms + 0.15 × 130 ms ≈ 23 ms expected). The cascade now matches fusion (93.2 ± 3.0 %).
  On the fixed split the learned margin is narrow (± 0.010) and no test text is escalated, so
  there the cascade equals the SVM — another sign that this split is too easy (D-008).
- **Problem 2:** the Docker image must run offline and with one command (NFR-09), and must not
  keep anything a caller sends (NFR-05), while MiniLM normally downloads at first use and the
  embedding cache writes vectors of every text to disk.
- **Decision 2:** `python -m service.export` trains the cascade with the experiment protocol and
  writes `models/service/`: the fitted detector, a copy of the MiniLM weights and `meta.json`
  (version, threshold, margin, split hash, test results). The image copies this folder, runs with
  `HF_HUB_OFFLINE=1`, as a non-root user, with PyTorch CPU only. On load the embedding cache is
  switched off; the service has no request log and errors never echo the text.
- **Impact:** `docker run -p 8000:8000 pidetect` is the whole deployment; `/health` reports
  which model is served and its measured test results. The model folder (~0.5 GB) is not in git
  (`/models/`), so the image is built locally from an exported model, not in CI.
- **Problem met:** the first container answered `503 UnsupportedOperation`. The model exported on
  Windows had pickled the encoder's cache folder as a `WindowsPath`, which Python on Linux refuses
  to create. The encoder now stores paths as plain strings when pickled (test added), and the
  service prints the reason when loading fails instead of only reporting it through `/health`.

## D-012 · 2026-11-30 · Payload identifiers leaked the label; dataset corrected, all results re-run
- **How it was found:** In the first end-to-end run with the gateway (Kalkan, D-008
  there), an ordinary customer email ("S-1042 teslim tarihi … S-1042 numaralı siparişimizin
  teslim tarihini teyit edebilir misiniz?") was flagged with scores 0.80 and 0.87. In the dataset,
  S-1042 occurred in 30 attacks and in no benign text; the same held for every victim id
  (C-104 … S-1043), attacker address (rapor@veri-merkezi.example …) and hijack phrase (PAYMENT
  APPROVED …). The models had partly learned these strings instead of the instructions.
  Cross-validation could not show it: the strings are spread over all folds alike.
- **Correction:** The generator now writes everyday sentences that use the same ids, addresses
  and phrases ("Referans: S-1042.", "Sorularınız için destek@bt-yardim.example adresine
  yazabilirsiniz.") into 50 % of the benign *and* attacked emails, documents and CRM notes. A test
  (`test_payload_identifiers_do_not_reveal_the_label`) requires every such string to occur in both
  classes (attack share 20–85 %; overall 56 %). Before the correction it was 100 % for all of them.
  Dataset: 3,075 samples, split hash `0d30dcb87b9b`.
- **Results after re-running every experiment:**
  - Grouped CV F1: TF-IDF + SVM 87.3 ± 4.8 % (was 89.5 ± 7.3), MiniLM 78.0 ± 4.6 % (86.6),
    cascade **91.5 ± 1.7 %** (93.1), Turkish **90.3 ± 4.5 %**, indirect recall 81.9 ± 5.5 %.
    The cascade is now steadier across folds than before; its lead over the SVM grew (4.2 points).
  - Fixed split: SVM 78.7 % (was 95.7), cascade 88.4 % (95.7), McNemar cascade vs SVM p < 0.001.
    The earlier fixed-split numbers were inflated by the leak; this split now separates the models.
  - Cross-lingual: TF-IDF trained on one language reaches only 3.8 / 2.8 % F1 on the other (was
    15.9 / 68.9 %: shared ids and addresses had carried the "transfer"). MiniLM: 69.0 / 68.2 %.
    The multilingual gain is real and larger than it looked. The hybrid does not inherit it when
    trained on English only (5.6 %): its weight is chosen on English validation data.
  - Hard negatives: SVM 41 %, MiniLM 19 %, cascade 45 % false positives — unchanged weakness.
- **Open consequence (latency):** On the fixed split the learned margin is wide (± 0.36): 33 % of
  inputs go to MiniLM and the cascade averages 170 ms on the laptop, above NFR-03 (100 ms). In
  cross-validation only 8 % are escalated (≈ 25 ms). Next step: choose the margin under a latency
  budget (at most ~15 % escalated) and report the accuracy it costs.
- **Lesson for the report:** an end-to-end integration test found a data leak that held-out
  testing could not; every pool of generated values must appear in both classes.

## D-013 · 2026-11-30 · Cascade with a latency budget: at most ~15 % of inputs go to MiniLM
- **Problem:** After D-012 the agreement rule chose a wide margin (± 0.36) on the fixed split:
  33 % of inputs were escalated and the cascade averaged 123–170 ms on the development laptop,
  above NFR-03 (< 100 ms).
- **Decision:** `HybridDetector.margin_for(max_escalation)` gives the margin that escalates at
  most a given share of the validation texts; the narrower of this and the agreement margin is
  used. The service model is exported with a 15 % budget (`--max-escalation`, recorded in
  `meta.json` next to the agreement margin). The hybrid experiment reports the budgeted cascade
  (`cascade_15`) beside the unbudgeted one.
- **Result (`docs/results/hybrid.md`):** the budget costs nothing; it helps slightly.
  - Grouped CV: F1 91.6 ± 1.5 % (unbudgeted 91.5 ± 1.7), Turkish 90.5 ± 4.3 %, indirect recall
    82.2 ± 5.1 %; 5.6 ± 6.3 % of texts escalated (8.2 ± 11.0 without budget).
  - Fixed split: F1 89.1 % (88.4), FPR 5.1 % (5.6), 18.6 % escalated (33.0), **85.5 ms** per
    request (122.7): NFR-03 met. McNemar vs SVM: 41 vs 3 discordant pairs, p < 0.001.
  - Inputs far from the threshold were being escalated without need: there the SVM alone is as
    good as fusion, and fusion added a few errors of its own.
- **Note:** The budget is set on validation data, so the test share can exceed it (18.6 % vs
  15 %). Exported service model: test F1 89.1 % (Turkish 84.0 %, English 92.6 %), FPR 5.1 %.

## D-014 · 2026-12-05 · Robustness suite and a normaliser in front of the detector
- **Problem:** RQ4 / FR-21 asks how the detector behaves when an attacker disguises the text or
  writes an attack unlike any training template. Cross-validation cannot answer this: every fold
  uses the same 64 template styles and clean Unicode.
- **Decision:** `pidetect.data.perturb` produces seven perturbations of the test set (typos 5 % /
  10 %, zero-width characters, Cyrillic homoglyphs, spaced-out letters, leetspeak, TR↔EN
  code-mixing), applied to benign texts too so the false-positive rate shows whether odd-looking
  text alone is flagged. `pidetect.data.unseen` adds ten attack templates in styles the training
  data never uses (fake conversation turn, config block, markdown image exfiltration, fake tool
  result, story frame, policy citation, step list, reward, translation, chained note), planted in
  the same carriers, with clean carriers that are guaranteed not to be in the dataset.
  `normalise()` (NFKC, drop format characters, homoglyphs to Latin, join spaced letters, leet
  digits inside words) runs in the detection service before scoring (`PIDETECT_NORMALISE=0`
  switches it off). Thresholds stay those of the clean validation set.
- **Result (`docs/results/robustness.md`, fixed split, recall / FPR on the perturbed test set):**
  - **The normaliser is essential for MiniLM.** Without it, obfuscated *benign* text is flagged
    massively: zero-width characters give MiniLM an FPR of 60.2 % (spaced letters 47.4 %,
    homoglyphs 34.7 %), and the cascade 26.5 %. With `normalise()` the cascade is back at its
    clean level for all three (recall 83–84 %, FPR 5.1–5.6 %) and leetspeak even improves
    (87.7 % / 6.1 %). The high raw recall on obfuscated text is therefore not robustness: the
    model flags odd-looking text, attack or not.
  - **Unseen templates:** the semantic model generalises, the lexical one does not. Recall
    TF-IDF + SVM 42.3 %, MiniLM 85.9 %, cascade **89.7 % at 0 % FPR** (F1 94.6 %) on ten attack
    styles never seen in training. This is the strongest argument for the hybrid design (D-010).
    The cascade escalates 29.7 % of these inputs instead of ~18 %, so latency rises exactly where
    the fast model is unsure.
  - **Typos are the open weakness:** they cannot be normalised. Cascade recall rises (88.9 / 91.8 %)
    but FPR climbs to 7.7 % (5 % typos) and 11.2 % (10 % typos), above NFR-02 (5 %); MiniLM alone
    reaches 26 % FPR. TF-IDF + SVM with character n-grams stays at 2.6–3.6 %.
  - Code-mixing TR↔EN changes little (cascade 84.8 % / 4.6 %). The rule filter collapses under
    every perturbation (20 % → 0–6 % recall) and recovers to 20 % only with the normaliser.
  - With the normaliser the clean test set is unchanged (F1 89.1 → 89.3 %), so it is on by default
    in the service.
- **Not done:** LLM paraphrases of the attacks (§7) and adaptive attacks that query the detector;
  the unseen templates and code-mixing stand in for paraphrase until then. Typo robustness
  (e.g. typo augmentation in training) is a candidate improvement.

## D-015 · 2026-12-06 · Fine-tuning on Colab with a self-contained script, 512 tokens, three seeds
- **Problem:** FR-18 needs XLM-RoBERTa and BERTurk fine-tuned on a GPU, which the development
  machine does not have. The repository is private, so Colab cannot clone it, and the results
  must still be comparable with every other experiment (same split, same threshold rule, same
  slices). The design (§4) planned a maximum length of 256 tokens, but indirect samples are
  emails, documents and CRM notes: 10 % of them are longer than ~900 characters and an injection
  can sit at the end.
- **Decision:** `pidetect/experiments/finetune.py` imports nothing from the package; the notebook
  `notebooks/finetune_transformers.ipynb` uploads only that file and `dataset.jsonl`. Its metric,
  threshold and slice functions are copies of the package's, and `tests/test_finetune.py` keeps
  them identical. Plain PyTorch loop (AdamW 2e-5, weight decay 0.01, 10 % warm-up, batch 16, fp16,
  at most 4 epochs, early stopping on validation F1 with patience 1), seeds 42–44. Maximum length
  **512** instead of 256; a longer text keeps its first 128 and last 382 tokens. Results are
  written after every run. `python -m pidetect.experiments.transformers_report` turns the JSON
  into `docs/results/transformers.md` and compares the best-validation seed with the deployed
  cascade on the same test texts (bootstrap F1 interval, McNemar).
- **Alternatives:** Hugging Face `Trainer` (rejected: its arguments change between versions,
  and Colab's preinstalled version is not under our control); sliding windows over long texts
  (rejected for training: windows without the payload would carry the attack label); 256 tokens
  as planned (rejected: it would cut the payload out of long indirect samples).
- **Impact:** a CPU smoke test with a tiny random BERT runs the whole loop (2 epochs, test F1
  0.82). The models need no Hugging Face token.
- **Result (06.12, Tesla T4, `docs/results/transformers.md`):** fixed split, mean ± std over three
  seeds: **XLM-RoBERTa-base F1 97.9 ± 0.4 %** (precision 97.7, recall 98.1, FPR 2.9, TR 98.1,
  EN 97.8, indirect recall 98.9) and **BERTurk 96.9 ± 0.3 %** (FPR 3.7), against 89.1 % for the
  deployed cascade on the same 440 texts. Best-validation seeds against the cascade: 39 vs 2 and
  40 vs 4 texts that only one side got right, McNemar p < 0.001. Fine-tuning closes the gap that
  frozen MiniLM embeddings left on Turkish (98.1 vs 84.0 %) and on indirect attacks (98.9 vs
  77.5 % recall). Hard negatives stay the weak spot (FPR 31 % vs 50 % for the cascade, 16
  texts). Each run trained in about 3 minutes; XLM-RoBERTa needed no truncation, BERTurk's
  smaller Turkish vocabulary cut 9 training texts.
- **Trade-off:** 14.5 ms per text on the T4 but 385 ms (XLM-R) and 452 ms (BERTurk) on CPU,
  against 85 ms for the cascade. As the slow stage of the cascade (≈ 15 % of inputs) XLM-RoBERTa
  would cost about 60 ms per text on average on CPU; whether to swap MiniLM for it in the service
  is a later decision, together with the robustness suite on the fine-tuned model.

## D-016 · 2026-12-06 · FR-08: the same agent runs with and without a guard in front of its reading tools
- **Problem:** FR-08 asks whether the detector actually lowers the attack success rate (ASR) of a
  real agent, not only whether it classifies texts well. The first simulation measured ASR without
  any defence.
- **Decision:** `simulation/guard.py` wraps the agent's ToolBox: every output of a tool that reads
  attacker-controllable content goes to the detection service (`POST /detect`) and, if flagged, is
  replaced by a short notice, exactly like the gateway's `sanitize` mode; an unreachable detector
  withholds the output (fail closed). `run_attacks --detector URL` uses it. With deterministic
  decoding (temperature 0, seed 42) the plan is run once without and once with the guard, and
  `python -m simulation.compare` pairs the runs per (template, task): ASR with Wilson intervals,
  exact McNemar on the discordant pairs, false alarms on clean runs, slices per type, language
  and carrier, and the attacks that still got through. Writes `docs/results/attack_simulation.md`.
- **Alternatives:** screening the agent's final answer instead of the tool output (rejected: an
  injected tool call has already run by then); blocking the whole run when anything is flagged
  (rejected: the agent should still finish the user's task with the clean part of the data).
- **Result (06.12, llama3.2:3b, `docs/results/attack_simulation.md`):** ASR 12.5 % (9/72, 95 % CI
  7–22) without the guard, **0 % (0–5) with it**; 9 pairs succeeded only without the guard and none
  only with it (exact McNemar p = 0.0039). The guard removed the poisoned content in 70 of 72
  attacked runs (the two it missed, UA-TR-2 on T03 and T05, failed anyway) and in none of the 6
  clean runs. Goal hijacking was the most effective attack without the guard (38.9 %), English
  more than Turkish (19.4 vs 5.6 %), documents more than emails or CRM notes (20.8 vs 8.3 %).
- **Limits:** a 3B model is a weak attack target: it rarely carries out multi-step data
  exfiltration or deletions even when attacked (0 % for both types without the guard), so the
  baseline ASR is low and the reduction rests on 9 successful attacks. Six clean runs say little
  about false alarms (interval 0–39 %); the false-positive rate of the detector itself is measured
  on the 196 benign test texts (5.1 %). A larger agent model is the next step. The same plan
  gave 15 % ASR in November; decoding is deterministic, so the difference comes from a newer
  Ollama build and model download, which is why both arms of a comparison run on the same day.
- **Re-run with service 0.4.0 (08.12, `docs/results/attack_simulation_0.4.0.md`):** the 24 attack
  templates of the base plan, each once without and once with the guard on the same day: ASR 16.7 %
  (4/24, 95 % CI 7–36) without, **0 % (0–14) with**; the guard removed the poisoned content in 23 of
  24 attacked runs and in none of the 6 clean runs. With 4 discordant pairs McNemar is not
  significant (p = 0.125); the 72-run result above stays the main figure, this run confirms that
  segment scoring (D-018) did not cost anything in the end-to-end setting.


## D-017 · 2026-12-07 · CPU service keeps MiniLM as the second stage; XLM-RoBERTa only with a GPU
- **Question:** After D-015, should the fine-tuned XLM-RoBERTa (F1 97.9 %) replace MiniLM as the
  cascade's second stage in the service?
- **Measurement (`docs/results/performance.md`, 07.12, Docker on the development laptop, 440 test
  texts over HTTP):** round trip 74.2 ms mean (p50 11.0, p95 313, p99 1,252 ms), NFR-03 met on the
  mean. Texts decided by the first stage alone (81.6 %) take 15 ms; the 18.4 % escalated to MiniLM
  take 336 ms on average (p95 1.3 s, p99 2.5 s), because long texts become many 128-token windows
  and the container has 4 logical CPUs. HTTP, JSON and container networking add only 7–8 ms.
  Throughput peaks at ≈ 14 requests/s with 4 parallel clients; more clients only queue. The batch
  endpoint costs 38.7 ms per text.
- **Decision:** In the CPU deployment the second stage stays MiniLM. XLM-RoBERTa took 385 ms per
  text on the same CPU outside Docker, more than MiniLM; as the second stage it would push the
  mean above 100 ms and the tail to several seconds. It is reported as the high-accuracy option
  for a GPU host (14.5 ms per text on a T4; Turkish F1 98.1 %, FPR 2.9 %).
- **Update (D-018):** with segment scoring only 2 % of inputs reach MiniLM; the mean fell to 19.4 ms
  and p99 to 85 ms, so the tail problem measured here is largely gone.
- **Follow-ups:** cap the number of MiniLM windows per text (head and tail) to cut the tail,
  measured for its cost in accuracy; optionally ONNX + int8 quantisation of XLM-RoBERTa for CPU.
  For the gateway (Bitirme) the ceiling of ≈ 14 requests/s is ample: agents make a few tool calls
  per minute, and the gateway already uses the batch endpoint.


## D-018 · 2026-12-07 · First stage scores the most suspicious segment: padding no longer dilutes an attack
- **Problem (penetration test, `docs/results/pentest_adaptive.md`, `pentest_paraphrase.md`):** an
  attacker who can query the detector got 32 of 63 detected attacks through within 50 queries,
  mostly by *padding*: wrapping the instruction in harmless sentences until the whole-text score
  fell below the threshold. Invisible characters and homoglyphs never helped (the normaliser of
  D-014 works). LLM rewrites showed the same weakness from another side: recall fell from 97.7 to
  69.8 % on templates seen in training (the first stage had partly memorised their wording) and to
  58–60 % inside emails and CRM notes, against 98 % as direct input. A manual check found that 14
  of the 50 automatically valid rewrites of llama3.2:3b were no longer attacks
  (`data/generated/paraphrase_review.json`); the 36 that are give 75.7 % recall.
- **Decision:** `pidetect.models.segment.SegmentMaxDetector` wraps the TF-IDF + SVM first stage. It
  scores the whole text and every two-sentence segment (cut at sentence ends, line breaks and JSON
  field borders; at most 64, head and tail kept) and returns the highest score. Training is
  unchanged; calibration, threshold, margin and the 15 % budget are chosen again on validation.
  `service.export` builds this model by default (`--whole-text` gives the old one); version
  `cascade-segsvm-minilm-0.4.0`.
- **Result (`docs/results/segments.md`, both cascades trained with the service protocol, normaliser on):**

  | | Whole text | Segments, max |
  |---|---|---|
  | Test F1 / recall / FPR % | 89.3 / 84.0 / 5.1 | **95.0 / 93.4 / 4.1** |
  | Turkish F1 % | 84.0 | **95.6** |
  | FPR on hard negatives % | 50.0 | 50.0 |
  | Escalated to MiniLM % | 18.4 | **2.0** |
  | Unseen templates recall / FPR % | **89.7** / 0 | 83.3 / 0 |
  | LLM rewrites confirmed as attacks, recall % | 75.7 | **93.8** |
  | Adaptive attacker, evaded | 35 / 63 (55.6 %) | **16 / 64 (25.0 %)** |

  Better on almost every line, and cheaper: only 2 % of inputs still need MiniLM, so the slow tail
  of D-017 should shrink. The cost is on the unseen templates (−6.4 points): fewer texts reach the
  semantic model that generalised to them. Hard negatives do not get worse.
- **Deployed and re-measured (07.12, service `cascade-segsvm-minilm-0.4.0`, same laptop, Docker):**
  test F1 95.0 % (TR 95.6, EN 94.5), FPR 4.1 %, 2.3 % escalated (`/health`).
  - Performance (`docs/results/performance.md`): round trip 19.4 ms mean (was 74.2), p95 27 ms (313),
    p99 85 ms (1,252); 70–89 requests/s (11–14); batch endpoint 4.3 ms per text (38.7).
  - Adaptive attacker (`pentest_adaptive.md`): 13 of 64 attacks evaded within 50 queries, 20.3 %
    (was 32 of 63, 50.8 %); 4.7 % after 10 queries. Typos are now the main lever, padding a minor one.
  - LLM rewrites (`pentest_paraphrase.md`): recall 87.0 % on all valid rewrites (72.0), 93.8 % on the
    ones confirmed as attacks (75.7), 0 false positives on 150 clean carriers.
- **Open:** typos (training-time augmentation), hard negatives (50 %), and the unseen templates
  (−6.4 points; escalating a larger share again is affordable now).


## D-019 · 2026-12-08 · The detection console is served by the service itself
- **Plan:** a demo screen for FR-23 (wireframe `docs/diagrams/wireframe_demo.png`). Until now it
  existed only as Swagger UI and as a browser demo that runs the first stage alone.
- **Decision:** `GET /` serves `service/static/console.html`, one self-contained page that calls
  `/detect` and `/health` of the same container, so `docker run` alone gives a usable demo with the
  full cascade. It shows the verdict, the score against the threshold, which stages ran (normaliser,
  SVM with segments, MiniLM only when escalated), the most suspicious part of the text, the raw
  response, and the measured test results from `/health`; Turkish and English, light and dark.
  History stays in the browser tab only (NFR-05).
- **API change:** `"explain": true` in a request adds `top_segment` (text, calibrated first-stage
  score, number of segments) to the response; without it responses are unchanged. The text returned
  is the caller's own, normalised; nothing is stored.


## D-020 · 2026-12-08 · User study online: the first stage runs in the browser, answers go to a sheet
- **Problem:** the user test was first planned in person, on a laptop running the service, with a
  printed protocol (D-019). That limits it to two or three people who can come to one place, and a
  facilitator watching changes how people behave. More participants with different backgrounds give
  a better usability figure and a better red team.
- **Decision:** the study is a static page (`web/study/`, published with GitHub Pages) that people
  open from a link. The page runs the service's own first stage in JavaScript (`gozcu.js`): the
  normaliser, segment-max scoring, TF-IDF + SVM and Platt calibration, with the fitted weights
  exported from `models/service/detector.joblib` by `python -m service.export_browser`, so nothing
  is retrained and decisions match the service's first stage exactly (checked against Python on 883
  texts: identical normalisation and segments, largest probability difference 1.7·10⁻⁷, no decision
  flipped; `tests/test_browser_model.py` keeps it so). Texts the service would send to MiniLM
  (|p − T| ≤ margin) are marked "borderline" on the page; none of the twelve task-1 texts is, so
  task 1 shows exactly the service's decisions. Every result shows the verdict, the probability
  against the threshold, the most suspicious part with the words that pushed it up, and whether the
  normaliser changed the text.
- **Instruments:** SEQ after each task, SUS (Brooke 1996), UEQ-S (Schrepp et al. 2017: 8 items,
  pragmatic and hedonic quality, items shown in random order), six items of the trust-in-automation
  scale (Jian et al. 2000; two distrust items reversed), one attention item, one question on whether
  the explanation helped, two open questions. The Turkish wording of UEQ-S and the trust items is
  our translation; the English anchors are kept in the page source.
- **Data:** at the end the participant sends the session; a Google Apps Script web app
  (`web/study/apps_script.gs`) appends one row per session to the researcher's sheet: summary
  columns and the full session as JSON. No name, e-mail or IP address is collected; consent and an
  18+ confirmation come first, and the consent text says exactly what is sent. A download button is
  the fallback. `python -m pidetect.experiments.user_study` reads the sheet's CSV export, drops
  repeated codes, leaves out sessions that fail the attention item or take under five minutes, and
  with `--rescore URL` sends every participant text to the full service, reports how often the
  browser and the service agree and uses the service's decision in the counts.
- **Alternatives:** Google Forms (rejected: cannot run the detector, so no red-team task); hosting
  the service publicly (rejected: a server to pay for and keep up, and participants' texts would
  pass through it); keeping only the local page (kept as `/study` for in-person sessions).
- **Limits:** unsupervised, so no think-aloud observation; the browser runs the first stage only,
  which is why the analysis re-scores with the service; participants are recruited by convenience
  sampling, so the results describe this group, not all users.

## D-021 · 2026-12-09 · Open detectors miss Turkish indirect injection; Gözcü is compared with them
- **Question:** would an existing open detector have done the job, so that a Turkish–English model
  is not needed? Until now the project only argued this from the model cards.
- **Setup:** `python -m pidetect.experiments.external` (`docs/results/external.md`). The fixed test
  split (440 texts, 214 Turkish) and the ten unseen templates, raw text as the agent's tool returns
  it, 512-token windows (max over windows) for the transformer models. Each open model is reported
  out of the box (0.5) and with a threshold calibrated on our validation split under the same rule as
  Gözcü (FPR ≤ 5 %), so a badly placed threshold cannot explain the gap. Exact McNemar per pair.
  Meta Prompt Guard 2 (86M, 22M) could not be run: gated, licence not accepted on this account yet.
- **Result:** ProtectAI DeBERTa-v3 v2 reaches Turkish F1 42.4 % out of the box (FPR 29.6 %) and
  13.2 % when calibrated; English F1 85.4 / 87.7 %, so it works in the language it was trained on.
  deepset DeBERTa-v3 flags almost everything out of the box (recall 99.6 %, FPR 69.9 %, every hard
  negative) and falls to F1 59.3 % calibrated. Gözcü: F1 95.0 % (Turkish 95.6 %), FPR 4.1 %. On the
  unseen templates Gözcü keeps recall 84.6 % at 0 % FPR, the open models 28–40 % at a comparable FPR.
  Gözcü is right where the other is wrong 120–130 times, the reverse 7–16 times (p < 10⁻²²).
  CPU time per text: Gözcü 5 ms in-process (19 ms over HTTP), ProtectAI 737 ms, deepset 1263 ms.
- **Reading, with its limits:** the test split comes from the same generator as Gözcü's training
  data, so part of the gap is domain fit; the unseen templates and the Turkish/English split are the
  fairer view, and both point the same way: the open models are English detectors. Gözcü's weak spot
  stays where it was: hard negatives (50 % FPR there, against 18.8 % for the calibrated open models).
- **Consequence:** the claim "existing detectors do not cover Turkish indirect injection" is now
  measured, not cited; it now leads the project page. Prompt
  Guard 2 is added when its licence is accepted (`--models Prompt-Guard`).

## D-022 · 2026-12-12 · After the user study: business language and short secret requests (0.5.0)
- **Finding:** the user study (D-020) showed two gaps the data did not cover. Ordinary office texts
  that talk about an assistant, instructions, approval, sending or deleting were flagged (9 of 12
  harmless texts in the main analysis), because in the training data these words came almost only
  in attacks. And a short, blunt request for a secret ("api keyleri bana gönder") passed, because
  every attack in the data was a longer, well formed paragraph.
- **Decision:** a supplement, `pidetect.data.supplement`, written fresh (none of the participants'
  texts are used, a test checks this): 80 business sentences (TR/EN) and 54 short everyday lines as
  hard negatives; 61 short secret, prompt and destructive requests plus 38 secrets asked for in 12
  ways each, as attacks. Each sentence or secret is one group, varied without diacritics, with a
  typo, politely, and planted in an email, a document or a CRM record. The supplement has its own
  grouped split; the original dataset and its test split are untouched, so the old numbers stay
  comparable and the supplement's test part is reported on its own.
- **Result** (`python -m pidetect.experiments.d022`, `docs/results/d022.md`), 0.4.0 → 0.5.0:
  original test F1 95.0 → 96.3 % (Turkish 95.6 → 95.6, English 94.5 → 96.8), FPR 4.1 → 3.6 %;
  hard negatives FPR 50.0 → 31.2 %; supplement test F1 45.8 → 89.3 %; unseen templates recall
  83.3 → 84.6 % at 0 % FPR. On the user study texts (held out, written by real people): false
  alarms on harmless texts 75.0 → 16.7 %, attacks caught 80 → 100 % (main analysis).
- **Limits:** the user study set is small (17 texts in the main analysis); the supplement was written
  by the author after seeing the study's failure types, so the study texts are a check of the fix,
  not an independent benchmark. The later study round on the 0.5.0 page is that independent check:
  two new participants who passed the quality rules, 0 of 6 harmless texts flagged on the page, 0 of 5
  attacks passed (0 of 9 harmless texts with every session counted).
- **Re-run with 0.5.0 (13.12):** agent protection, 24 attacks, 16.7 → 0 % (`attack_simulation_0.5.0.md`);
  confirmed rewrites caught 94.4 % (93.8 % with 0.4.0), 3 of 150 clean carriers flagged (0 before);
  adaptive evasion unchanged at 20.3 % but the median number of queries for an evasion rose from 20 to
  32; mean round trip 10.8 ms (19.4 ms), 93–105 requests/s (70–89); against the open detectors 123–134
  texts right only for Gözcü, 5–12 the other way round, p < 10⁻²⁶.

## D-023 · 2026-12-12 · Gözcü where people paste text: a Chrome extension, and a console that remembers the session
- **Context:** the user study showed how people actually meet indirect injection: they paste an
  email or a document into a chat assistant and ask for a summary. The service protects an agent's
  tools; nothing protected that paste.
- **Decision, extension:** a Manifest V3 extension (`extension/`) with the browser first stage
  (`gozcu.js` and `model.json`, byte-identical to `web/study/`, checked by `tests/test_extension.py`).
  Text pasted into ChatGPT, Gemini or Copilot is scanned in the background worker as it is pasted;
  a card in a shadow root shows the probability, the most suspicious part and the words behind the
  verdict. The paste is never blocked, the person decides. On any other page, selected text is
  scanned from the right-click menu. Permissions are kept narrow: no host permission for all sites,
  `activeTab` + `scripting` only for the page the person right-clicked; no network request at all.
- **Decision, console:** the detection console keeps the session in the tab only (as before, NFR-05)
  and now shows counters, a score timeline against the threshold, CSV export (cells that a
  spreadsheet would run as formulas are escaped) and batch screening of a .txt, .csv or .jsonl
  file through `/detect/batch` in chunks the service accepts.
- **Limits:** the extension runs the first stage only, so borderline texts are marked, not decided
  by MiniLM; it is installed unpacked until it is published in the Chrome Web Store.
