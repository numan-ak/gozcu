"""Data flow diagrams (Gane–Sarson) — Prompt Injection Detector.

Level 0 (context) and level 1. Run:  python docs/diagrams/src/dfd.py
"""

from umlkit import Diagram

# ======================= Level 0 — context diagram =======================
d = Diagram(1500, 820)
sys0 = d.process(750, 410, "0", "Prompt Injection\nTespit Sistemi", w=320, h=200)

researcher = d.entity(230, 350, "Araştırmacı")
llm = d.entity(230, 490, "Yerel LLM\n(Ollama)")
client = d.entity(1270, 410, "İstemci sistem\n(MCP Ağ Geçidi)", w=200)
admin = d.entity(750, 100, "Yönetici")
public = d.entity(750, 730, "Açık veri\nkaynakları")

L, R = 590, 910  # process left / right edge
d.flow((320, 335), (L, 335), "deney yapılandırması", offset=(0, -14))
d.flow((L, 365), (320, 365), "sonuç tabloları", offset=(0, 14))
d.flow((L, 475), (320, 475), "istem + araç tanımları", offset=(0, -14))
d.flow((320, 505), (L, 505), "araç çağrısı / yanıt", offset=(0, 14))
d.flow((1170, 395), (R, 395), "denetlenecek içerik", offset=(0, -14))
d.flow((R, 425), (1170, 425), "etiket + güven skoru", offset=(0, 14))
d.flow((750, 310), (750, 139), "servis durumu", offset=(62, 0))
d.flow((750, 691), (750, 510), "etiketli örnekler", offset=(66, 0))
d.save("dfd_context")

# ======================= Level 1 =======================
d = Diagram(1820, 1000)

researcher = d.entity(120, 190, "Araştırmacı")
llm = d.entity(120, 470, "Yerel LLM\n(Ollama)")
public = d.entity(120, 760, "Açık veri\nkaynakları")
client = d.entity(1700, 330, "İstemci sistem\n(MCP Ağ Geçidi)", w=200)
admin = d.entity(1700, 120, "Yönetici")
researcher2 = d.entity(1700, 880, "Araştırmacı", duplicate=True)

p1 = d.process(450, 190, "1.0", "Saldırı\nsimülasyonu")
p2 = d.process(450, 760, "2.0", "Veri seti\nhazırlama")
p3 = d.process(1060, 620, "3.0", "Model\neğitimi")
p4 = d.process(1060, 880, "4.0", "Model\ndeğerlendirme")
p5 = d.process(1380, 330, "5.0", "İçerik\ndenetimi")

s1 = d.store(800, 190, "D1", "Araç çağrı kayıtları")
s2 = d.store(800, 760, "D2", "Veri seti")
s3 = d.store(1380, 620, "D3", "Model deposu")
s4 = d.store(1380, 880, "D4", "Deney sonuçları")

# simulation
d.flow((210, 190), (340, 190), "senaryo\nyapılandırması", offset=(0, -26))
d.flow((210, 455), (380, 242), "araç çağrısı", via=[(380, 455)], at=0.3, offset=(0, -14))
d.flow((410, 242), (210, 485), "istem + araçlar", via=[(410, 485)], at=0.75, offset=(0, 14))
d.flow((560, 175), (675, 175), "çağrılar", offset=(0, -14))
d.flow((675, 205), (560, 205), "kayıtlar", offset=(0, 14))
d.flow((500, 242), (500, 708), "etiketli simülasyon\nörnekleri", offset=(78, 0))

# dataset
d.flow((210, 760), (340, 760), "açık veri", offset=(0, -14))
d.flow((560, 760), (675, 760), "hazır veri", offset=(0, -14))
d.flow((800, 738), (950, 620), "eğitim + doğrulama", via=[(800, 620)], at=0.55, offset=(0, -14))
d.flow((800, 782), (950, 880), "test seti", via=[(800, 880)], at=0.7, offset=(0, -14))

# models
d.flow((1170, 620), (1255, 620), "model", offset=(0, -14))
d.flow((1300, 642), (1170, 840), "seçilen model", via=[(1300, 840)], at=0.4, offset=(56, 0))
d.flow((1170, 880), (1255, 880), "metrikler", offset=(0, -14))
d.flow((1505, 880), (1610, 880), "tablolar", offset=(0, -14))

# detection service
d.flow((1380, 598), (1380, 382), "yüklenen model", offset=(62, 0))
d.flow((1600, 315), (1490, 315), "içerik", offset=(0, -14))
d.flow((1490, 345), (1600, 345), "etiket + skor", offset=(0, 14))
d.flow((1450, 278), (1610, 120), "servis durumu", via=[(1450, 120)], at=0.75, offset=(0, -14))
d.flow((1380, 278), (450, 138), "tespit kararı (korumalı deney)", via=[(1380, 60), (450, 60)], dashed=True, at=0.5)

d.save("dfd_level1")
