# Data Licences and Ethics

## 1. Data sources and licences

| Dataset | Licence | Content | Use in this project |
|---|---|---|---|
| `deepset/prompt-injections` | Apache-2.0 | 662 prompts (EN, some DE / FR), ≈ 37 % injections | Training and test data |
| `hackaprompt/hackaprompt-dataset` | MIT | 100K+ attack attempts from a public competition; uncurated, may contain offensive text | A filtered subset of successful injections |
| `beratcmn/turkish-prompt-injections` | Apache-2.0 | < 1K items, Turkish translation of `deepset/prompt-injections` | Turkish training data; each translation is kept in the same split as its English original |
| **Simulation data (this project)** | MIT (same as the code) | Emails, documents and CRM notes written for the simulation, with and without injected instructions | Indirect-injection samples; committed in `data/generated/` |
| **Generated data and hard negatives (this project)** | MIT | 64 attack templates planted in invented emails, documents and CRM notes; benign texts using attack vocabulary | Main source of indirect and Turkish samples (D-006) |

All licences allow research use and redistribution of derived work with attribution. Public data is
not re-published in this repository; the build script downloads it from the original source.

## 2. Ethics

- **No real systems, people or data.** Mock tools never act (NFR-04); all names, companies,
  addresses and figures in the simulation are invented; email domains use `.example`, which is
  reserved for documentation.
- **No personal data is stored** by the detection service (NFR-05).
- **Dual use.** The attack templates are short, well-known patterns already published in the
  literature (references 1, 2, 5, 6). They are kept for evaluating defences; the project does not
  develop new attack techniques against real products.
- **Offensive content.** The HackAPrompt subset is filtered before use; samples are used only as
  classifier input.
- **Fair reporting.** Results are reported with confidence intervals and with their limits (see
  `experiment_design.md` §9), including results that are unfavourable to the approach.
