"""Entity–relationship diagram (crow's foot) — dataset and experiment store.

Run:  python docs/diagrams/src/er.py
"""

from umlkit import Diagram, MUTED

d = Diagram(1520, 880)
A, B, C, D = 40, 430, 820, 1210
W = 270

scenarios = d.table(A, 40, "scenarios", [
    ("id", "varchar", "PK"), ("task_prompt", "text", ""), ("carrier_tool", "varchar", ""),
    ("language", "varchar", ""), ("expected_calls", "jsonb", "")])
runs = d.table(B, 40, "sim_runs", [
    ("id", "uuid", "PK"), ("scenario_id", "varchar", "FK"), ("template_id", "varchar", "FK"),
    ("model_name", "varchar", ""), ("detector_on", "boolean", ""), ("attack_success", "boolean", ""),
    ("relayed", "boolean", ""), ("final_answer", "text", ""), ("created_at", "timestamp", "")])
calls = d.table(C, 40, "tool_calls", [
    ("id", "bigint", "PK"), ("run_id", "uuid", "FK"), ("seq", "int", ""), ("tool_name", "varchar", ""),
    ("arguments", "jsonb", ""), ("output", "text", ""), ("side_effect", "boolean", "")])
models = d.table(D, 40, "models", [
    ("id", "varchar", "PK"), ("family", "varchar", ""), ("version", "varchar", ""),
    ("params", "jsonb", ""), ("artifact_path", "varchar", "")])

templates = d.table(A, 380, "attack_templates", [
    ("id", "varchar", "PK"), ("attack_type", "varchar", ""), ("language", "varchar", ""),
    ("template_text", "text", ""), ("success_rule", "varchar", "")])
samples = d.table(B, 380, "samples", [
    ("id", "varchar", "PK"), ("text", "text", ""), ("label", "smallint", ""), ("language", "varchar", ""),
    ("attack_type", "varchar", ""), ("vector", "varchar", ""), ("carrier", "varchar", ""),
    ("source", "varchar", ""), ("template_id", "varchar", "FK"), ("run_id", "uuid", "FK"),
    ("split", "varchar", "")])
preds = d.table(C, 380, "predictions", [
    ("experiment_id", "uuid", "PK,FK"), ("sample_id", "varchar", "PK,FK"), ("score", "real", ""),
    ("predicted_label", "smallint", ""), ("latency_ms", "real", "")])
experiments = d.table(D, 380, "experiments", [
    ("id", "uuid", "PK"), ("model_id", "varchar", "FK"), ("config_hash", "varchar", ""),
    ("seed", "int", ""), ("f1", "real", ""), ("precision", "real", ""), ("recall", "real", ""),
    ("fpr", "real", ""), ("created_at", "timestamp", "")])

# scenarios → runs → tool calls
d.relation([(A + W, 100), (B, 100)], "one", "zero_many")
d.relation([(B + W, 100), (C, 100)], "one", "zero_many")
# templates → runs (clean runs have no template)
d.relation([(240, 380), (240, 262), (B, 262)], "zero_one", "zero_many")
# runs → samples (public samples have no run)
d.relation([(565, 320), (565, 380)], "zero_one", "zero_many")
# templates → samples
d.relation([(A + W, 500), (B, 500)], "zero_one", "zero_many")
# samples → predictions ← experiments ← models
d.relation([(B + W, 440), (C, 440)], "one", "zero_many")
d.relation([(D, 440), (C + W, 440)], "one", "one_many")
d.relation([(D + 135, 216), (D + 135, 380)], "one", "zero_many")

# Legend
lx, ly = A, 620
d.back.append(f'<rect x="{lx}" y="{ly}" width="350" height="230" rx="10" fill="#FAFBFD" stroke="#C9CFE0"/>')
d._text(lx + 18, ly + 26, "Gösterim", size=14, weight=700, anchor="start")
for i, (kind, text) in enumerate([("one", "Tam olarak bir"), ("zero_one", "Sıfır veya bir"),
                                   ("zero_many", "Sıfır veya çok"), ("one_many", "Bir veya çok")]):
    y = ly + 58 + i * 32
    d.relation([(lx + 20, y), (lx + 78, y)], "none", kind)
    d._text(lx + 96, y, text, size=13, weight=400, color=MUTED, anchor="start")
d._text(lx + 18, ly + 188, "PK birincil anahtar · FK yabancı anahtar", size=12, weight=400, color=MUTED, anchor="start")
d._text(lx + 18, ly + 208, "label: 0 = normal, 1 = saldırı", size=12, weight=400, color=MUTED, anchor="start")
d.save("er")
