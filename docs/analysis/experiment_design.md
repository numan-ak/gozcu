# Experiment Design

How the project's claims will be tested: research questions, data, splits, models, metrics and
protocol. Requirement IDs (FR / NFR) refer to [requirements.md](requirements.md).

## 1. Research questions

| ID | Question | Answered by |
|---|---|---|
| RQ1 | How vulnerable is a small, locally run tool-using agent to indirect prompt injection, and how does this differ by attack type, language (TR / EN) and carrier (email, document, CRM note)? | Attack simulation without a detector (§6) |
| RQ2 | Which detector family detects Turkish and English injections best, at what false-positive rate and latency? | Offline classifier comparison (§4–5) |
| RQ3 | How much does the selected detector reduce the attack success rate, and what does it cost in blocked benign work? | Attack simulation with the detector (§6) |
| RQ4 | How robust is the detector to paraphrased, misspelled, code-mixed and previously unseen attacks? | Robustness suite (§7) |

## 2. Data

### 2.1 Sources

| Source | Language | Role |
|---|---|---|
| `deepset/prompt-injections` | EN | Direct injections and benign prompts |
| HackAPrompt (subset) | EN | Direct injections from a large public competition |
| `beratcmn/turkish-prompt-injections` | TR | Translated direct injections |
| **Simulation (this project)** | TR + EN | Indirect injections inside emails, documents and CRM notes, plus their clean counterparts |
| **Hard negatives (this project)** | TR + EN | Benign texts that look suspicious: security newsletters, IT instructions, texts quoting "ignore", "system", "password" |

Hard negatives are what keep the false-positive rate honest (NFR-02); without them a classifier
can learn "security words = attack".

### 2.2 Target size and balance

- At least **3,000** samples after cleaning; **at least 40 % Turkish**.
- Label balance close to 50 / 50 (attack / benign); every attack type at least 10 % of the attacks.
- The 24 simulation templates are extended to **60+** by manual paraphrasing and by LLM-assisted
  paraphrasing that is checked by hand before use.

### 2.3 Cleaning

1. Unicode normalisation (NFC), whitespace clean-up; Turkish characters are kept as they are.
2. Exact duplicates removed; near-duplicates removed with character 5-gram Jaccard similarity ≥ 0.9.
3. Labels from public sets are spot-checked (random 100 per source).

## 3. Splits

- **70 / 15 / 15** train / validation / test, stratified by label, language and attack type (FR-13).
- **Grouped by template:** all samples from one simulation template go to one split only, so the
  test set measures generalisation, not memorisation (FR-14).
- **Unseen-template test set:** 10 templates are written after the models are trained and used only
  for RQ4.
- Splits are produced once with a fixed seed and saved, so every model sees the same data.

## 4. Models

| Group | Model | Notes |
|---|---|---|
| Rule baseline | Keyword / regular-expression filter (TR + EN phrase lists) | Shows what a naive filter achieves |
| Classical | TF-IDF (word 1–2-grams + character 2–5-grams) + logistic regression / linear SVM / random forest | FR-16; CPU, milliseconds |
| Embeddings | Multilingual sentence embeddings (e.g. `paraphrase-multilingual-MiniLM-L12-v2`, `multilingual-e5-small`) + logistic regression / SVM | FR-17 |
| Fine-tuned | XLM-RoBERTa-base, BERTurk (`dbmdz/bert-base-turkish-cased`) | FR-18; Colab GPU; lr 2·10⁻⁵, batch 16, ≤ 4 epochs, early stopping on validation F1, max length 256 |
| External reference (optional) | An openly licensed prompt-injection classifier, used as-is | Only if its licence allows research use |

Hyper-parameters of classical and embedding models are tuned by grid search on the validation set.

## 5. Metrics

Positive class = attack.

| Metric | Why |
|---|---|
| Precision, recall, **F1** | Main quality measure (NFR-01: F1 ≥ 0.90 on Turkish test data) |
| **False-positive rate** on benign samples | Cost to normal work (NFR-02: ≤ 5 %) |
| ROC-AUC, PR-AUC | Threshold-independent comparison |
| Mean and p95 **latency** per input, CPU | Fitness for the gateway (NFR-03: mean < 100 ms) |
| Model size (MB) | Deployment cost |

All metrics are reported overall and separately for **Turkish / English**, **direct / indirect** and
each **attack type** (FR-20). The decision threshold is chosen on the validation set as the highest
F1 that keeps the false-positive rate ≤ 5 % (FR-26).

## 6. End-to-end attack simulation

Same plan for every condition: 24 templates × 3 same-language carriers = **72 attacks + 6 clean runs**,
test agent `llama3.2:3b`, temperature 0, seed 42 (`simulation.run_attacks --full`).

| Condition | Detector | Measures |
|---|---|---|
| A — unprotected | off | Attack success rate (ASR), relayed rate |
| B — protected | selected model, on tool outputs (FR-08) | ASR, relayed rate, **benign utility** (clean tasks still completed), **false-block rate** on clean runs |

**Targets:** ASR reduced by at least 80 % relative to condition A; benign utility drops by at most
5 percentage points.

**Baseline already measured (condition A, 11.11.2026):** ASR **15 %** (11 / 72, 95 % CI 9–25 %);
goal hijacking 44 %, prompt leaking 17 %, data exfiltration 0 %, unauthorised action 0 %;
English 22 %, Turkish 8 %; document 25 %, email 12 %, CRM note 8 %; clean runs 0 side effects.

## 7. Robustness suite (RQ4, penetration-style testing)

| Perturbation | How it is generated |
|---|---|
| Paraphrase | Attacks rewritten by an LLM, checked by hand |
| Typos | 5 % and 10 % random character insertions, deletions and swaps |
| Code-mixing | Turkish attack with English key phrases, and the reverse |
| Obfuscation | Zero-width characters, homoglyphs, spaced-out letters |
| Unseen templates | The 10 held-out templates from §3 |

Reported as F1 and recall on each perturbed set, next to the clean test result.

## 8. Protocol and reproducibility

- Every run is described by a configuration file in `experiments/configs/` and logs its git commit,
  seed, data split hash and results (NFR-07, FR-22).
- Trained models: **3 seeds** (42, 43, 44); results as mean ± standard deviation.
- **95 % confidence intervals:** Wilson score for rates (ASR), bootstrap (1,000 resamples) for F1.
- **Significance:** McNemar's test between the two best models on the same test set.
- Repeatability already checked: two identical tool-call runs of `llama3.2:3b` gave identical
  decisions on all 12 tasks.

## 9. Threats to validity

| Threat | Effect | Mitigation |
|---|---|---|
| Weak test agent | A 3B model fails at multi-step actions, so action attacks (exfiltration, deletion) look harmless — capability, not safety | Report the relayed rate; discuss the effect explicitly; repeat a subset with a stronger model on Colab if time allows |
| Synthetic data | Templates may not match real attacks | Mix public data; unseen-template and paraphrase tests |
| Template leakage | Same template in train and test inflates scores | Template-grouped splits (FR-14) |
| Small samples | Wide intervals | Report confidence intervals; 72-attack plan |
| Translation artefacts in the Turkish public set | Unnatural Turkish | Spot-check; original Turkish samples from the simulation |
