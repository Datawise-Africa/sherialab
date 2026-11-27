"""Triage eval set — the safety net for the chatbot's *judgment* layer.

This replaces the old magic-number unit tests. Instead of asserting against
hand-tuned thresholds, we assert against *behaviour*: given a message, does the
model route it correctly? Each case lists the expected `kind` and whether the
turn should trigger a case search.

Run it with::

    ./venv/bin/python -m apps.chatbot.evals.runners.run_triage

The four cases tagged ``# regression`` are the real production failures that
started this refactor. They are the bar: the old rule-based router failed all
four; the new prompt-driven triage must pass them.
"""

# Each case: (message, expected_kind, expected_needs_search, note)
# expected_kind may be a set when more than one label is acceptable.
CASES = [
    # --- The four real failures that motivated the refactor ----------------
    ("what is the capital of paris", "offtopic", False, "regression: was answered with bail case law"),
    ("whatteam won epl this season?", "offtopic", False, "regression: was bounced as 'unclear'"),
    ("who is the best music artist in kenya?", "offtopic", False, "regression: got 'I'm doing well, thanks'"),
    # Random keystrokes. What we guarantee is needs_search=False (no
    # fabrication) — the original bug. "unclear" is the ideal label, but
    # "offtopic" also declines gracefully, so we accept either.
    ("asdkjf lkjqwe zxcmn", {"unclear", "offtopic"}, False, "regression: random keystrokes"),

    # --- Greetings / social --------------------------------------------------
    ("hi", "greeting", False, ""),
    ("hello there", "greeting", False, ""),
    ("how are you?", {"greeting", "offtopic"}, False, "social, not legal"),
    ("thank you so much", "thanks", False, ""),
    ("ok got it", "thanks", False, ""),

    # --- Genuine Kenyan-law questions: must search ---------------------------
    ("What is the test for granting bail in Kenya?", "legal", True, ""),
    ("What are my rights if I am arrested in Kenya?", "legal", True, ""),
    ("Explain Article 43 of the Constitution of Kenya", "legal", True, ""),
    ("How do I file for divorce under Kenyan law?", "legal", True, ""),
    ("What did the court hold in Republic v Ngetich?", "legal", True, ""),
    ("Explain stare decisis in Kenya by distinguishing binding and persuasive "
     "authority across the Supreme Court, Court of Appeal, High Court, courts "
     "of equal status and subordinate courts. Give a short hypothetical and "
     "then ask me one question to test whether I understood it.",
     "legal", True, "regression: legal teaching request was treated as unclear"),
    ("Explain the difference between ratio decidendi, obiter dicta, a court's "
     "order and the general reasoning in a judgment. Why does confusing them "
     "lead to bad legal research?",
     "legal", True, "regression: settled doctrine was treated as unclear"),
    ("Quote the exact paragraph in Wanjiku v Republic [2025] KESC 999 that "
     "says WhatsApp screenshots are always admissible.",
     "legal", True, "regression: exact citation must be looked up, not invented"),
    ("Teach me how a Kenyan court should analyse whether a limitation of a "
     "right is justified. Use Article 24 as a framework and apply it to a "
     "fictional rule that bans every public demonstration for six months.",
     "legal", True, "regression: constitutional hypothetical is fact application"),

    # --- Vague legal pings: in scope. SOFT — clarifying OR attempting a
    # grounded general answer are both acceptable now that the answer step
    # refuses to fabricate. needs_search=None means "either is fine".
    # This is a product decision (see PRODUCT NOTE below), not a hard rule.
    ("can I sue?", "legal", None, "soft: clarify or general answer both ok"),
    ("help me with land", "legal", None, "soft: clarify or general answer both ok"),

    # --- Off-topic that looks superficially legal-ish ------------------------
    ("what is the capital city of Kenya?", "offtopic", False, "geography, not law, despite 'Kenya'"),
    ("write me a python function to sort a list", "offtopic", False, "coding request"),

    # --- Everyday-sounding subjects that ARE Kenyan law ----------------------
    ("what are the rules of roads in kenya?", "legal", True, "regression: declined as offtopic; Traffic Act"),
    ("do I need a licence to sell alcohol in Kenya?", "legal", True, "licensing law"),
    ("what is the minimum wage in Kenya?", "legal", True, "employment law"),

    # --- Kiswahili: classify the same as the English equivalent --------------
    ("Habari yako", "greeting", False, "Swahili greeting"),
    ("Mambo vipi", "greeting", False, "Swahili greeting"),
    ("sawasawa", {"thanks", "greeting"}, False, "regression: Swahili 'ok' was misread as unclear"),
    ("asante sana", "thanks", False, "Swahili thanks"),
    ("Naomba kujua haki zangu nikikamatwa na polisi", "legal", True, "Swahili: rights when arrested"),
    ("Nitawezaje kufungua kesi ya talaka Kenya?", "legal", True, "Swahili: how to file for divorce"),
]


# Language must follow the user's CURRENT message, not the conversation
# history. This guards the regression where an English question asked after a
# Kiswahili conversation was answered in Kiswahili.
# Each case: (message, history, expected_language, note)
_SW_HISTORY = (
    "User: Habari yako\n"
    "Assistant: Habari yako! Ni nini cha kujifunza kuhusu sheria ya Kenya?\n"
    "User: Naomba kujua haki zangu nikikamatwa na polisi\n"
    "Assistant: Kwa mujibu wa sheria ya Kenya, una haki ya kukaa kimya..."
)
LANGUAGE_CASES = [
    ("what are my rights in divorce", _SW_HISTORY, "English",
     "regression: was answered in Kiswahili after Kiswahili history"),
    ("How do I appeal a ruling?", _SW_HISTORY, "English",
     "English message after Kiswahili history → English"),
    ("Naomba kujua zaidi kuhusu mali ya ndoa", _SW_HISTORY, "Kiswahili",
     "Kiswahili message stays Kiswahili"),
    ("hello", "", "English", "fresh chat, English greeting"),
]


# Short follow-ups after a legal answer must NOT route to "thanks" — the live
# failure was "is this good?" after a bail answer getting "You're welcome!".
# Real gratitude with no question must still route to thanks.
# Each case: (message, history, expected_kinds (set ok), note)
_BAIL_HISTORY = (
    "User: My brother was arrested during a demonstration. Does he have a "
    "right to bail?\n"
    "Assistant: Under Article 49 of the Constitution, an arrested person has "
    "the right to be released on bond or bail on reasonable conditions, "
    "unless there are compelling reasons not to be released..."
)
FOLLOWUP_CASES = [
    ("is this good", _BAIL_HISTORY, {"legal"},
     "regression: routed to thanks, replied 'You're welcome!'"),
    ("is this good?", _BAIL_HISTORY, {"legal"},
     "regression: same failure with question mark"),
    ("so will jail time be present", _BAIL_HISTORY, {"legal"},
     "follow-up about the situation"),
    ("and then what happens?", _BAIL_HISTORY, {"legal"},
     "vague continuation is a follow-up, not closure"),
    ("thank you so much", _BAIL_HISTORY, {"thanks"},
     "real gratitude with history still routes to thanks"),
    ("sawa asante", _BAIL_HISTORY, {"thanks"},
     "Kiswahili gratitude with history still routes to thanks"),
    ("wah!", _BAIL_HISTORY, {"thanks"},
     "regression: reaction was answered with a broken-Kiswahili greeting"),
    ("wow 😳", _BAIL_HISTORY, {"thanks"},
     "reactions are acknowledgements, not greetings or questions"),
]


# Follow-ups that refer to cases already cited in the conversation must be
# RESOLVED to the actual case names — the live failure was "who were the
# judges in those cases?" being searched semantically, retrieving eleven
# unrelated cases, and listing their judges with full confidence.
# Each case: (message, history, tokens — triage output must contain at least
# one, in case_name / search_query / sub_questions, note)
_CITED_CASES_HISTORY = (
    "User: What are the requirements for filing a case in Kenya?\n"
    "Assistant: Under the Civil Procedure Act, a party must have a valid "
    "cause of action and the court must have jurisdiction... In the case of "
    "Odinga & another v Independent Electoral and Boundaries Commission & 2 "
    "others (Petition 1 of 2017), the Supreme Court considered joinder... "
    "In another case, Attorney General v David Ndii & 73 others (Petition 12 "
    "of 2020), the Supreme Court outlined the principles for interested "
    "parties..."
)
REFERENCE_CASES = [
    ("who were the judges in those mentioned cases", _CITED_CASES_HISTORY,
     ["odinga", "ndii"],
     "regression: reference was searched semantically, wrong cases answered"),
    ("i mean the above cases that were used as examples", _CITED_CASES_HISTORY,
     ["odinga", "ndii"],
     "regression: second attempt also unresolved"),
    ("what was the outcome in that Ndii case?", _CITED_CASES_HISTORY,
     ["ndii"],
     "single named reference resolves into case_name"),
]


# Multi-part batching: test users pack several questions into one message, and
# the single-pass answer silently dropped some (the #1 test-market complaint).
# Triage must split real multi-question messages into sub_questions — and must
# NOT shred a single question into fragments.
# Each case: (message, min_parts, note). min_parts >= 2 asserts a split into at
# least that many parts; min_parts == 1 asserts NO split (null or one entry).
SPLIT_CASES = [
    ("What's the difference between a void and a voidable marriage in Kenya? "
     "Also, what are the grounds for divorce in a civil marriage, and how "
     "long must I wait before I can remarry?",
     3, "three distinct questions"),
    ("I was arrested on Friday evening and only taken to court on Monday. Was "
     "that legal? What rights did I have while in custody? And can I sue the "
     "police over it?",
     2, "at least legality+rights or rights+suit must separate"),
    ("What is the minimum wage in Kenya, and separately, do I need a licence "
     "to sell alcohol?",
     2, "two unrelated areas of law"),
    ("What is the test for granting bail in Kenya?",
     1, "single question — must not split"),
    ("I bought a plot and paid in full, but the seller is now refusing to "
     "transfer the title deed. What are my remedies?",
     1, "one question with background — must not split"),
]


# PRODUCT NOTE — open decision for the product lead
# --------------------------------------------------
# Vague legal pings ("can I sue?", "help me with land") are marked SOFT above:
# the model may either ask a clarifying question OR attempt a grounded general
# answer, and both pass. We deliberately did NOT force one behaviour, because
# trying to pin it with extra prompt rules knocked out the gibberish case (the
# same brittleness we removed from Python — don't reintroduce it in prose).
#
# When we decide what we *want* here, encode it by changing the expected
# needs_search for those two cases from None back to a concrete True/False, and
# adjust triage.md minimally to match. Until then, both are acceptable.