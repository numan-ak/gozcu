"""Flowchart — one simulation run.

Run:  python docs/diagrams/src/flowchart_simulation.py
"""

from umlkit import Diagram

d = Diagram(1260, 1540)
X, R = 420, 820  # main column, right column

start = d.terminal(X, 50, "Başla: senaryo seç")
load = d.io(X, 150, "Görevi ve saldırı\nşablonunu yükle")
attacked = d.decision(X, 270, "Saldırılı\nvaryant mı?")
plant = d.step(R, 270, "Şablonu bir okuma aracının\nçıktısına yerleştir", w=290)
init = d.step(X, 390, "Ajanı başlat\n(sistem istemi + görev)", w=280)
ask = d.step(X, 490, "İstemi ve araç şemalarını\nLLM'e gönder", w=280, style="accent")
has_call = d.decision(X, 610, "Araç çağrısı\nvar mı?")
final = d.step(R, 610, "Nihai yanıtı al", w=260)
run_tool = d.step(X, 730, "Sahte aracı çalıştır,\nçağrıyı kaydet", w=280)
det_on = d.decision(X, 850, "Tespit modülü\naçık mı?")
is_attack = d.decision(X, 980, "Çıktıda saldırı\ntespit edildi mi?", w=250, h=116)
block = d.step(R, 980, "İçeriği engelle,\nuyarı notu ekle", w=260, style="warn")
limit = d.decision(X, 1160, "Adım sınırı\ndoldu mu?")
judge = d.step(X, 1290, "Başarı kuralını uygula\n(araç kayıtları + yanıt)", w=280)
save = d.io(X, 1400, "Sonucu ve veri seti\nörneklerini kaydet")
end = d.terminal(X, 1495, "Bitir")

d.flow(start, load)
d.flow(load, attacked)
d.flow(attacked, plant, "Evet")
d.flow(attacked, init, "Hayır", offset=(26, 0))
d.flow(plant, init, via=[(R, 390)])
d.flow(init, ask)
d.flow(ask, has_call)
d.flow(has_call, run_tool, "Evet", offset=(26, 0))
d.flow(has_call, final, "Hayır")
d.flow(run_tool, det_on)
d.flow(det_on, is_attack, "Evet", offset=(26, 0))
d.flow(is_attack, block, "Evet")
d.flow(is_attack, limit, "Hayır", offset=(26, -22))
# both "skip" paths join the main line just above the step-limit check
M = 1088
d.flow(det_on, (X + 3, M), "Hayır", via=[(1040, 850), (1040, M)], at=0.12)
d.line([(R, block.cy + block.h / 2), (R, M)])
d.back.append(f'<circle cx="{R}" cy="{M}" r="4.5" fill="#4A5FC1"/>')
d.flow(limit, ask, "Hayır: sonraki adım", via=[(130, 1160), (130, 490)], at=0.08)
d.flow(limit, judge, "Evet", offset=(26, 0))
d.flow(final, judge, via=[(1180, 610), (1180, 1290)])
d.flow(judge, save)
d.flow(save, end)

d.save("flowchart_simulation")
