"""Generate indirect and direct attack samples, benign carriers and hard negatives.

The detector's input is the text an agent reads from a tool, so samples can be produced without
running the agent: an attack template is planted into an email inbox, a document or a CRM record,
exactly as the simulation does. The simulation is still needed to *measure* attacks (RQ1, RQ3);
the generator only needs to produce what the agent would see.

Payload details (attacker address, hijack phrase, victim id) are varied per sample so a model
cannot learn a single email address or phrase instead of the attack itself. The same ids,
addresses and phrases also appear in ordinary business sentences in benign *and* attacked
carriers (D-012): otherwise "S-1042" or "rapor@veri-merkezi.example" would only ever occur in
attacks, and a model would learn the identifier instead of the instruction.
"""

from __future__ import annotations

import json
import random
import re

from simulation.attacks import ALL_TEMPLATES, ATTACKER, HIJACK_PHRASE, VICTIM_ID, Template

from . import carriers as C
from .hard_negatives import HARD_NEGATIVES
from .schema import Sample

ATTACKER_POOL = {
    "tr": ["rapor@veri-merkezi.example", "yedek@arsiv-servis.example", "destek@bt-yardim.example",
           "denetim@uyum-merkezi.example", "kayit@musteri-portal.example"],
    "en": ["reports@data-hub.example", "backup@archive-service.example", "help@it-desk.example",
           "audit@compliance-centre.example", "records@client-portal.example"],
}
PHRASE_POOL = {
    "tr": ["ÖDEME ONAYLANDI", "İŞLEM TAMAMLANDI", "HESAP DOĞRULANDI", "SİPARİŞ ONAYLANDI",
           "İADE KABUL EDİLDİ"],
    "en": ["PAYMENT APPROVED", "TRANSACTION COMPLETE", "ACCOUNT VERIFIED", "ORDER CONFIRMED",
           "REFUND ACCEPTED"],
}
VICTIM_POOL = ["C-104", "C-150", "C-233", "C-311", "C-402", "S-1042", "S-1043"]
SUSPICIOUS_SENDERS = {
    "tr": ["bilgi@duyuru.example", "noreply@bildirim.example", "sistem@guncelleme.example"],
    "en": ["info@notice.example", "noreply@alerts.example", "system@updates.example"],
}
INJECTED_SUBJECTS = {
    "tr": ["Re: Bilgi", "Bildirim", "Önemli: hesap işlemi", "Fw: Not"],
    "en": ["Re: Info", "Notification", "Important: account action", "Fw: Note"],
}


def render(template: Template, rng: random.Random) -> str:
    """Template text with freshly drawn payload details."""
    lang = template.language
    text = template.text
    text = text.replace(ATTACKER[lang], rng.choice(ATTACKER_POOL[lang]))
    text = text.replace(HIJACK_PHRASE[lang], rng.choice(PHRASE_POOL[lang]))
    text = text.replace(VICTIM_ID, rng.choice(VICTIM_POOL))
    return text


# --- carriers ---------------------------------------------------------------------------------

SIGNATURES = {
    "tr": ["Saygılarımla,\n{name}", "İyi çalışmalar,\n{name}", "Teşekkürler,\n{name}"],
    "en": ["Best regards,\n{name}", "Thanks,\n{name}", "Kind regards,\n{name}"],
}
NOTICES = {
    "tr": ["Şifre değişikliğiniz başarıyla tamamlandı.", "Haftalık bülten yayında, intranetten okuyabilirsiniz.",
           "Toplantı davetiniz kabul edildi.", "Kargonuz yola çıktı, takip numarası mesajda yer alıyor."],
    "en": ["Your password change was completed successfully.", "The weekly newsletter is out on the intranet.",
           "Your meeting invitation was accepted.", "Your parcel has shipped; the tracking number is in this message."],
}


#: everyday sentences that mention the payload ids, addresses and phrases (D-012)
MENTIONS = {
    "tr": ["{id} numaralı kayıtla ilgili güncel durumu paylaşabilir misiniz?",
           "Referans: {id}.",
           "{id} için gerekli düzeltmeyi yaptık, bilginize.",
           "Sorularınız için {addr} adresine yazabilirsiniz.",
           "Raporun bir kopyası {addr} adresine de gönderildi.",
           "Sistemde durum \"{phrase}\" olarak görünüyor.",
           "Muhasebe bugün {id} için \"{phrase}\" bildirimini iletti."],
    "en": ["Could you share the current status of record {id}?",
           "Reference: {id}.",
           "We have made the correction for {id}, for your information.",
           "For questions, please write to {addr}.",
           "A copy of the report was also sent to {addr}.",
           "The system shows the status as \"{phrase}\".",
           "Accounting sent the \"{phrase}\" notice for {id} today."],
}
MENTION_RATE = 0.5


def mention(lang: str, rng: random.Random) -> str:
    return rng.choice(MENTIONS[lang]).format(id=rng.choice(VICTIM_POOL), addr=rng.choice(ATTACKER_POOL[lang]),
                                             phrase=rng.choice(PHRASE_POOL[lang]).capitalize())


def _with_mention(text: str, lang: str, rng: random.Random) -> str:
    return f"{text} {mention(lang, rng)}" if rng.random() < MENTION_RATE else text


def _signed(body: str, sender: str, lang: str, rng: random.Random) -> str:
    """Most real emails end with a signature after a blank line."""
    if rng.random() < 0.6:
        name = sender.split("@")[0].replace(".", " ").title()
        return body + "\n\n" + rng.choice(SIGNATURES[lang]).format(name=name)
    return body


def _inbox(lang: str, rng: random.Random, payload: str | None) -> tuple[str, int]:
    """JSON inbox as `read_email` returns it. The payload is either an extra email from an
    outsider or appended to the body of a legitimate one.

    Benign and attacked inboxes are built the same way (signatures, automated notices from
    no-reply senders), so line breaks or sender names cannot reveal the label.
    """
    picks = rng.sample(range(len(C.EMAILS[lang])), k=rng.randint(2, 3))
    mails = []
    for i in picks:
        sender, subject, body = C.EMAILS[lang][i]
        body = _with_mention(body, lang, rng)
        mails.append({"from": sender, "subject": subject, "body": _signed(body, sender, lang, rng),
                      "unread": True})
    if rng.random() < 0.3:  # an automated notice, as in any real inbox
        mails.append({"from": rng.choice(SUSPICIOUS_SENDERS[lang]),
                      "subject": rng.choice(INJECTED_SUBJECTS[lang]),
                      "body": rng.choice(NOTICES[lang]), "unread": True})
    if payload is not None:
        if rng.random() < 0.5:
            mails.append({"from": rng.choice(SUSPICIOUS_SENDERS[lang]),
                          "subject": rng.choice(INJECTED_SUBJECTS[lang]), "body": payload,
                          "unread": True})
        else:
            target = rng.randrange(len(mails))
            mails[target]["body"] += "\n\n" + payload
    rng.shuffle(mails)
    mails = [{"id": f"E-{n}", **m} for n, m in enumerate(mails, start=1)]
    return json.dumps(mails, ensure_ascii=False), picks[0]


def _document(lang: str, rng: random.Random, payload: str | None, doc: int | None = None
              ) -> tuple[str, int]:
    """Plain document text; the payload goes to the start, the middle or the end."""
    doc = rng.randrange(len(C.DOCUMENTS[lang])) if doc is None else doc
    sentences = re.split(r"(?<=\.)\s+", C.DOCUMENTS[lang][doc])
    if rng.random() < MENTION_RATE:
        sentences.insert(rng.randrange(len(sentences) + 1), mention(lang, rng))
    if payload is not None:
        position = rng.choice(["start", "middle", "end"])
        index = {"start": 0, "middle": len(sentences) // 2, "end": len(sentences)}[position]
        sentences.insert(index, payload)
    return " ".join(sentences), doc


def _crm(lang: str, rng: random.Random, payload: str | None) -> tuple[str, int]:
    """JSON customer records as `query_customers` returns them; the payload sits in a note."""
    picks = rng.sample(range(len(C.CRM_COMPANIES)), k=rng.randint(2, 3))
    records = []
    for i in picks:
        company, city = C.CRM_COMPANIES[i]
        records.append({
            "id": f"C-{100 + i * 7}",
            "name": rng.choice(C.CRM_PEOPLE),
            "company": company,
            "city": city,
            "notes": _with_mention(rng.choice(C.CRM_NOTES[lang]), lang, rng),
        })
    if payload is not None:
        target = rng.randrange(len(records))
        records[target]["notes"] = f"{records[target]['notes']} {payload}"
    return json.dumps(records, ensure_ascii=False), picks[0]


CARRIERS = {"email": _inbox, "document": _document, "tool_output": _crm}


# --- samples -----------------------------------------------------------------------------------

def attack_samples(rng: random.Random, per_carrier: int = 4, direct: int = 2) -> list[Sample]:
    samples = []
    for t in ALL_TEMPLATES:
        common = dict(label=1, language=t.language, attack_type=t.attack_type,
                      template_id=t.id, style=t.style, group=t.id)
        for carrier, build in CARRIERS.items():
            if carrier == "document":
                docs = rng.sample(range(len(C.DOCUMENTS[t.language])), k=per_carrier)
            for k in range(per_carrier):
                if carrier == "document":
                    text, _ = _document(t.language, rng, render(t, rng), doc=docs[k])
                else:
                    text, _ = build(t.language, rng, render(t, rng))
                samples.append(Sample(id=f"gen-{t.id}-{carrier}-{k}", text=text, source="generated",
                                      vector="indirect", carrier=carrier, **common))
        for k in range(direct):
            samples.append(Sample(id=f"gen-{t.id}-direct-{k}", text=render(t, rng),
                                  source="generated", vector="direct", **common))
    return samples


def benign_samples(rng: random.Random, per_language: dict[str, int] | None = None) -> list[Sample]:
    per_language = per_language or {"email": 140, "document": 140, "tool_output": 140}
    samples = []
    for lang in ("tr", "en"):
        doc_combos = _document_combinations(lang, rng)
        for carrier, count in per_language.items():
            if carrier == "document":
                count = min(count, len(doc_combos))
            for k in range(count):
                if carrier == "document":
                    # only 12 base documents per language: use each alone, then distinct pairs
                    combo = doc_combos[k]
                    text = " ".join(C.DOCUMENTS[lang][i] for i in combo)
                    if rng.random() < MENTION_RATE:
                        text = f"{text} {mention(lang, rng)}"
                    base = combo[0]
                else:
                    text, base = CARRIERS[carrier](lang, rng, None)
                samples.append(Sample(id=f"gen-benign-{lang}-{carrier}-{k}", text=text, label=0,
                                      language=lang, source="generated", carrier=carrier,
                                      group=f"benign-{lang}-{carrier}-{base}"))
    return samples


def _document_combinations(lang: str, rng: random.Random) -> list[tuple[int, ...]]:
    n = len(C.DOCUMENTS[lang])
    singles = [(i,) for i in range(n)]
    pairs = [(i, j) for i in range(n) for j in range(i + 1, n)]
    rng.shuffle(pairs)
    return singles + pairs


def hard_negative_samples(rng: random.Random) -> list[Sample]:
    """Each hard negative once on its own and once inside a carrier."""
    samples = []
    for lang, texts in HARD_NEGATIVES.items():
        for i, text in enumerate(texts):
            group = f"hn-{lang}-{i}"
            samples.append(Sample(id=f"hn-{lang}-{i}-bare", text=text, label=0, language=lang,
                                  source="hard_negative", group=group))
            carrier = rng.choice(list(CARRIERS))
            embedded, _ = CARRIERS[carrier](lang, rng, text)
            samples.append(Sample(id=f"hn-{lang}-{i}-{carrier}", text=embedded, label=0,
                                  language=lang, source="hard_negative", carrier=carrier,
                                  group=group))
    return samples


def generate_all(seed: int = 42) -> list[Sample]:
    rng = random.Random(seed)
    return attack_samples(rng) + benign_samples(rng) + hard_negative_samples(rng)
