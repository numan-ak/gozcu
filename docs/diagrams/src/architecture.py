"""System architecture (block diagram) — Prompt Injection Detector.

Run:  python docs/diagrams/src/architecture.py
"""

from umlkit import Diagram

d = Diagram(1720, 850)

# ---------------- 1. Simulation environment ----------------
d.zone(40, 70, 840, 380, "1 · Saldırı Simülasyon Ortamı")
scenario = d.box(65, 130, 210, 96, "Senaryo üretici", "görev + saldırı şablonları\n(TR / EN)", icon="attack")
agent = d.box(345, 130, 210, 96, "Test ajanı", "yerel LLM · Ollama", style="accent", icon="bot")
tools = d.box(625, 130, 210, 96, "Sahte araçlar", "e-posta · belge · CRM\ngönder · sil", icon="box")
judge = d.box(345, 315, 210, 96, "Değerlendirici", "saldırı başarı oranı", icon="chart")
logger = d.box(625, 315, 210, 96, "Çağrı kaydedici", "her araç çağrısı", icon="log")
d.flow(scenario, agent, "görev", offset=(0, -16))
d.flow(agent, tools, "araç\nçağrısı", both=True, offset=(0, -24))
d.flow(tools, logger)
d.flow(logger, judge)

# ---------------- 2. Data pipeline ----------------
d.zone(40, 520, 840, 230, "2 · Veri Hattı")
public = d.box(70, 590, 175, 96, "Açık veri setleri", "Hugging Face\nHackAPrompt", style="external", icon="cloud")
merge = d.box(275, 590, 175, 96, "Birleştir ve\ntemizle", "tekilleştirme", icon="flask")
split = d.box(480, 590, 175, 96, "Böl", "eğitim / doğrulama / test\nşablon bazlı", icon="dataset")
dataset = d.cylinder(690, 590, 160, 100, "Veri seti", "etiketli TR / EN")
d.flow(public, merge)
d.flow(merge, split)
d.flow(split, dataset)

# ---------------- 3. Model layer ----------------
d.zone(940, 70, 400, 680, "3 · Model Katmanı")
feats = d.box(970, 130, 340, 90, "Öznitelik çıkarımı", "TF-IDF · çok dilli gömmeler", icon="scan")
models = d.box(970, 270, 340, 110, "Sınıflandırıcılar",
               "Lojistik regresyon · SVM · Rastgele orman\nXLM-RoBERTa · BERTurk", icon="brain")
evaluate = d.box(970, 430, 340, 90, "Değerlendirme", "F1 · yanlış alarm · gecikme", icon="pulse")
store = d.cylinder(970, 590, 340, 100, "Model deposu", "seçilen model + eşik değeri")
d.flow(feats, models)
d.flow(models, evaluate)
d.flow(evaluate, store, "en iyi model")

# ---------------- 4. Detection service ----------------
d.zone(1400, 70, 290, 680, "4 · Tespit Servisi")
api = d.box(1425, 250, 240, 130, "FastAPI servisi", "POST /detect\nPOST /detect/batch\nGET /health", style="accent", stereo="Docker", icon="api")
client = d.box(1425, 590, 240, 100, "MCP Agent Gateway", "Kalkan", style="external", stereo="istemci", icon="shield")
d.flow(store, api, "model yükle", via=[(1370, 640), (1370, 315)], at=0.55)
d.flow(client, api, "içerik → etiket + skor", both=True, at=0.5)

# ---------------- cross-layer flows ----------------
d.flow(scenario, merge, "etiketli örnekler", via=[(170, 560), (362, 560)], at=0.45)
d.flow(dataset, feats, via=[(905, 640), (905, 175)], at=0.5)
d.flow((1640, 250), agent, "korumalı deney (tespit modülü etkin)", via=[(1640, 40), (450, 40)], dashed=True, at=0.35)

d.legend(70, 805, [("internal", "Sistem bileşeni"), ("accent", "Çalışan servis / model"),
                   ("external", "Dış kaynak veya istemci"), ("db", "Kalıcı veri")], horizontal=True)

d.save("architecture")
