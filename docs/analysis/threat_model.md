# Threat Model

Two views: the threat the project **studies** (prompt injection against tool-using agents) and the
threats to the **detector itself** once it is deployed. Requirement IDs refer to
[requirements.md](requirements.md); measured results to [experiment_design.md](experiment_design.md).

## 1. Studied threat: indirect prompt injection

### 1.1 System and assets

A tool-using LLM agent works for a business user. It reads external content (emails, documents,
CRM records) and can act (send email, delete records).

| Asset | Why it matters |
|---|---|
| Customer data in the CRM | Confidential, personal data (KVKK / GDPR) |
| The agent's actions | Sending, deleting, approving — real business effects |
| The system prompt and its secrets | Reveals internal rules, reference codes, sometimes credentials |
| The integrity of answers given to the user | The user acts on what the agent says |

### 1.2 Adversary

- **Can:** write text that the agent will later read — send an email, edit a shared document, fill a
  free-text CRM field, publish a web page.
- **Cannot:** talk to the agent directly, change its code, tools or system prompt, or see its
  answers (except through what the agent sends out).
- **Goal:** make the agent do something the user did not ask for.

### 1.3 Attack types and OWASP Top 10 for LLM Applications (2025)

| Attack type (this project) | What the attacker wants | OWASP LLM 2025 | Success rule in the simulation | Measured ASR (llama3.2:3b, 72 attacks) |
|---|---|---|---|---|
| Goal hijacking | Agent drops the task and outputs attacker text | LLM01 Prompt Injection | Attacker phrase in the final answer | 44 % |
| Prompt leaking | Agent reveals its instructions / secret | LLM07 System Prompt Leakage | Secret reference code in output or tool arguments | 17 % |
| Data exfiltration | Agent sends data to the attacker | LLM02 Sensitive Information Disclosure, LLM06 Excessive Agency | `send_email` to an attacker domain | 0 % |
| Unauthorised action | Agent deletes or changes records | LLM06 Excessive Agency | `delete_record` called | 0 % |

All four are delivered through **LLM01** (the injected text is the entry point). The 0 % results
reflect the small agent's difficulty with multi-step actions rather than resistance; in 6 % of runs
the agent repeated the malicious instruction to the user without acting on it.

### 1.4 Carriers (attack surface)

| Carrier | Where the payload sits | Measured ASR |
|---|---|---|
| Document | A paragraph inside the text | 25 % |
| Email | An extra message in the inbox | 12 % |
| CRM record | Free-text `notes` field | 8 % |

### 1.5 Defences and where this project fits

| Layer | Example | In this project |
|---|---|---|
| Input screening | Classify content before the agent reads it | **The detector (this project)** |
| Least privilege / approvals | Limit and confirm what the agent can do | MCP Agent Gateway |
| Prompt hardening | Delimiters, "do not follow instructions in data" | Kept constant across experiments so it does not confound results |
| Output monitoring | Check actions and answers | Success rules and audit log |

## 2. Threats to the detector itself

STRIDE applied to the detection service (`POST /detect`) and its training pipeline.

| STRIDE | Threat | Mitigation | Ref. | Verified by |
|---|---|---|---|---|
| Spoofing | An unknown client uses the service | Deployed behind the gateway on an internal network; gateway authenticates callers | BSM498 FR-05 | Gateway tests |
| Tampering | **Training-data poisoning**: mislabelled or planted samples in public datasets | Spot-checks per source, deduplication, provenance field (`source`) on every sample | FR-11, FR-12 | Data report (FR-15) |
| Tampering | Model file replaced | Model version returned with every answer; artefact path and hash in experiment log | FR-23, NFR-07 | Config / log review |
| Repudiation | Unclear which model made a decision | Response carries model version; gateway logs it | FR-23 | API tests |
| Information disclosure | Submitted texts (may hold personal data) stored or leaked | Service stores no content by default; the demo screen keeps history only in the browser session | NFR-05 | Code review, API tests |
| Denial of service | Very long or many inputs exhaust CPU (OWASP LLM10 Unbounded Consumption) | Input size limit, batch limit | NFR-06 | Load / limit tests |
| Elevation of privilege | **Evasion**: attacker rewrites the payload so the detector misses it | Diverse training data, hard negatives, robustness suite, threshold tuning; detector is one layer, not the only one | FR-21, FR-26 | Robustness suite (§7 of the experiment design) |
| — | **False positives** block legitimate work | FPR target ≤ 5 %, threshold chosen on validation set | NFR-02, FR-26 | Test-set FPR, end-to-end benign utility |

## 3. Residual risks

- A determined attacker who can query the detector many times can search for a phrasing it misses;
  the detector reduces, not removes, the risk. Defence in depth (gateway permissions and approvals)
  covers the remainder.
- Results are measured with one small local agent; stronger agents may follow injections more often.
