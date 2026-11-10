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

