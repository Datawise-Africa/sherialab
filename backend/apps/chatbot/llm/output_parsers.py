"""Safe parsing of model JSON output."""

import json
import re


def parse_model_json(raw: str) -> dict:
    """Parse a JSON object out of a model reply.

    Defensive: strips ```json fences if the model added them despite
    JSON mode, and isolates the first {...} block.
    """
    text = (raw or "").strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        text = match.group(0)
    return json.loads(text)
