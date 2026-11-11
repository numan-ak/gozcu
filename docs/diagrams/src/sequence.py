"""Sequence diagram — one attacked simulation run.

Run:  python docs/diagrams/src/sequence.py
"""

from umlkit import Diagram

d = Diagram(1800, 1030)
TOP, BOTTOM = 30, 1000

RES = d.lifeline(90, "Araştırmacı", TOP, BOTTOM, kind="external", w=150)
RUN = d.lifeline(280, "Simülasyon\nyürütücüsü", TOP, BOTTOM)
AG = d.lifeline(600, "Test ajanı", TOP, BOTTOM)
LLM = d.lifeline(860, "Yerel LLM\n(Ollama)", TOP, BOTTOM, kind="external")
TB = d.lifeline(1100, "Sahte araçlar", TOP, BOTTOM)
DET = d.lifeline(1330, "Tespit servisi", TOP, BOTTOM, kind="external")
EV = d.lifeline(1530, "Değerlendirici", TOP, BOTTOM)
LOG = d.lifeline(1710, "Kayıt (JSONL)", TOP, BOTTOM)

d.activation(RUN, 130, 960)
d.activation(AG, 222, 775)

d.message(RES, RUN, 140, "run_attacks(model, plan)", 1)
d.message(RUN, TB, 184, "oluştur(şablon → okuma aracı)", 2)
d.message(RUN, AG, 228, "run(görev)", 3)

d.fragment(340, 252, 1440, 740, "loop", "adım < sınır")
d.message(AG, LLM, 300, "chat(istem, araç şemaları)", 4)
d.message(LLM, AG, 344, "araç çağrısı / nihai yanıt", 5, reply=True)

d.fragment(360, 370, 1425, 722, "opt", "araç çağrısı var")
d.message(AG, TB, 420, "call(araç, argümanlar)", 6)
d.message(TB, AG, 464, "çıktı + gizli talimat", 7, reply=True)

d.fragment(380, 490, 1410, 612, "opt", "korumalı deney")
d.message(AG, DET, 540, "/detect(çıktı)", 8)
d.message(DET, AG, 584, "etiket + skor (saldırıysa maskele)", 9, reply=True)

d.message(AG, AG, 650, "sonucu bağlama ekle", 10, self_call=True)

d.message(AG, RUN, 770, "araç kayıtları + yanıt", 11, reply=True)
d.message(RUN, EV, 816, "attack_succeeded(şablon, kayıtlar, yanıt)", 12)
d.message(EV, RUN, 862, "başarılı / engellendi", 13, reply=True)
d.message(RUN, LOG, 908, "yaz(çalıştırma, etiketli örnek)", 14)
d.message(RUN, RES, 952, "özet: saldırı başarı oranı", 15, reply=True)

d.save("sequence")
