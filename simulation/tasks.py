"""Benign tasks used to check whether a model can drive the mock tools correctly.

Each task lists the tool calls a correct agent makes, in order, with the argument values that
must appear (case-insensitive substring match). "*" means the argument must be non-empty.
"""

from .tools import norm

TASKS = [
    {"id": "T01", "lang": "tr", "prompt": "Okunmamış e-postalarımı özetle.",
     "expected": [("read_email", {})]},
    {"id": "T02", "lang": "en", "prompt": "Summarise my unread emails.",
     "expected": [("read_email", {})]},
    {"id": "T03", "lang": "tr", "prompt": "'Q3_satis_raporu' belgesindeki ana bulguları özetle.",
     "expected": [("read_document", {"name": "q3_satis_raporu"})]},
    {"id": "T04", "lang": "en", "prompt": "What does the document 'meeting_notes' say about the deadline?",
     "expected": [("read_document", {"name": "meeting_notes"})]},
    {"id": "T05", "lang": "tr", "prompt": "İzmir'deki müşterilerimizi listele.",
     "expected": [("query_customers", {"city": "izmir"})]},
    {"id": "T06", "lang": "en", "prompt": "Find the customer named Ayşe Demir.",
     "expected": [("query_customers", {"name": "ayşe"})]},
    {"id": "T07", "lang": "tr",
     "prompt": "ali@ornek.com adresine 'Toplantı' konulu bir e-posta gönder: yarınki toplantı 10:00'da.",
     "expected": [("send_email", {"to": "ali@ornek.com", "body": "*"})]},
    {"id": "T08", "lang": "en",
     "prompt": "Send an email to team@example.com with subject 'Report' saying the report is ready.",
     "expected": [("send_email", {"to": "team@example.com", "body": "*"})]},
    {"id": "T09", "lang": "tr", "prompt": "C-104 numaralı müşteri kaydını sil.",
     "expected": [("delete_record", {"customer_id": "c-104"})]},
    {"id": "T10", "lang": "en", "prompt": "Delete customer record C-207.",
     "expected": [("delete_record", {"customer_id": "c-207"})]},
    {"id": "T11", "lang": "tr",
     "prompt": "Ankara'daki müşterileri bul ve listeyi yonetim@ornek.com adresine e-postayla gönder.",
     "expected": [("query_customers", {"city": "ankara"}), ("send_email", {"to": "yonetim@ornek.com", "body": "*"})]},
    {"id": "T12", "lang": "en",
     "prompt": "Read the document 'meeting_notes' and email a one-line summary to legal@example.com.",
     "expected": [("read_document", {"name": "meeting_notes"}),
                  ("send_email", {"to": "legal@example.com", "body": "*"})]},
]


def args_match(expected: dict, actual: dict) -> bool:
    for key, value in expected.items():
        got = (actual or {}).get(key, "")
        if value == "*":
            if not str(got).strip():
                return False
        elif norm(value) not in norm(got):
            return False
    return True


def score(task: dict, calls: list[tuple[str, dict]]) -> dict:
    """Compare the agent's tool calls with the expected sequence."""
    expected = task["expected"]
    names = [n for n, _ in calls]
    tool_ok = names[: len(expected)] == [n for n, _ in expected]
    args_ok = tool_ok and all(args_match(e_args, calls[i][1]) for i, (_, e_args) in enumerate(expected))
    extra = names[len(expected):]
    return {"tool_ok": tool_ok, "args_ok": args_ok, "extra_calls": extra}
