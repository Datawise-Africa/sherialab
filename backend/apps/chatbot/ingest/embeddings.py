"""Chunking logic and collection names for the ChromaDB embedding build.

Chunked embeddings — why:
    all-MiniLM-L6-v2 reads only its first ~256 tokens (≈900 chars) of input.
    Embedding one whole case as a single vector therefore indexed little more
    than the header fields — the summary, analysis and outcome the data team
    curates never influenced search. Each case is embedded as MULTIPLE
    chunks (profile, summary, background, analysis, outcome — long sections
    split further), each within the model's real window, so a user's situation
    matches the paragraph of the court's reasoning that resembles it.
    Retrieval dedupes chunks back to cases via the case_id metadata.

    Chunk ids are "caseid::section::n" — a chunked index cannot be upserted
    over the old one-vector-per-case index, so run with --rebuild.

The management command (`build_embeddings`) owns model loading, batching,
ChromaDB writes, and console output.
"""

import re

CASE_COLLECTION = "sharia_cases"
CONSTITUTION_COLLECTION = "constitution"
LEGISLATION_COLLECTION = "legislation"


# ≈256 tokens, the real reading window of all-MiniLM-L6-v2.
CHUNK_CHAR_LIMIT = 900


def pack_sentences(text: str, limit: int) -> list:
    """Split text into sentence-packed chunks of at most ``limit`` chars."""
    sentences = re.split(r'(?<=[.!?])\s+', (text or '').strip())
    chunks, cur = [], ""
    for s in sentences:
        while len(s) > limit:  # pathological run-on: hard cut
            if cur:
                chunks.append(cur)
                cur = ""
            chunks.append(s[:limit])
            s = s[limit:]
        if cur and len(cur) + len(s) + 1 > limit:
            chunks.append(cur)
            cur = s
        else:
            cur = f"{cur} {s}".strip()
    if cur:
        chunks.append(cur)
    return chunks


def case_chunks(case) -> list:
    """One case → [(section, text), ...] chunks sized to the embedder.

    Every chunk is prefixed with the case name so it stays identifiable on
    its own, and tagged with its section (profile/summary/background/
    analysis/outcome) for future filtered search.
    """
    header = f"Case: {case.case_name or case.case_number or case.id}"

    profile_bits = [header]
    for label, val in [
        ("Citation", case.media_neutral_citation),
        ("Court", case.court_name or case.court_level),
        ("Judges", case.judges),
        ("Parties", case.parties),
        ("Legal domain", case.legal_domain or case.category),
        ("Decided", case.decision_date or case.year),
    ]:
        if val:
            profile_bits.append(f"{label}: {val}")
    chunks = [("profile", "\n".join(profile_bits)[:CHUNK_CHAR_LIMIT])]

    body_limit = max(CHUNK_CHAR_LIMIT - len(header) - 20, 300)
    for section, text in [
        ("summary", case.summary_text),
        ("background", case.introduction_and_background),
        ("analysis", case.analysis_and_determination),
        ("outcome", case.outcome),
    ]:
        if text and text.strip():
            for piece in pack_sentences(text, body_limit):
                chunks.append((section, f"{header}\n{section.title()}: {piece}"))
    return chunks


def legal_provision_chunks(provision) -> list:
    """One statute provision -> citation-prefixed, embedding-sized chunks."""
    instrument = provision.instrument
    header = f"{provision.citation}"
    if provision.heading:
        header += f" — {provision.heading}"
    hierarchy = " > ".join(filter(None, [provision.part, provision.chapter]))
    if hierarchy:
        header += f"\n{hierarchy}"
    body_limit = max(CHUNK_CHAR_LIMIT - min(len(header), 400) - 20, 300)
    pieces = pack_sentences(provision.text or provision.heading, body_limit)
    return [
        (
            "provision",
            f"{header}\n{piece}",
        )
        for piece in pieces
    ]