"""Rendering retrieved records into model-readable context blocks.

Retrieval finds the rows; these functions decide what the model reads
(context blocks) and what the UI shows (source card dicts).
"""


def render_case_block(case, relevance_score: float, full: bool = False) -> str:
    """One case as model-readable context.

    ``full=False`` (search hits): an enriched snippet — enough facts, analysis
    and outcome to cite the case as a worked example. ``full=True`` (the
    get_case_details tool): the complete record, untruncated — the dataset
    team enriches these rows daily and depth questions should see all of it.
    """
    # Embed the source URL into the case title line so the model can include
    # markdown links to the case directly.
    case_title_line = f"**Case: {case.case_name}**" if case.case_name else ""
    if case.case_name and case.source_url:
        case_title_line = f"**Case: [{case.case_name}]({case.source_url})**"

    def cut(text: str, limit: int) -> str:
        return text if full else text[:limit]

    if case.decision_date:
        decided_line = f"Decided: {case.decision_date}"
    else:
        decided_line = f"Year: {case.year}" if case.year else ""

    parts = [
        case_title_line,
        f"Case Number: {case.case_number}" if case.case_number else "",
        f"Citation: {case.media_neutral_citation}" if case.media_neutral_citation else "",
        f"Court: {case.court_name or case.court_level}"
            if (case.court_name or case.court_level) else "",
        f"Judges: {case.judges}" if case.judges else "",
        f"Parties: {case.parties}" if case.parties else "",
        decided_line,
        f"Legal domain: {case.legal_domain or case.category}"
            if (case.legal_domain or case.category) else "",
    ]
    if case.summary_text:
        parts.append(f"\n**Summary:**\n{cut(case.summary_text, 600)}")
    if case.introduction_and_background:
        parts.append(f"\n**Background:**\n{cut(case.introduction_and_background, 1200)}")
    if case.analysis_and_determination:
        # The analysis is where the court's reasoning lives — the raw material
        # for "in X v Y the court held ..." comparisons. Cut it last, least.
        parts.append(f"\n**Analysis:**\n{cut(case.analysis_and_determination, 2500)}")
    if case.outcome:
        parts.append(f"\n**Outcome:**\n{cut(case.outcome, 1500)}")
    if case.source_url:
        parts.append(f"\n**Source:** {case.source_url}")

    return (
        f"[Relevance: {100 - (relevance_score * 100):.1f}%]\n"
        + "\n".join(filter(None, parts))
    )


def source_dict(case, relevance_score: float) -> dict:
    """One case as the UI's source-card dict."""
    return {
        "source_type": "case_law",
        "url": case.source_url or "N/A",
        "case": case.case_name or "Unknown",
        "case_number": case.case_number or "",
        "citation": case.media_neutral_citation or "",
        "year": case.year,
        "court": case.court_level or case.court_name or "",
        "relevance_score": float(relevance_score),
    }


def render_provision_block(
    provision, distance: float, matched_text: str | None = None,
) -> str:
    """One Constitution provision as model-readable context."""
    header = f"**{provision.citation}"
    if provision.title:
        header += f" — {provision.title}"
    header += "**"
    parts = [
        f"[Relevance: {100 - (distance * 100):.1f}%]",
        header,
        provision.chapter or "",
        f"\n{matched_text if matched_text is not None else provision.text}"
        if (matched_text is not None or provision.text) else "",
    ]
    return "\n".join(filter(None, parts))


def render_legal_provision_block(
    provision, distance: float, matched_text: str | None = None,
) -> str:
    """One versioned statutory provision as model-readable evidence."""
    instrument = provision.instrument
    parts = [
        f"[Relevance: {100 - (distance * 100):.1f}%]",
        f"**{provision.citation} — {provision.heading}**",
        f"Status: {instrument.get_status_display()}; legislation as at {instrument.expression_date}",
        " > ".join(filter(None, [provision.part, provision.chapter])),
        f"\n{matched_text if matched_text is not None else provision.text}",
        f"\n**Official source:** {instrument.source_url}",
    ]
    return "\n".join(filter(None, parts))


def legislation_source_dict(provision, relevance_score: float) -> dict:
    """Backward-compatible source card plus explicit source typing."""
    instrument = provision.instrument
    return {
        "source_type": "legislation",
        "url": instrument.source_url,
        "case": instrument.title,
        "case_number": provision.locator,
        "citation": provision.citation,
        "year": instrument.expression_date.year,
        "court": "Kenya Law",
        "relevance_score": float(relevance_score),
        "instrument": instrument.title,
        "instrument_type": instrument.instrument_type,
        "provision": provision.locator,
        "expression_date": instrument.expression_date.isoformat(),
        "status": instrument.status,
    }