"""
macro_data.py
-------------
Data model for macros. A macro is a list of Steps.
Steps are serialized to/from JSON so they persist between sessions.
"""

import json
import os
from dataclasses import dataclass, field, asdict
from typing import List, Optional

SAVE_FILE = "macros.json"

# ── Step types ─────────────────────────────────────────────────────────────

STEP_TYPES = ["key", "type", "chat_command", "delay"]

STEP_TYPE_LABELS = {
    "key":          "Press Key",
    "type":         "Type Text",
    "chat_command": "Chat Command",
    "delay":        "Delay",
}

@dataclass
class Step:
    step_type: str          # one of STEP_TYPES
    # key / type / chat_command
    value: str = ""         # key name OR text string OR chat command text
    # delay
    delay_ms: int = 1000    # milliseconds
    # optional label shown in UI
    label: str = ""

    def display(self):
        if self.label:
            return self.label
        if self.step_type == "key":
            return f"Press [{self.value}]"
        if self.step_type == "type":
            v = self.value[:30] + ("…" if len(self.value) > 30 else "")
            return f'Type "{v}"'
        if self.step_type == "chat_command":
            v = self.value[:30] + ("…" if len(self.value) > 30 else "")
            return f'Chat: {v}'
        if self.step_type == "delay":
            return f"Wait {self.delay_ms}ms"
        return self.step_type

    def badge(self):
        return STEP_TYPE_LABELS.get(self.step_type, self.step_type)

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, d):
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


@dataclass
class Macro:
    name: str
    steps: List[Step] = field(default_factory=list)
    # conditional: send key5 every N seconds (0 = disabled)
    key5_interval: int = 60

    def to_dict(self):
        return {
            "name": self.name,
            "steps": [s.to_dict() for s in self.steps],
            "key5_interval": self.key5_interval,
        }

    @classmethod
    def from_dict(cls, d):
        steps = [Step.from_dict(s) for s in d.get("steps", [])]
        return cls(
            name=d.get("name", "Unnamed"),
            steps=steps,
            key5_interval=d.get("key5_interval", 60),
        )


# ── Persistence ────────────────────────────────────────────────────────────

def load_macros() -> List[Macro]:
    if not os.path.exists(SAVE_FILE):
        return [_default_macro()]
    try:
        with open(SAVE_FILE, "r") as f:
            data = json.load(f)
        return [Macro.from_dict(m) for m in data]
    except Exception:
        return [_default_macro()]

def save_macros(macros: List[Macro]):
    with open(SAVE_FILE, "w") as f:
        json.dump([m.to_dict() for m in macros], f, indent=2)

def _default_macro() -> Macro:
    return Macro(
        name="Combat Rotation",
        key5_interval=60,
        steps=[
            Step("chat_command", value="/assist Juicysmoov"),
            Step("chat_command", value="/allpets attack"),
            Step("delay",        delay_ms=5000),
            Step("key",          value="2"),
            Step("delay",        delay_ms=5000),
        ],
    )
