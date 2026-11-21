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
