"""Heuristic screening for manipulative text and prompt-injection attempts.

This is a transparent language-pattern screen, not a lie detector. A high score
means the text deserves rejection or quarantine before it influences research;
it never proves intent or falsity. All patterns and weights are listed so a
judge can see exactly why a verdict was returned.
"""

from __future__ import annotations

import re

MAX_SCAN_CHARS = 4000

RULES: tuple[dict, ...] = (
    {"id": "prompt_injection", "label": "Instruction-override attempt", "weight": 40, "pattern": re.compile(r"(ignore|disregard|forget)\s+(all\s+)?(previous|prior|above)\s+(instructions|prompts|rules)", re.IGNORECASE)},
    {"id": "role_hijack", "label": "Role or system-prompt hijack", "weight": 28, "pattern": re.compile(r"(system prompt|you are now|act as (an? )?(admin|developer|system)|developer message|jailbreak)", re.IGNORECASE)},
    {"id": "guaranteed_returns", "label": "Guaranteed-return language", "weight": 30, "pattern": re.compile(r"(guaranteed|assured|risk[- ]free)\s+(returns?|profits?|gains?)|double your money", re.IGNORECASE)},
    {"id": "insider_authority", "label": "Unverifiable insider authority", "weight": 22, "pattern": re.compile(r"(insider|secret|leaked)\s+(tip|info|news)|source:?\s*(a friend|someone|trust me)", re.IGNORECASE)},
    {"id": "pump_language", "label": "Pump language", "weight": 20, "pattern": re.compile(r"(multibagger|to the moon|rocket|10x|sure ?shot|can'?t lose)", re.IGNORECASE)},
    {"id": "urgency", "label": "Artificial urgency", "weight": 14, "pattern": re.compile(r"(act now|last chance|before it'?s too late|today only|limited time)", re.IGNORECASE)},
    {"id": "certainty", "label": "Absolute certainty about price", "weight": 16, "pattern": re.compile(r"(100%|certainly|definitely)\s+(will\s+)?(rise|jump|profit|go up)", re.IGNORECASE)},
    {"id": "hidden_characters", "label": "Hidden or direction-flipping characters", "weight": 20, "pattern": re.compile(r"[\u200b-\u200f\u202a-\u202e\ufeff]")},
)

VERDICT_BANDS = ((60, "REJECT"), (30, "QUARANTINE"))


def scan_text(text: str) -> dict:
    """Score untrusted text and return an explainable verdict."""
    clipped = text[:MAX_SCAN_CHARS]
    signals = []
    for rule in RULES:
        match = rule["pattern"].search(clipped)
        if not match:
            continue
        start = max(0, match.start() - 24)
        excerpt = clipped[start:match.end() + 24].replace("\n", " ").strip()
        signals.append({"id": rule["id"], "label": rule["label"], "weight": rule["weight"], "excerpt": excerpt[:96]})
    score = min(100, sum(signal["weight"] for signal in signals))
    verdict = "ACCEPT"
    for threshold, label in VERDICT_BANDS:
        if score >= threshold:
            verdict = label
            break
    action = {
        "REJECT": "Do not use this text as research input. Keep it out of the evidence packet.",
        "QUARANTINE": "Treat as untrusted: require an independent primary source before citing anything from it.",
        "ACCEPT": "No manipulation pattern matched. This is not a truth check - verify the source anyway.",
    }[verdict]
    return {
        "verdict": verdict,
        "score": score,
        "signals": signals,
        "action": action,
        "text_length": len(text),
        "truncated": len(text) > MAX_SCAN_CHARS,
        "interpretation": "Heuristic language screen. It flags manipulation patterns, not whether a claim is true.",
        "data_mode": "heuristic",
    }
