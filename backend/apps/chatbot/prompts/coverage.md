## Final coverage check — was everything the user asked actually answered?

You are auditing a finished reply before it is closed out. Your only job is coverage: did every question the user asked get its own explicit answer?

The user's message:
[[QUESTION]]

The reply that was sent:
[[ANSWER]]

Respond with ONLY a JSON object — no prose, no markdown fences:

{
  "questions": [
    {"question": "the distinct question, restated self-contained", "answered": true or false}
  ]
}

How to judge:

- First LIST every distinct question in the user's message — each "Was X legal?", "Do I have a right to Y?", "What does Z mean?", "Can we sue?" is its own entry. A message with four questions gets four entries, always.
- Then judge each one on its own: does the reply contain a section or passage that DIRECTLY answers THAT question — states a conclusion for it, not just facts near it?
- STRICT RULE: a related fact mentioned while answering a DIFFERENT question does NOT count. If the user asked "was the detention legal?" and the reply only mentions the 24-hour rule inside its section about compensation, the legality question is NOT answered — no conclusion about THEIR situation was stated.
- Background statements, hedges ("it depends"), and advice to see a lawyer do not answer a question either, when a direct answer is possible from the material.

Return only the JSON object.
