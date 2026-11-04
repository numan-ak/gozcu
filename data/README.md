# Data

Raw and processed data are **not committed** to this repository (size and licensing). Build scripts in this folder will download and prepare them.

| Source | Language | Use | License |
|---|---|---|---|
| `deepset/prompt-injections` (Hugging Face) | EN | Labelled injection / benign prompts | See dataset card |
| HackAPrompt (Schulhoff et al., EMNLP 2023) | EN | Large-scale attack prompts | See dataset card |
| `beratcmn/turkish-prompt-injections` (Hugging Face) | TR | Translated injection prompts (< 1K) | Apache-2.0 |
| **Generated in this project** | TR + EN | Indirect attacks hidden in emails, documents and tool outputs + benign counterparts, produced by the simulation environment | Released with the project |

Planned layout (git-ignored):

```
data/
├── raw/         # downloaded public datasets
├── generated/   # simulation outputs
└── processed/   # merged, cleaned, split (train / val / test)
```
