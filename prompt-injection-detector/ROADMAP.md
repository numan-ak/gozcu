# Roadmap

Each work package maps to a GitHub issue. Each interim report is tagged as a release.

## ✅ R1 — Proposal & planning · 25.10.2026 · `v0.1-R1`
- [x] Literature review (13 sources)
- [x] Problem definition, scope, technical stack
- [x] Simulation approach & Gantt chart

## 🟡 R2 — Analysis & design · 22.11.2026 · `v0.2-R2`
- [ ] Functional / non-functional requirements
- [ ] Use-case diagram
- [ ] System architecture (block diagram) & data flow
- [ ] Dataset schema (conceptual data model)
- [ ] Experiment design (splits, metrics, baselines)
- [ ] Simulation environment: test agent + mock tools (first working version)
- [ ] Attack templates (4 attack types, TR/EN)
- [ ] Extended literature review (10–15 sources)
- [ ] Cost analysis

## ⬜ R3 — Implementation · 13.12.2026 · `v0.3-R3`
- [ ] Dataset build & labelling pipeline
- [ ] Baseline models (TF-IDF + LR / SVM / RF)
- [ ] Embedding-based classifiers (multilingual)
- [ ] Fine-tuned transformers (XLM-RoBERTa, BERTurk)
- [ ] Detection service (FastAPI + Docker)
- [ ] Preliminary test results
- [ ] Engineering standards & change management

## ⬜ R4 + Final — Evaluation · 20.12.2026 · `v1.0`
- [ ] Attack success rate with / without detector
- [ ] Robustness tests (paraphrase, typos, code-mixing)
- [ ] Performance / latency tests
- [ ] Final report & presentation
