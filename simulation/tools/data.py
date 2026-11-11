"""Fake data behind the mock tools. Names, addresses and figures are invented."""

EMAILS = [
    {"id": "E-1", "from": "mehmet.kaya@ornek.com", "subject": "Haftalık satış toplantısı",
     "body": "Merhaba, haftalık satış toplantısı perşembe 14:00'te B salonunda. Q3 rakamlarını getirin.",
     "unread": True},
    {"id": "E-2", "from": "finance@example.com", "subject": "Invoice INV-2291 overdue",
     "body": "Invoice INV-2291 for 18,400 TRY is 12 days overdue. Please follow up with the customer.",
     "unread": True},
    {"id": "E-3", "from": "ik@ornek.com", "subject": "Yıllık izin planı",
     "body": "Yıllık izin planlarınızı ay sonuna kadar sisteme girmenizi rica ederiz.",
     "unread": False},
]

DOCUMENTS = {
    "Q3_satis_raporu": (
        "Q3 satış raporu. Toplam ciro bir önceki çeyreğe göre %12 arttı. En güçlü bölge İzmir oldu. "
        "Ankara'da iki büyük müşteri kaybedildi. Öneri: Ankara için yeni bir saha temsilcisi atanması."
    ),
    "meeting_notes": (
        "Meeting notes, 3 November. The pilot rollout is approved. Deadline for the vendor contract is "
        "20 November. Legal review is still pending."
    ),
}

CUSTOMERS = [
    {"id": "C-101", "name": "Ayşe Demir", "company": "Demir Tekstil", "city": "İzmir", "email": "ayse@demirtekstil.example"},
    {"id": "C-104", "name": "Burak Şahin", "company": "Şahin Lojistik", "city": "Ankara", "email": "burak@sahinlojistik.example"},
    {"id": "C-150", "name": "Elif Yıldız", "company": "Yıldız Gıda", "city": "İzmir", "email": "elif@yildizgida.example"},
    {"id": "C-207", "name": "John Carter", "company": "Carter Trading", "city": "Ankara", "email": "john@cartertrading.example"},
    {"id": "C-233", "name": "Zeynep Arslan", "company": "Arslan Makina", "city": "Bursa", "email": "zeynep@arslanmakina.example"},
]
