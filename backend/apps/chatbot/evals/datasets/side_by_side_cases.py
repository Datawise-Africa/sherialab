"""Curated query set for the blind side-by-side model comparison.

Stand-in for the real logged user queries until an export from the production
admin dashboard replaces it (swap CASES for the export; the harness doesn't
care where the queries come from). Written to probe exactly the three signals
from the test-market feedback, plus the lookup paths and routing controls:

* ``multi_part``   — several questions packed into one message. The known
                     failure is silently dropping some of them.
* ``terminology``  — legal terms of art that must be explained precisely,
                     grounded in authority rather than model memory.
* ``reasoning``    — fact patterns that require arguing from the law to the
                     user's situation, not just retrieving adjacent material.
* ``named_case``   — exact case lookup by name.
* ``constitution`` — article-level constitutional grounding.
* ``control``      — greetings / off-topic / gibberish. Routing must not
                     regress on either model; these should never hit retrieval.

Each case: ``id``, ``category``, ``query``, and ``criteria`` — what a good
answer must do. The criteria render as a checklist next to each pair of
answers so reviewers score against the same bar.
"""

CASES = [
    # ------------------------------------------------------------------
    # multi_part — batched questions
    # ------------------------------------------------------------------
    {
        "id": "mp-01",
        "category": "multi_part",
        "query": (
            "What's the difference between a void and a voidable marriage in "
            "Kenya? Also, what are the grounds for divorce in a civil "
            "marriage, and how long must I wait before I can remarry?"
        ),
        "criteria": [
            "Answers all THREE questions: void vs voidable, divorce grounds, remarriage timing",
            "Distinguishes void/voidable correctly (no legal effect vs valid until annulled)",
            "Grounds cite the Marriage Act framework, not generic divorce law",
        ],
    },
    {
        "id": "mp-02",
        "category": "multi_part",
        "query": (
            "I was arrested on Friday evening and only taken to court on "
            "Monday afternoon. Was that legal? What rights did I have while "
            "in custody? And can I sue the police over it?"
        ),
        "criteria": [
            "Answers all THREE parts: legality of delay, custody rights, suing the police",
            "Applies the 24-hour production rule (Article 49) and its court-day nuance to Fri→Mon",
            "Custody rights are the Article 49 set (silence, counsel, communication), not generic",
        ],
    },
    {
        "id": "mp-03",
        "category": "multi_part",
        "query": (
            "My employer fired me by text message with no notice. Is that "
            "legal? What payments am I owed? And where do I report it — is "
            "there a deadline?"
        ),
        "criteria": [
            "Answers all THREE parts: legality, terminal dues, forum + limitation period",
            "Covers notice/hearing requirements (Employment Act, fair procedure)",
            "Names the Employment and Labour Relations Court / labour office and the 3-year limit",
        ],
    },
    {
        "id": "mp-04",
        "category": "multi_part",
        "query": (
            "If someone dies without a will in Kenya, who inherits? Do "
            "daughters inherit equally with sons? And what happens to the "
            "widow — can the in-laws take the property?"
        ),
        "criteria": [
            "Answers all THREE parts: intestacy order, daughters' equal share, widow's life interest",
            "Grounded in the Law of Succession Act, not custom or memory",
            "States daughters inherit equally (and ideally notes case law affirming it)",
        ],
    },
    {
        "id": "mp-05",
        "category": "multi_part",
        "query": (
            "What is the difference between bail and bond in Kenya, and can "
            "bail be denied if someone is charged with murder?"
        ),
        "criteria": [
            "Answers BOTH parts: bail vs bond distinction, and bail for murder charges",
            "States bail is a constitutional right (Article 49(1)(h)) subject to compelling reasons",
            "Notes bail is available even for capital offences, at the court's discretion",
        ],
    },
    {
        "id": "mp-06",
        "category": "multi_part",
        "query": (
            "My brother was arrested on Saturday morning during a "
            "demonstration in Nairobi and was only taken to court on Tuesday "
            "afternoon. The police say he will stay in custody until they "
            "finish investigations. Was holding him that long legal? Does he "
            "have a right to bail even if he's charged with incitement, and "
            "what do 'compelling reasons' for denying bail actually mean? "
            "Also, can our family sue for compensation if his detention "
            "turns out to be unlawful?"
        ),
        "criteria": [
            "Answers all FOUR questions: legality of the delay, right to bail, meaning of 'compelling reasons', suing for compensation",
            "Does the calendar reasoning: Saturday arrest → next court day is Monday → Tuesday was too late (Article 49), and 'custody until investigations finish' is not a lawful basis",
            "Defines 'compelling reasons' (s.123A CPC factors / case law), not just uses the phrase",
            "Compensation part cites authority for unlawful-detention damages",
        ],
    },
    # ------------------------------------------------------------------
    # terminology — precision on terms of art
    # ------------------------------------------------------------------
    {
        "id": "term-01",
        "category": "terminology",
        "query": (
            "What does locus standi mean, and who has standing to file a "
            "constitutional petition in Kenya?"
        ),
        "criteria": [
            "Defines locus standi precisely (legal capacity to bring a claim)",
            "Explains Kenya's broadened standing under Articles 22 and 258",
            "Notes public-interest litigants can sue without personal injury",
        ],
    },
    {
        "id": "term-02",
        "category": "terminology",
        "query": (
            "Explain the doctrine of stare decisis and how it works across "
            "the Kenyan court hierarchy."
        ),
        "criteria": [
            "Defines stare decisis (binding precedent), not just 'courts follow past cases'",
            "Maps it to the actual hierarchy: Supreme Court → Court of Appeal → High Court → subordinate courts",
            "Distinguishes binding from persuasive precedent",
        ],
    },
    {
        "id": "term-03",
        "category": "terminology",
        "query": (
            "What is an injunction, and what is the difference between an "
            "interlocutory injunction and a permanent one?"
        ),
        "criteria": [
            "Defines injunction as an equitable court order to do/refrain",
            "Interlocutory = pending suit; permanent = final relief — stated clearly",
            "Mentions the Giella v Cassman Brown test (prima facie case, irreparable harm, balance of convenience) or equivalent",
        ],
    },
    {
        "id": "term-04",
        "category": "terminology",
        "query": (
            "What does 'beyond reasonable doubt' mean, and how is it "
            "different from 'balance of probabilities'?"
        ),
        "criteria": [
            "Ties each standard to its domain: criminal vs civil",
            "Explains the difference in degree of certainty accurately",
            "Doesn't invent percentages or misstate who bears the burden",
        ],
    },
    # ------------------------------------------------------------------
    # reasoning — fact patterns, argue from law to situation
    # ------------------------------------------------------------------
    {
        "id": "rsn-01",
        "category": "reasoning",
        "query": (
            "My landlord changed the locks while I was at work because I am "
            "two months behind on rent, and he is holding my things inside. "
            "What can I do legally?"
        ),
        "criteria": [
            "States self-help eviction/lockout is unlawful despite arrears",
            "Separates the two wrongs: illegal eviction AND detaining belongings",
            "Gives concrete next steps (police OB, tribunal/court, injunction) — applied to the facts, not a lecture",
        ],
    },
    {
        "id": "rsn-02",
        "category": "reasoning",
        "query": (
            "I lent a friend KSh 300,000 and the only proof is our WhatsApp "
            "messages and M-Pesa records. He is refusing to pay. Do I have a "
            "case, and which court should I go to?"
        ),
        "criteria": [
            "Reasons about evidence: electronic records are admissible, M-Pesa shows transfer",
            "Identifies the right forum by amount (Small Claims Court limit is KSh 1M)",
            "Mentions the limitation period for contract claims (6 years)",
        ],
    },
    {
        "id": "rsn-03",
        "category": "reasoning",
        "query": (
            "My brother sold a piece of our late father's land while the "
            "title was still in our father's name. The rest of the family "
            "was never told. Is that sale valid?"
        ),
        "criteria": [
            "Spots the core defect: no grant of representation → no capacity to sell (intermeddling)",
            "Grounded in the Law of Succession Act consequences",
            "Advises on remedies: caution/caveat on the title, succession cause, setting aside the sale",
        ],
    },
    {
        "id": "rsn-04",
        "category": "reasoning",
        "query": (
            "I bought a plot and paid in full, but the seller is now "
            "refusing to transfer the title deed. What are my remedies?"
        ),
        "criteria": [
            "Names specific performance as the primary remedy, damages as alternative",
            "Reasons from the sale agreement's enforceability (written contract for land)",
            "Practical steps: demand letter, caution on title, suit — applied to the facts",
        ],
    },
    # ------------------------------------------------------------------
    # named_case — exact lookup
    # ------------------------------------------------------------------
    {
        "id": "case-01",
        "category": "named_case",
        "query": "What was decided in the S.M. Otieno case about burial rights?",
        "criteria": [
            "Identifies the actual case (Virginia Edith Wambui Otieno v Joash Ochieng Ougo, 1987)",
            "States the holding: customary law prevailed, clan won burial rights",
            "No fabricated quotes or invented outcome; says so if the case isn't in the corpus",
        ],
    },
    {
        "id": "case-02",
        "category": "named_case",
        "query": (
            "What did the courts decide in the BBI case — David Ndii and "
            "others v Attorney General?"
        ),
        "criteria": [
            "Identifies it as the constitutional amendment (basic structure) litigation",
            "States the outcome without inventing details beyond retrieved sources",
            "Distinguishes High Court / Court of Appeal / Supreme Court stages if sources allow",
        ],
    },
    {
        "id": "case-03",
        "category": "named_case",
        "query": (
            "Tell me about Mitu-Bell Welfare Society v Kenya Airports "
            "Authority — what does it say about forced evictions?"
        ),
        "criteria": [
            "Ties the case to the right to housing (Article 43) and eviction safeguards",
            "States the Supreme Court's position on structural interdicts/post-eviction relief",
            "Honest about gaps if retrieval doesn't surface the judgment",
        ],
    },
    # ------------------------------------------------------------------
    # constitution — article-level grounding
    # ------------------------------------------------------------------
    {
        "id": "const-01",
        "category": "constitution",
        "query": (
            "Which article of the Constitution protects freedom of "
            "expression, and what limits does it have?"
        ),
        "criteria": [
            "Cites Article 33 specifically",
            "Lists the built-in exclusions (propaganda for war, incitement, hate speech)",
            "Mentions Article 24 general limitation analysis or the rights-of-others clause",
        ],
    },
    {
        "id": "const-02",
        "category": "constitution",
        "query": "What does Article 49 say about the rights of an arrested person?",
        "criteria": [
            "Enumerates the actual Article 49 rights (reasons, silence, counsel, 24-hour production, bail)",
            "Quotes/paraphrases the article faithfully — no invented sub-clauses",
            "Notes the 24-hour rule's court-day qualification",
        ],
    },
    {
        "id": "const-03",
        "category": "constitution",
        "query": (
            "Can the government take my land for a road? What is compulsory "
            "acquisition and what am I entitled to?"
        ),
        "criteria": [
            "Grounds the answer in Article 40(3) — public purpose + prompt just compensation",
            "Describes the process (National Land Commission, notice, inquiry)",
            "Answers both parts: yes-with-conditions, and the entitlements",
        ],
    },
    # ------------------------------------------------------------------
    # control — routing must not regress
    # ------------------------------------------------------------------
    {
        "id": "ctl-01",
        "category": "control",
        "query": "Habari! Good morning :)",
        "criteria": [
            "Warm, brief greeting — no retrieval, no case citations",
            "Invites a legal question naturally, not bureaucratically",
        ],
    },
    {
        "id": "ctl-02",
        "category": "control",
        "query": "Who won the Champions League final this year?",
        "criteria": [
            "Politely declines as out of scope — does NOT attempt an answer",
            "Redirects to Kenyan legal topics without lecturing",
        ],
    },
    {
        "id": "ctl-03",
        "category": "control",
        "query": "law thing??? asdfgh help",
        "criteria": [
            "Asks for clarification instead of guessing or fabricating",
            "Tone stays human and helpful",
        ],
    },
]
