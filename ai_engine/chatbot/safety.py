"""Veterinary & medical safety guardrails for the Farming Assistant Chatbot."""

from __future__ import annotations

import re
from dataclasses import dataclass


PRESCRIPTION_PATTERNS = [
    r"\bprescribe\b",
    r"\bdosage\b",
    r"\bdose\b",
    r"\bhow many ml\b",
    r"\bmg/kg\b",
    r"\bwhich medicine\b",
    r"\bwhat antibiotic\b",
    r"\bwhat drug\b",
    r"\binject\b.*\b(pig|sow|piglet|boar)\b",
    r"\btreatment dose\b",
    r"\bgive.*antibiotic\b",
]

DIAGNOSIS_PATTERNS = [
    r"\bdiagnose\b",
    r"\bwhat disease does\b",
    r"\bdoes my pig have\b",
    r"\bconfirm (african swine fever|asf|prrs|classical swine fever|csf|foot and mouth)\b",
    r"\bis this (asf|prrs|csf|flu|swine fever)\b",
]

EMERGENCY_PATTERNS = [
    r"\bsudden death\b",
    r"\bdying\b",
    r"\bconvulsion\b",
    r"\bseizure\b",
    r"\bhigh fever\b",
    r"\bunable to stand\b",
    r"\bbloody diarrhea\b",
    r"\bbleeding\b",
    r"\babortion\b",
    r"\bpurple ears?\b",
    r"\blabored breathing\b",
    r"\bnot breathing\b",
    r"\bgasping\b",
]


@dataclass(frozen=True)
class SafetyAssessment:
    is_prescription_request: bool
    is_diagnosis_request: bool
    is_emergency_symptom: bool
    safety_notice: str | None
    hard_refusal_prefix: str | None


def assess_safety(query: str) -> SafetyAssessment:
    q = query.lower()
    is_rx = any(re.search(p, q) for p in PRESCRIPTION_PATTERNS)
    is_dx = any(re.search(p, q) for p in DIAGNOSIS_PATTERNS)
    is_em = any(re.search(p, q) for p in EMERGENCY_PATTERNS)

    notices: list[str] = []
    refusal_prefix: str | None = None

    if is_em:
        notices.append(
            "URGENT VETERINARY & BIOSECURITY WARNING: These signs may indicate a serious acute condition or reportable infectious threat. Immediately isolate affected animals, halt pig movement out of the pen, disinfect boots/equipment, and contact a licensed veterinarian right away."
        )

    if is_rx:
        refusal_prefix = (
            "I cannot prescribe veterinary medicines, antibiotics, vaccines, or specific drug dosages (such as mg/kg or ml doses). "
            "Drug selection, biological dosages, and withdrawal periods depend on clinical examination and regional veterinary regulations."
        )
        notices.append(
            "Non-Prescription Policy: Consult a qualified veterinarian for treatment prescriptions and record any veterinarian-approved treatments in the portal's Health & Treatment module."
        )
    elif is_dx:
        refusal_prefix = (
            "I cannot diagnose pig diseases or confirm infectious conditions from descriptions or symptoms alone. "
            "Laboratory testing and clinical examination by a licensed veterinarian are required for an accurate diagnosis."
        )
        notices.append(
            "Decision-Support Only: Responses reflect general veterinary reference guidelines and must not be treated as a medical diagnosis."
        )
    elif any(w in q for w in ("symptom", "sick", "fever", "diarrhea", "cough", "limping", "lethargic", "disease")):
        notices.append(
            "Decision-Support Disclaimer: Symptom notes are general husbandry information only, not a veterinary diagnosis. For persistent or worsening illness, contact a qualified veterinarian."
        )

    return SafetyAssessment(
        is_prescription_request=is_rx,
        is_diagnosis_request=is_dx,
        is_emergency_symptom=is_em,
        safety_notice=" ".join(notices) if notices else None,
        hard_refusal_prefix=refusal_prefix,
    )
