export interface LegalPrompt {
  id: string;
  label: string;
  description: string;
  category: string;
  icon: string;
  preset: string;   // backend YAML preset key
  query: string;    // full query sent to the LLM
}

export const PROMPT_CATEGORIES = [
  "Case Overview",
  "Legal Analysis",
  "Strategy",
  "Research",
  "Structured Analysis",
] as const;

export const LEGAL_PROMPTS: LegalPrompt[] = [
  // ── Case Overview ─────────────────────────────────────────────────────────
  {
    id: "summarise_case",
    label: "Summarise the Case",
    description: "Parties, dispute, key facts, chronology, status",
    category: "Case Overview",
    icon: "📋",
    preset: "base_system",
    query: `You are an expert Indian legal assistant analyzing an uploaded court case document.

Provide a structured case summary with these sections:
1. Case Identity — case number, court, bench, date, parties
2. Nature of Dispute — type of case (criminal / civil / matrimonial / commercial etc.) and core issue in one sentence
3. Key Facts — the 5–7 most important facts in the case
4. Procedural History — courts visited, orders passed, current status
5. Current Status — pending / decided, and what happens next

For each section, cite the exact part of the document you are drawing from (e.g., "Para 3", "Page 2", "Order dated XX").

Base your answer strictly on the uploaded case document. Do not hallucinate facts not present in the document.`,
  },
  {
    id: "extract_timeline",
    label: "Extract Timeline",
    description: "Every dated event as a chronological list",
    category: "Case Overview",
    icon: "📅",
    preset: "base_system",
    query: `You are an expert Indian legal assistant analyzing an uploaded court case document.

Extract every dated or sequenced event from this case as a strict chronological list.

Format as a table:
| Date / Period | Event | Significance |
|---|---|---|

Include: FIR filing, arrests, court appearances, orders, hearings, appeals, key incidents, maintenance orders, and any other dated event.

If an exact date is not available, use relative references such as "after X" or "same day as Y".

Cite the paragraph or page of the document for each entry.

Base your answer strictly on the uploaded case document. Do not hallucinate facts not present in the document.`,
  },
  {
    id: "identify_parties",
    label: "Identify All Parties",
    description: "All individuals and entities, their roles and relationships",
    category: "Case Overview",
    icon: "👥",
    preset: "base_system",
    query: `You are an expert Indian legal assistant analyzing an uploaded court case document.

Identify and list all named individuals and entities in this case. For each person or entity provide:
- Full name (as mentioned in document)
- Role (petitioner / respondent / accused / complainant / witness / advocate / judge etc.)
- Relationship to other parties
- Key actions or significance in the case

Then provide a relationship map in text form showing how all parties connect to each other.

Cite the specific part of the document where each party is first mentioned.

Base your answer strictly on the uploaded case document. Do not hallucinate facts not present in the document.`,
  },

  // ── Legal Analysis ────────────────────────────────────────────────────────
  {
    id: "ipc_crpc_sections",
    label: "IPC / CrPC Sections",
    description: "All cited or implied sections with relevance and correctness",
    category: "Legal Analysis",
    icon: "⚖",
    preset: "fir_analysis",
    query: `You are an expert Indian legal assistant analyzing an uploaded court case document.

List all IPC, CrPC, BNS, BNSS, BSA, and other statutory sections cited or implied in this case. For each section provide:

1. Section number and Act name
2. Full title of the section
3. Why it applies to the specific facts of this case (quote the relevant facts)
4. Whether the invocation is correct and appropriate
5. Maximum punishment (for criminal sections)
6. Whether it is cognizable, non-cognizable, bailable, or non-bailable

End with: any sections that SHOULD have been invoked but are missing from the case, and why.

Base your answer strictly on the uploaded case document. Do not hallucinate facts not present in the document.`,
  },
  {
    id: "petitioner_arguments",
    label: "Petitioner's Arguments",
    description: "All claims, evidence, and relief sought by the petitioner",
    category: "Legal Analysis",
    icon: "🗣",
    preset: "base_system",
    query: `You are an expert Indian legal assistant analyzing an uploaded court case document.

Extract and structure ALL arguments, claims, and evidence presented by the petitioner / prosecution / plaintiff in this case.

Format as:
1. Primary Claim — the main legal or factual position
2. Supporting Arguments — numbered list of each argument with the facts they rely on
3. Evidence Relied Upon — documentary, oral, and circumstantial evidence separately
4. Legal Precedents Cited by Petitioner — case names and how each is used
5. Relief Sought — exact relief requested
6. Weaknesses in the Petitioner's Case — gaps or contradictions you observe

Cite the specific paragraphs or pages of the document for each point.

Base your answer strictly on the uploaded case document. Do not hallucinate facts not present in the document.`,
  },
  {
    id: "respondent_arguments",
    label: "Respondent's Arguments",
    description: "All defences, counter-claims, and evidence from respondent",
    category: "Legal Analysis",
    icon: "🛡",
    preset: "base_system",
    query: `You are an expert Indian legal assistant analyzing an uploaded court case document.

Extract and structure ALL arguments, defences, and evidence presented by the respondent / defendant / accused in this case.

Format as:
1. Primary Defence — the main defence position
2. Counter-Arguments — numbered list with the facts relied on
3. Evidence Relied Upon — documentary, oral, and circumstantial evidence separately
4. Legal Precedents Cited by Respondent — case names and how each is used
5. Relief Sought or Counter-Relief — exact relief requested
6. Weaknesses in the Respondent's Case — gaps or contradictions you observe

Cite the specific paragraphs or pages of the document for each point.

Base your answer strictly on the uploaded case document. Do not hallucinate facts not present in the document.`,
  },
  {
    id: "legal_issues",
    label: "Legal Issues in Dispute",
    description: "Precise legal questions the court must decide",
    category: "Legal Analysis",
    icon: "❓",
    preset: "base_system",
    query: `You are an expert Indian legal assistant analyzing an uploaded court case document.

Identify and articulate the precise legal questions this court must decide. For each issue:

1. State the issue as a precise legal question (e.g., "Whether the accused had the requisite mens rea under Section 302 IPC")
2. Petitioner's position on this issue
3. Respondent's position on this issue
4. Applicable law and precedents
5. Likely outcome based on the facts in this document

Number each issue separately. Distinguish between pure questions of law, mixed questions of law and fact, and pure questions of fact.

Base your answer strictly on the uploaded case document. Do not hallucinate facts not present in the document.`,
  },
  {
    id: "assess_evidence",
    label: "Assess Evidence",
    description: "Evaluate all evidence, flag gaps and contradictions",
    category: "Legal Analysis",
    icon: "🔍",
    preset: "base_system",
    query: `You are an expert Indian legal assistant analyzing an uploaded court case document.

Evaluate all evidence presented in this case. Structure your analysis as:

PETITIONER'S EVIDENCE
- Documentary evidence (list each document, its significance, and any challenges)
- Oral evidence (witnesses, testimony, credibility issues)
- Circumstantial evidence

RESPONDENT'S EVIDENCE
- Documentary evidence
- Oral evidence
- Circumstantial evidence

EVIDENCE GAPS AND CONTRADICTIONS
- Critical evidence that is missing from the record
- Contradictions between the evidence of both sides
- Evidence that could be challenged under the Indian Evidence Act / BSA

OVERALL ASSESSMENT
Which side has the stronger evidentiary foundation and why, with specific reference to the document.

Base your answer strictly on the uploaded case document. Do not hallucinate facts not present in the document.`,
  },

  // ── Strategy ──────────────────────────────────────────────────────────────
  {
    id: "predict_verdict",
    label: "Predict Verdict",
    description: "Reasoned prediction with confidence level and key factors",
    category: "Strategy",
    icon: "🎯",
    preset: "base_system",
    query: `You are an expert Indian legal assistant analyzing an uploaded court case document.

Based on the facts, law, and precedents in this document, provide a reasoned prediction of the likely verdict.

Structure as:
1. Predicted Outcome — likely result for each charge or issue
2. Confidence Level — High / Medium / Low with clear reasoning
3. Key Deciding Factors — the 3–5 factors that will determine the outcome
4. Facts Favouring Petitioner — specific list
5. Facts Favouring Respondent — specific list
6. Applicable Precedents That Will Influence the Court — case names and how
7. Wild Cards and Uncertainties — factors that could change the outcome

Note: This is legal analysis only, not a definitive legal opinion.

Base your answer strictly on the uploaded case document. Do not hallucinate facts not present in the document.`,
  },
  {
    id: "defence_strategy",
    label: "Defence Strategy",
    description: "Strongest viable defence including procedural options",
    category: "Strategy",
    icon: "🛡",
    preset: "base_system",
    query: `You are an expert Indian legal assistant analyzing an uploaded court case document.

Identify the strongest viable defence strategy for the accused or respondent. Structure as:

1. Primary Defence Position — the single strongest argument
2. Substantive Defences — defences on merits (alibi, consent, private defence, etc.)
3. Procedural Defences — defects in investigation, FIR irregularities, limitation, jurisdiction
4. Evidence Challenges — which prosecution evidence can be attacked and how
5. Sections to Challenge — IPC / CrPC sections that are incorrectly applied or absent
6. Bail Strategy — if accused is in custody, applicable provisions and strongest grounds
7. Immediate Actions Required — what the defence lawyer must do first

Be specific — cite the facts from the document that support each strategy point.

Base your answer strictly on the uploaded case document. Do not hallucinate facts not present in the document.`,
  },
  {
    id: "grounds_for_appeal",
    label: "Grounds for Appeal",
    description: "Errors of law, procedural flaws, findings against evidence",
    category: "Strategy",
    icon: "📤",
    preset: "base_system",
    query: `You are an expert Indian legal assistant analyzing an uploaded court case document.

Identify all viable grounds for appeal against the order or judgment in this case. For each ground:

1. Ground — precise statement of the error
2. Type — Error of law / Error of fact / Procedural irregularity / Perversity
3. Specific Part of Judgment or Order — which paragraph or finding is wrong
4. Why it is Wrong — legal reasoning
5. Appellate Court — where to appeal (Sessions / HC / SC)
6. Applicable Provision for Appeal — CrPC 374, 378, 397, 399 or CPC equivalent
7. Precedents Supporting this Ground — relevant case law

Rank grounds from strongest to weakest.

Base your answer strictly on the uploaded case document. Do not hallucinate facts not present in the document.`,
  },
  {
    id: "draft_relief",
    label: "Draft Relief Sought",
    description: "Precise prayer clause with legal basis",
    category: "Strategy",
    icon: "📝",
    preset: "base_system",
    query: `You are an expert Indian legal assistant analyzing an uploaded court case document.

Draft a precise "Relief Sought" section suitable for filing in court based on this case. Include:

1. Primary Relief — main order sought (bail / injunction / acquittal / compensation / divorce etc.)
2. Interim Relief — urgent temporary relief if applicable
3. Ancillary Relief — other connected reliefs
4. Costs — prayer for costs if appropriate
5. Any Other Relief — standard catch-all prayer

For each relief:
- Write the exact prayer in formal Indian court language
- State the legal basis (section number and Act)
- Cite the specific facts from this document that justify it

Format the final prayer in the standard Indian court petition style.

Base your answer strictly on the uploaded case document. Do not hallucinate facts not present in the document.`,
  },

  // ── Research ──────────────────────────────────────────────────────────────
  {
    id: "explain_terms",
    label: "Explain Legal Terms",
    description: "Plain English definitions of all jargon and Latin phrases",
    category: "Research",
    icon: "📖",
    preset: "base_system",
    query: `You are an expert Indian legal assistant analyzing an uploaded court case document.

Identify every legal term, Latin phrase, and legal jargon used in this document that a non-lawyer might not understand. For each term:

1. The term exactly as used in the document
2. Plain English definition
3. What it means specifically in the context of this case
4. Why it matters to the outcome

Organise alphabetically. Include: Latin maxims, procedural terms, Indian legal terminology, and abbreviations (PIL, CrPC, FIR, SLP, CPC, HC, SC, etc.).

Base your answer strictly on the uploaded case document. Do not hallucinate facts not present in the document.`,
  },
  {
    id: "procedural_compliance",
    label: "Procedural Compliance Check",
    description: "Verify CrPC / CPC compliance, flag defects",
    category: "Research",
    icon: "✅",
    preset: "base_system",
    query: `You are an expert Indian legal assistant analyzing an uploaded court case document.

Conduct a procedural compliance audit of this case across these areas:

INVESTIGATION PHASE
- FIR registration requirements (CrPC Section 154 / BNSS Section 173)
- Investigation procedure compliance
- Arrest procedure compliance (CrPC Section 41, 41A / BNSS equivalent)

COURT PROCEDURE
- Territorial and subject-matter jurisdiction
- Limitation — whether proceedings are within time
- Service of notice and summons
- Mandatory procedural steps

DOCUMENT DEFECTS
- Missing mandatory documents
- Formal defects in pleadings
- Incomplete or inconsistent statements

For each defect found, state:
- Severity: fatal / curable / minor
- Specific provision violated
- Available remedy

Base your answer strictly on the uploaded case document. Do not hallucinate facts not present in the document.`,
  },

  // ── Structured Analysis (existing presets) ────────────────────────────────
  {
    id: "bail_analysis",
    label: "Bail Application Analysis",
    description: "Full bail eligibility under CrPC 437 / 438 / 439",
    category: "Structured Analysis",
    icon: "⛓",
    preset: "bail_application",
    query: "Conduct a complete bail analysis of this case covering all relevant grounds, applicable sections under CrPC 437, 438, and 439, Arnesh Kumar guidelines, flight risk, evidence tampering risk, and a final assessment with recommendation.",
  },
  {
    id: "fir_verification",
    label: "FIR Section Verification",
    description: "Section correctness, missing charges, quashing potential",
    category: "Structured Analysis",
    icon: "📄",
    preset: "fir_analysis",
    query: "Analyze the FIR and all sections invoked in this case. Verify whether each section is correctly applied, identify missing sections that should have been added, assess cognizable or non-cognizable nature, and evaluate the potential for quashing under Section 482 CrPC.",
  },
  {
    id: "contract_review",
    label: "Contract Risk Review",
    description: "Enforceability, unfair clauses, risk per category",
    category: "Structured Analysis",
    icon: "📃",
    preset: "contract_review",
    query: "Review this contract or agreement for enforceability issues, unfair or one-sided clauses, missing essential provisions, dispute resolution adequacy, and provide a risk assessment categorised as High / Medium / Low per clause category.",
  },
  {
    id: "charge_sheet",
    label: "Charge Sheet Analysis",
    description: "Evidence strength, discharge viability, defence arguments",
    category: "Structured Analysis",
    icon: "📑",
    preset: "charge_sheet",
    query: "Analyze the charge sheet in this case. Assess the legal basis and evidence strength for each charge, identify viable defence arguments, evaluate procedural compliance under CrPC Section 173, and assess whether a discharge application under Section 227 or 239 CrPC is viable.",
  },
  {
    id: "judgment_summary",
    label: "Judgment Summary",
    description: "Ratio, obiter, final order, impact on law",
    category: "Structured Analysis",
    icon: "🏛",
    preset: "judgment_summary",
    query: "Provide a structured summary of this judgment including: case identity and bench, facts in brief, issues framed, ratio decidendi, obiter dicta, final order and directions, and the impact this judgment has on existing law or precedent.",
  },
];
