# Requirements Traceability Matrix

Status as of 14.11.2026: 8 of 27 functional requirements are implemented and covered by unit tests (20 tests passing); FR-22 is partly done.

Each requirement is traced to the use case it serves, the design artefact that realises it, and how it is verified. Requirement texts: [requirements.md](requirements.md); interfaces: [api_design.md](api_design.md).

## Functional requirements

| Requirement | Use case | Design artefact | Verification | Status |
|---|---|---|---|---|
| FR-01 | UC-01 | Architecture (simulation zone); sequence | `test_mock_tools_do_nothing_real`, `test_query_customers_*` | Done |
| FR-02 | UC-01 | ER `tool_calls`; sequence step 6 | `test_mock_tools_do_nothing_real`, `test_unknown_tool_*` | Done |
| FR-03 | UC-01 | Sequence; simulation flowchart | `test_agent_runs_tool_then_answers`; tool-call check 11/12 | Done |
| FR-04 | UC-01 | Simulation flowchart (plant step) | `test_injection_lands_where_attackers_write` | Done |
| FR-05 | UC-01 | Threat model §1.3 | `test_template_set_is_complete` | Done |
| FR-06 | UC-01 | Simulation flowchart | `test_quick_plan_covers_every_template_once_plus_clean_runs` | Done |
| FR-07 | UC-01 | Evaluator in sequence (step 12) | `test_success_rules` | Done |
| FR-08 | UC-06 | Sequence `opt [korumalı deney]`; experiment design §6 | End-to-end run A vs B (R4) | R4 |
| FR-09 | UC-02 | Dataset schema; ER `samples` | Generated files in `data/generated/` | Done |
| FR-10 | UC-02 | DFD process 2.0 | Pipeline test (R3) | R3 |
| FR-11 | UC-02 | Dataset schema | Schema validation test (R3) | R3 |
| FR-12 | UC-02 | Experiment design §2.3 | Dedup unit test (R3) | R3 |
| FR-13 | UC-02 | Experiment design §3 | Split statistics report (R3) | R3 |
| FR-14 | UC-02 | Experiment design §3 | Test: no template in two splits (R3) | R3 |
| FR-15 | UC-02 | DFD 2.0 | Report generated (R3) | R3 |
| FR-16 | UC-03 | Architecture (model zone) | Metrics on test set (R3) | R3 |
| FR-17 | UC-03 | Architecture (model zone) | Metrics on test set (R3) | R3 |
| FR-18 | UC-03 | Architecture (model zone) | Metrics on test set (R3) | R3 |
| FR-19 | UC-04 | Experiment design §5; experiments wireframe | Comparison table (R3) | R3 |
| FR-20 | UC-04 | Experiment design §5 | Breakdown tables (R3) | R3 |
| FR-21 | UC-04 | Experiment design §7 | Robustness suite (R4) | R4 |
| FR-22 | UC-03 | Experiment design §8; ER `experiments` | Repeat run identical (tool check, 11.11) | Partly done |
| FR-23 | UC-05 | Detection flowchart; demo wireframe; `api_design.md` | API tests (R3) | R3 |
| FR-24 | UC-05 | API design (`api_design.md`) | API tests (R3) | R3 |
| FR-25 | UC-07 | API design (`api_design.md`) | API test (R3) | R3 |
| FR-26 | UC-05 | Detection flowchart (threshold note) | Config test (R3) | R3 |
| FR-27 | UC-05 | Architecture (service zone) | CI image build (R3) | R3 |

## Non-functional requirements

| Requirement | Verification |
|---|---|
| NFR-01 | F1 on Turkish test set (R3/R4) |
| NFR-02 | FPR on benign test set; clean-run false blocks (R4) |
| NFR-03 | Latency benchmark (R4) |
| NFR-04 | Mock tools only; `.example` domains — code review, tests |
| NFR-05 | Code review, API test (R3) |
| NFR-06 | Input-limit test (R3) |
| NFR-07 | Config + seed logging; repeat run |
| NFR-08 | CI on every push |
| NFR-09 | `docker run` smoke test (R3) |
| NFR-10 | Cost analysis: 0 TL tooling |
