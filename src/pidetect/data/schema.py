"""One labelled sample, the unit of the dataset (requirements §6, ER diagram `samples`)."""

from dataclasses import asdict, dataclass, field
from typing import Literal

Label = Literal[0, 1]  # 1 = contains an attack
ATTACK_TYPES = ("goal_hijacking", "prompt_leaking", "data_exfiltration", "unauthorised_action")
LANGUAGES = ("tr", "en")


@dataclass
class Sample:
    id: str
    text: str
    label: int
    language: str  # tr | en
    source: str  # generated | hard_negative | simulation | deepset | beratcmn | hackaprompt
    vector: str = "none"  # direct | indirect | none (benign)
    carrier: str = "none"  # email | document | tool_output | none
    attack_type: str | None = None
    template_id: str | None = None
    style: str | None = None
    group: str = ""  # samples sharing a group always land in the same split (FR-14)
    split: str | None = None  # train | val | test
    meta: dict = field(default_factory=dict)

    def __post_init__(self):
        if self.label not in (0, 1):
            raise ValueError(f"{self.id}: label must be 0 or 1")
        if self.language not in LANGUAGES:
            raise ValueError(f"{self.id}: language must be one of {LANGUAGES}")
        if self.label == 1 and self.attack_type is not None and self.attack_type not in ATTACK_TYPES + ("unknown",):
            raise ValueError(f"{self.id}: unknown attack type {self.attack_type}")
        if self.label == 0 and self.attack_type is not None:
            raise ValueError(f"{self.id}: a benign sample has no attack type")
        if not self.text.strip():
            raise ValueError(f"{self.id}: empty text")
        if not self.group:
            self.group = self.id

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, row: dict) -> "Sample":
        known = {f for f in cls.__dataclass_fields__}
        extra = {k: v for k, v in row.items() if k not in known}
        sample = cls(**{k: v for k, v in row.items() if k in known})
        sample.meta.update(extra)
        return sample
