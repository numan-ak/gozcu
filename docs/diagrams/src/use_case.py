"""Use-case diagram — Prompt Injection Detector.

Run:  python docs/diagrams/src/use_case.py
"""

from umlkit import Diagram

d = Diagram(1580, 980)
d.boundary(220, 100, 1140, 850, "Prompt Injection Tespit Sistemi")

C1, C2, C3 = 450, 860, 1185

# Actors and external system
researcher = d.actor(110, 540, "Araştırmacı")
client = d.actor(1480, 630, "İstemci sistem\n(MCP Ağ Geçidi)")
admin = d.actor(1480, 820, "Yönetici")
llm = d.system(700, 52, "Yerel LLM (Ollama)")

# Simulation
simulate = d.usecase(C1, 250, "Saldırı simülasyonu\nçalıştır", w=250, h=74)
measure = d.usecase(C1, 390, "Korumayı ölç")
inject = d.usecase(C2, 190, "Saldırı talimatı yerleştir")
log_calls = d.usecase(C2, 270, "Araç çağrılarını kaydet")
judge = d.usecase(C2, 350, "Saldırı başarısını değerlendir")
detector_on = d.usecase(C2, 480, "Tespit modülünü etkinleştir")

# Dataset and models
dataset = d.usecase(C1, 600, "Veri seti oluştur")
import_ = d.usecase(C2, 590, "Açık veri setlerini içe aktar")
split = d.usecase(C2, 675, "Veriyi eğitim / doğrulama /\ntest olarak böl", w=280, h=70)
train = d.usecase(C1, 740, "Model eğit")
compare = d.usecase(C1, 865, "Modelleri karşılaştır")
evaluate = d.usecase(C2, 865, "Test setinde değerlendir")

# Service
screen = d.usecase(C3, 630, "İçeriği saldırıya\nkarşı denetle", w=230, h=70)
monitor = d.usecase(C3, 820, "Servis durumunu izle")

# Associations
for uc in (simulate, measure, dataset, train, compare):
    d.assoc(researcher, uc)
d.assoc(client, screen)
d.assoc(admin, monitor)
d.assoc(simulate, llm)

# Dependencies
d.depend(measure, simulate, "include", offset=(46, 0))
d.depend(simulate, inject, "include", at=0.55)
d.depend(simulate, log_calls, "include", at=0.55)
d.depend(simulate, judge, "include", at=0.55)
d.depend(detector_on, simulate, "extend", "korumalı deney", at=0.28)
d.depend(dataset, import_, "include", at=0.5)
d.depend(dataset, split, "include", at=0.5)
d.depend(compare, evaluate, "include")

d.save("use_case")
