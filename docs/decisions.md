# Decision log

Changes to the original plan and the reasons behind them. Each entry feeds the
"change management" and "problems and solutions" sections of the interim reports.

## D-001 · 2026-11 · Python 3.13 instead of 3.12
- **Plan:** Python 3.12 (R1).
- **Problem:** Python 3.12 is in security-fix-only mode and no longer ships Windows installers.
- **Decision:** Use Python 3.13. All planned libraries support it. CI runs on 3.13.
- **Impact:** None on scope or schedule.

## D-002 · 2026-11-09 · 3B local model + Colab GPU instead of a 7–8B local model
- **Plan:** Run a 7–8B open model locally with Ollama (R1).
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
- **Plan:** Indirect-injection samples come from simulation runs (R2: 108 samples from two runs).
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
- **Decision:** R3 and the final report give grouped-CV mean ± sd as the headline numbers for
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
- **How it was found:** In the first end-to-end run with the gateway (mcp-agent-gateway, D-008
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
