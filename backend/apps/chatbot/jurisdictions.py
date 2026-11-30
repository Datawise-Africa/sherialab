"""Deterministic jurisdiction guardrails for the Kenya-first chatbot.

The model may infer a legal task, but it must not silently choose which
country's law governs.  This small registry is intentionally data, not a graph
of country-specific agents: adding another supported jurisdiction later means
adding its corpus/configuration and flipping ``supported`` here.
"""

from __future__ import annotations

import re


JURISDICTIONS = {
    "KE": {
        "name": "Kenya",
        "aliases": ("kenya", "kenyan"),
        "supported": True,
    },
    "UG": {
        "name": "Uganda",
        "aliases": ("uganda", "ugandan"),
        "supported": False,
    },
    "TZ": {
        "name": "Tanzania",
        "aliases": ("tanzania", "tanzanian", "zanzibar"),
        "supported": False,
    },
    "RW": {
        "name": "Rwanda",
        "aliases": ("rwanda", "rwandan"),
        "supported": False,
    },
    "BI": {
        "name": "Burundi",
        "aliases": ("burundi", "burundian"),
        "supported": False,
    },
    "SS": {
        "name": "South Sudan",
        "aliases": ("south sudan", "south sudanese"),
        "supported": False,
    },
    "ET": {
        "name": "Ethiopia",
        "aliases": ("ethiopia", "ethiopian"),
        "supported": False,
    },
    "SO": {
        "name": "Somalia",
        "aliases": ("somalia", "somali"),
        "supported": False,
    },
    "GB": {
        "name": "United Kingdom",
        "aliases": ("united kingdom", "uk law", "english law", "england", "british law"),
        "supported": False,
    },
    "US": {
        "name": "United States",
        "aliases": ("united states", "u.s. law", "us law", "american law"),
        "supported": False,
    },
}


def mentioned_jurisdictions(text: str) -> list[dict]:
    """Return explicitly named jurisdictions, longest aliases matched first."""
    lowered = (text or "").lower()
    found: list[dict] = []
    for code, entry in JURISDICTIONS.items():
        aliases = sorted(entry["aliases"], key=len, reverse=True)
        if any(re.search(rf"(?<!\w){re.escape(alias)}(?!\w)", lowered) for alias in aliases):
            found.append({"code": code, **entry})
    return found


def jurisdiction_guard(text: str) -> dict | None:
    """Return a non-Kenya routing verdict when jurisdiction is explicit.

    No explicit country means Kenya because this deployment is a Kenya-only
    product.  One unsupported country is declined.  Kenya plus another country
    is a comparative/cross-border question and gets a focused clarification
    instead of having Kenyan law silently applied to the whole matter.
    """
    mentioned = mentioned_jurisdictions(text)
    if not mentioned or (len(mentioned) == 1 and mentioned[0]["code"] == "KE"):
        return None

    names = [item["name"] for item in mentioned]
    if len(mentioned) > 1:
        joined = ", ".join(names)
        return {
            "code": None,
            "name": joined,
            "status": "needs_clarification",
            "direct_reply": (
                f"Your question appears to involve {joined}. Sheria Lab currently "
                "researches Kenyan law only. Which part should I analyse under Kenyan law?"
            ),
        }

    country = mentioned[0]
    return {
        "code": country["code"],
        "name": country["name"],
        "status": "unsupported",
        "direct_reply": (
            f"I can identify this as a {country['name']} law question, but this "
            "version of Sheria Lab is currently grounded only in Kenyan law."
        ),
    }


def kenya_jurisdiction() -> dict:
    return {"code": "KE", "name": "Kenya", "status": "supported"}