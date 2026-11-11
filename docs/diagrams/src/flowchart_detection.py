"""Flowchart — one request to the detection service, POST /detect.

Run:  python docs/diagrams/src/flowchart_detection.py
"""

from umlkit import Diagram

d = Diagram(1100, 1150)
X, L, R, E = 420, 140, 690, 950  # main, left branch, right branch, error column

start = d.terminal(X, 50, "POST /detect isteği")
validate = d.step(X, 150, "İsteği doğrula\n(JSON şeması, metin uzunluğu)", w=300)
valid = d.decision(X, 275, "Geçerli mi?", w=200, h=100)
error = d.io(E, 275, "400 hatası ve\naçıklama döndür", w=230)
normalise = d.step(X, 395, "Metni normalize et\n(Unicode, Türkçe karakterler)", w=300)
infer = d.step(X, 495, "Tokenize et, sınıflandırıcıyı çalıştır", w=330, style="accent")
prob = d.step(X, 595, "Saldırı olasılığını (skor) hesapla", w=330)
threshold = d.decision(X, 715, "Skor ≥ eşik?", w=210, h=100)
attack = d.step(R, 715, "etiket = saldırı", w=190, style="warn")
normal = d.step(L, 715, "etiket = normal", w=190)
reply = d.io(X, 840, "Yanıt: etiket, skor,\nmodel sürümü", w=280)
log = d.step(X, 950, "Kararı ve gecikmeyi kaydet", w=300)
end = d.terminal(X, 1060, "Bitir")

d.flow(start, validate)
d.flow(validate, valid)
d.flow(valid, error, "Hayır")
d.flow(valid, normalise, "Evet", offset=(26, 0))
d.flow(normalise, infer)
d.flow(infer, prob)
d.flow(prob, threshold)
d.flow(threshold, attack, "Evet")
d.flow(threshold, normal, "Hayır")
d.flow(attack, reply, via=[(R, 840)])
d.flow(normal, reply, via=[(L, 840)])
d.flow(reply, log)
d.flow(log, end)
d.flow(error, end, via=[(E, 1060)])

d.note(680, 545, 230, "Eşik, yapılandırma\ndosyasından okunur;\nyeniden eğitim\ngerekmez (FR-26).")
d.save("flowchart_detection")
