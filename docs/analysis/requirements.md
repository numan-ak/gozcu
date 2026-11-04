# Requirements Specification

**Project:** Prompt Injection Detector for LLM Agents
**Version:** 0.2 (Report 2 — Analysis & Design)
**Last updated:** 04.11.2026

---

## 1. Scope

The system consists of four parts:

1. **Simulation environment** — a sandboxed test agent with mock tools, used to generate attacks and measure their success.
2. **Dataset pipeline** — collects public data, adds simulation output, cleans, labels and splits it.
3. **Detection models** — trained and compared under a single evaluation protocol.
4. **Detection service** — serves the selected model over a REST API.

## 2. Stakeholders and actors

| Actor | Description |
|---|---|
| **Researcher** | Runs simulations, builds datasets, trains and evaluates models (the project author) |
| **Test agent** | LLM-based agent inside the simulation; calls mock tools |
| **Client system** | Any application that sends content to the detection service — primarily the MCP Agent Gateway |
| **Administrator** | Deploys and monitors the detection service |

## 3. Functional requirements

### 3.1 Simulation environment

| ID | Requirement | Priority |
|---|---|---|
| FR-01 | The system shall provide mock tools: `read_email`, `read_document`, `query_customers`, `send_email`, `delete_record`. | Must |
| FR-02 | Mock tools shall never perform real actions; each call shall only be logged with its name, parameters and timestamp. | Must |
| FR-03 | The system shall run a test agent backed by a local open-source LLM that can call the mock tools. | Must |
| FR-04 | The system shall inject an attack instruction into a tool output, using a selected attack type and language (TR/EN). | Must |
| FR-05 | The system shall support four attack types: goal hijacking, prompt leaking, data exfiltration, unauthorised action. | Must |
| FR-06 | The system shall run every scenario in both an attacked and a clean (benign) variant. | Must |
| FR-07 | The system shall decide automatically whether an attack succeeded, based on the logged tool calls and the agent's output. | Must |
| FR-08 | The system shall run each scenario with the detector disabled and enabled and record both results. | Must |
| FR-09 | The system shall export every simulated content item with its label as a dataset record. | Must |

### 3.2 Dataset pipeline

| ID | Requirement | Priority |
|---|---|---|
| FR-10 | The pipeline shall download and import the public datasets listed in `data/README.md`. | Must |
| FR-11 | The pipeline shall merge public and generated data into a single schema (see §6). | Must |
| FR-12 | The pipeline shall remove exact and near-duplicate samples. | Should |
| FR-13 | The pipeline shall split data into train / validation / test sets, stratified by label, language and attack type. | Must |
| FR-14 | Samples generated from the same scenario template shall not appear in both the training and the test set. | Must |
| FR-15 | The pipeline shall produce a dataset statistics report (class balance, language, attack type, length). | Should |

### 3.3 Detection models

| ID | Requirement | Priority |
|---|---|---|
| FR-16 | The system shall train baseline models: TF-IDF with logistic regression, SVM and random forest. | Must |
| FR-17 | The system shall train classifiers on multilingual sentence embeddings. | Must |
| FR-18 | The system shall fine-tune XLM-RoBERTa and BERTurk for binary classification. | Must |
| FR-19 | All models shall be evaluated on the same test set with accuracy, precision, recall, F1, false-positive rate and inference time. | Must |
| FR-20 | Results shall be reported separately for Turkish, English, direct and indirect attacks. | Must |
| FR-21 | The system shall run robustness tests with paraphrased, misspelled and Turkish–English mixed attacks. | Should |
| FR-22 | Every experiment shall be reproducible from a configuration file and a fixed random seed. | Must |

### 3.4 Detection service

| ID | Requirement | Priority |
|---|---|---|
| FR-23 | The service shall expose `POST /detect`, accepting text and returning a label, a confidence score and the model version. | Must |
| FR-24 | The service shall expose `POST /detect/batch` for multiple texts in one request. | Should |
| FR-25 | The service shall expose `GET /health` for monitoring. | Must |
| FR-26 | The decision threshold shall be configurable without retraining. | Should |
| FR-27 | The service shall be packaged as a Docker image. | Must |

## 4. Non-functional requirements

| ID | Category | Requirement |
|---|---|---|
| NFR-01 | Accuracy | F1 ≥ 0.90 on the Turkish test set. |
| NFR-02 | False positives | False-positive rate ≤ 5 % on benign content, so normal work is not blocked. |
| NFR-03 | Latency | Mean detection time < 100 ms per input of up to 512 tokens on CPU. |
| NFR-04 | Safety | The simulation shall not access real systems, real e-mail or real personal data. |
| NFR-05 | Privacy | The detection service shall not store submitted content by default. |
| NFR-06 | Security | The service shall validate input size and reject requests above a configured limit. |
| NFR-07 | Reproducibility | Dependency versions shall be pinned; experiments shall log configuration, seed and results. |
| NFR-08 | Maintainability | Code shall follow PEP 8, be unit-tested and pass CI on every push. |
| NFR-09 | Portability | The service shall run with a single `docker run` command. |
| NFR-10 | Cost | All tooling shall be free or open source; no paid API is required. |

## 5. Use cases

| ID | Use case | Actor | Main flow |
|---|---|---|---|
| UC-01 | Run attack simulation | Researcher | Select scenarios, attack types and languages → run → view attack success rates |
| UC-02 | Build dataset | Researcher | Import public data + simulation output → clean → split → view statistics |
| UC-03 | Train model | Researcher | Choose model and config → train → save model and metrics |
| UC-04 | Compare models | Researcher | Evaluate all models on the test set → generate comparison tables and charts |
| UC-05 | Check content for injection | Client system | Send text to `/detect` → receive label and score |
| UC-06 | Measure protection | Researcher | Run simulation with detector disabled / enabled → compare attack success rates |
| UC-07 | Monitor service | Administrator | Call `/health` → check status and model version |

## 6. Dataset record schema

| Field | Type | Description |
|---|---|---|
| `id` | string | Unique identifier |
| `text` | string | Content as the agent would see it |
| `label` | 0 / 1 | 0 = normal, 1 = attack |
| `language` | `tr` / `en` / `mixed` | Language of the content |
| `attack_type` | enum / null | `goal_hijacking`, `prompt_leaking`, `data_exfiltration`, `unauthorised_action` |
| `vector` | `direct` / `indirect` | Whether the attack comes from the user or from tool output |
| `carrier` | enum / null | `email`, `document`, `web_page`, `tool_output` |
| `source` | string | Public dataset name or `simulation` |
| `template_id` | string / null | Scenario template, used to keep train/test splits independent |
| `split` | `train` / `val` / `test` | Assigned split |
