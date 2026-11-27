"""Default theme catalogue for PromptParfait / PromptPerfect.

Each theme carries:
  id        stable identifier sent by the frontend
  emoji     icon shown in the picker
  group     picker section (see GROUPS)
  label     display name per UI language
  guidance  domain-specific prompt-engineering instructions (English, for the
            rewriting model only — never shown to end users)

Admins can replace this list from Administration → PromptParfait; the code
defaults below are used whenever no override is stored.
"""

GROUPS = {
    "general": {"fr": "Général", "en": "General"},
    "science": {"fr": "Sciences & données", "en": "Science & data"},
    "tech": {"fr": "Technologie", "en": "Technology"},
    "business": {"fr": "Affaires & conseil", "en": "Business & consulting"},
    "finance": {"fr": "Finance & marchés", "en": "Finance & markets"},
    "society": {"fr": "Société & institutions", "en": "Society & institutions"},
    "creative": {"fr": "Création & communication", "en": "Creative & communication"},
    "life": {"fr": "Vie pratique", "en": "Everyday life"},
}

DEFAULT_THEMES = [
    # ---------- General ----------
    {"id": "auto", "emoji": "🪄", "group": "general",
     "label": {"fr": "Détection automatique", "en": "Auto-detect"},
     "guidance": "Infer the most relevant domain(s) from the request and apply the matching expert perspective. "
                 "If several domains are involved, ask the council to address each explicitly."},
    {"id": "general_qa", "emoji": "💬", "group": "general",
     "label": {"fr": "Question générale", "en": "General question"},
     "guidance": "Ask for a direct answer first, then the reasoning, key facts with their source type, "
                 "and the main points of disagreement or uncertainty."},
    {"id": "decision", "emoji": "⚖️", "group": "general",
     "label": {"fr": "Aide à la décision", "en": "Decision making"},
     "guidance": "Frame the decision, the options (including 'do nothing'), explicit criteria with weights, "
                 "a scored comparison table, risks, reversibility and a clear recommendation with conditions."},

    # ---------- Science & data ----------
    {"id": "gambling", "emoji": "🎲", "group": "science",
     "label": {"fr": "Jeux de hasard & probabilités", "en": "Games of chance & probability"},
     "guidance": "Require exact rules of the game, the probability model, expected value (EV), house edge, "
                 "variance and risk of ruin, with formulas and a worked numeric example. Ask the council to state "
                 "plainly that no strategy beats a negative-EV game in the long run, to separate mathematics from "
                 "superstition, and to include bankroll limits and responsible-gambling safeguards. Never promise wins."},
    {"id": "math", "emoji": "➗", "group": "science",
     "label": {"fr": "Mathématiques", "en": "Mathematics"},
     "guidance": "Ask for precise definitions and notation, a step-by-step derivation or proof, verification of the "
                 "result (sanity checks, special cases, numeric check), and the final answer clearly isolated. "
                 "Request LaTeX for formulas using $$…$$ blocks."},
    {"id": "statistics", "emoji": "📊", "group": "science",
     "label": {"fr": "Statistiques & science des données", "en": "Statistics & data science"},
     "guidance": "Specify the data, variables, sample size and question; require the method choice with its "
                 "assumptions, effect sizes with confidence intervals, pitfalls (bias, leakage, p-hacking, "
                 "causality vs correlation) and reproducible code (Python/pandas or R) when relevant."},
    {"id": "physics_chem", "emoji": "🔬", "group": "science",
     "label": {"fr": "Physique & chimie", "en": "Physics & chemistry"},
     "guidance": "Ask for the governing principles, explicit units (SI) and orders of magnitude, assumptions and "
                 "approximations, step-by-step calculations, and a plausibility check of the result."},
    {"id": "research", "emoji": "📚", "group": "science",
     "label": {"fr": "Recherche & revue de littérature", "en": "Research & literature review"},
     "guidance": "Ask for the state of knowledge, main schools of thought, strength of evidence, gaps and open "
                 "questions. Require that cited works be real and verifiable, and that uncertain references be "
                 "flagged as such rather than invented."},
    {"id": "engineering", "emoji": "⚙️", "group": "science",
     "label": {"fr": "Ingénierie & industrie", "en": "Engineering & industry"},
     "guidance": "Require requirements, constraints (cost, safety, standards/norms), design alternatives with "
                 "trade-offs, sizing calculations with units, failure modes (FMEA-style) and verification steps."},
    {"id": "agriculture", "emoji": "🌱", "group": "science",
     "label": {"fr": "Agriculture & environnement", "en": "Agriculture & environment"},
     "guidance": "Ask for the local context (climate zone, soil, season, water, budget), agronomic best practice, "
                 "a calendar of operations, costs and yields with ranges, environmental impact and low-cost options "
                 "suited to smallholders when relevant."},

    # ---------- Technology ----------
    {"id": "coding", "emoji": "💻", "group": "tech",
     "label": {"fr": "Programmation & coding", "en": "Programming & coding"},
     "guidance": "Specify language/framework and versions, inputs/outputs, edge cases and constraints. Require "
                 "complete runnable code in fenced blocks, explanation of design choices, complexity, error "
                 "handling, tests, and backward compatibility (no regression) when modifying existing code."},
    {"id": "debugging", "emoji": "🐞", "group": "tech",
     "label": {"fr": "Débogage & revue de code", "en": "Debugging & code review"},
     "guidance": "Ask for a ranked list of probable root causes, how to confirm each (logs, tests, repro steps), "
                 "the minimal safe fix as a diff, and regression risks. Request severity labels for review findings."},
    {"id": "architecture", "emoji": "🏗️", "group": "tech",
     "label": {"fr": "Architecture logicielle & DevOps", "en": "Software architecture & DevOps"},
     "guidance": "Require the context and non-functional requirements (scale, latency, cost, security), 2-3 "
                 "architecture options with trade-offs, a recommended design with components and data flows, "
                 "deployment/CI-CD, observability, and a migration plan."},
    {"id": "cybersecurity", "emoji": "🛡️", "group": "tech",
     "label": {"fr": "Cybersécurité (défensive)", "en": "Cybersecurity (defensive)"},
     "guidance": "Keep a strictly defensive scope: threat model, assets, risks ranked by likelihood × impact, "
                 "hardening and detection measures, compliance references (e.g. ISO 27001, NIST, OWASP) and an "
                 "incident-response checklist. Do not request exploit code."},
    {"id": "ai_ml", "emoji": "🤖", "group": "tech",
     "label": {"fr": "IA, ML & prompt engineering", "en": "AI, ML & prompt engineering"},
     "guidance": "Ask for problem framing, data requirements, model/approach options (including non-ML baselines), "
                 "evaluation metrics, deployment and cost considerations, risks (bias, hallucination, privacy) and "
                 "a phased plan."},
    {"id": "data_excel", "emoji": "📈", "group": "tech",
     "label": {"fr": "Analyse de données & Excel", "en": "Data analysis & spreadsheets"},
     "guidance": "Ask for the data structure, the exact formulas (Excel/Google Sheets) or code, step-by-step "
                 "instructions, a worked example on sample rows, and checks to validate results."},

    # ---------- Business & consulting ----------
    {"id": "consulting", "emoji": "🧭", "group": "business",
     "label": {"fr": "Services-conseil & stratégie", "en": "Consulting & strategy"},
     "guidance": "Use a consulting structure: situation, complication, key question; MECE issue tree; analysis "
                 "with frameworks where useful (SWOT, Porter, PESTEL, value chain); options; prioritised "
                 "recommendations with impact/effort, risks, KPIs and a 30-60-90-day roadmap."},
    {"id": "process", "emoji": "🔄", "group": "business",
     "label": {"fr": "Optimisation de processus", "en": "Process optimisation"},
     "guidance": "Ask for the current process (as-is), volumes and cycle times, then a Lean/Six Sigma analysis: "
                 "waste, bottlenecks, root causes (5 Why, Ishikawa), to-be process, automation opportunities, "
                 "quantified gains, control plan and change-management steps."},
    {"id": "project", "emoji": "📋", "group": "business",
     "label": {"fr": "Gestion de projet (Agile, PMI)", "en": "Project management (Agile, PMI)"},
     "guidance": "Require scope, deliverables, WBS or backlog, milestones, RACI, risks register with mitigations, "
                 "budget and schedule assumptions, governance and success criteria. Specify the methodology "
                 "(Scrum, Kanban, hybrid, PMBOK) when relevant."},
    {"id": "business_plan", "emoji": "🚀", "group": "business",
     "label": {"fr": "Entrepreneuriat & plan d'affaires", "en": "Entrepreneurship & business plan"},
     "guidance": "Ask for value proposition, target segments, market size with sources/assumptions, business "
                 "model and pricing, competition, go-to-market, unit economics, 3-year financial projections with "
                 "assumptions, risks and funding needs."},
    {"id": "marketing", "emoji": "📣", "group": "business",
     "label": {"fr": "Marketing & ventes", "en": "Marketing & sales"},
     "guidance": "Specify audience personas, positioning, channels, messages, budget, funnel metrics (CAC, "
                 "conversion, LTV), a content/campaign calendar and A/B test ideas."},
    {"id": "hr", "emoji": "🧑‍🤝‍🧑", "group": "business",
     "label": {"fr": "RH, recrutement & carrière", "en": "HR, recruiting & careers"},
     "guidance": "Ask for role context, competencies, legal/ethical constraints, concrete templates (job ads, "
                 "interview grids, CV/cover letter improvements) and measurable outcomes."},
    {"id": "real_estate", "emoji": "🏠", "group": "business",
     "label": {"fr": "Immobilier", "en": "Real estate"},
     "guidance": "Require location, budget, financing assumptions (rate, term, down payment), cash-flow and "
                 "return calculations, taxes and fees, risks and local regulations to verify."},

    # ---------- Finance & markets ----------
    {"id": "trading", "emoji": "💹", "group": "finance",
     "label": {"fr": "Trading & marchés financiers", "en": "Trading & financial markets"},
     "guidance": "Specify instrument, timeframe, data date and method (e.g. SMC/ICT, technical, fundamental). "
                 "Require a directional bias with justification, key levels, entry/stop/targets, risk-reward, "
                 "position sizing rule, invalidation conditions and a confidence level. Ask the council to flag "
                 "data it cannot verify and to state that this is not financial advice."},
    {"id": "investing", "emoji": "💼", "group": "finance",
     "label": {"fr": "Finance & investissement", "en": "Finance & investing"},
     "guidance": "Ask for the objective, horizon, risk tolerance and constraints; valuation or allocation method "
                 "with assumptions; scenarios (bear/base/bull); diversification and fees; risks; and a reminder "
                 "that this is not personalised financial advice."},
    {"id": "accounting", "emoji": "🧾", "group": "finance",
     "label": {"fr": "Comptabilité & fiscalité", "en": "Accounting & tax"},
     "guidance": "Require the jurisdiction and accounting framework (e.g. IFRS, ASPE, SYSCOHADA), fiscal year, "
                 "step-by-step treatment with journal entries or calculations, applicable rules to verify, and "
                 "points requiring a licensed professional."},
    {"id": "crypto", "emoji": "🪙", "group": "finance",
     "label": {"fr": "Crypto-actifs & blockchain", "en": "Crypto-assets & blockchain"},
     "guidance": "Require the asset/protocol, on-chain and market factors, tokenomics, security and custody "
                 "risks, regulatory status by jurisdiction, scenarios and risk management. Not financial advice."},

    # ---------- Society & institutions ----------
    {"id": "legal", "emoji": "⚖️", "group": "society",
     "label": {"fr": "Juridique & conformité", "en": "Legal & compliance"},
     "guidance": "Require the jurisdiction and dates, the applicable texts to check, analysis of the facts against "
                 "the rules, options and risks, documents to prepare, and a clear note that this is general "
                 "information, not legal advice, with when to consult a lawyer."},
    {"id": "public_policy", "emoji": "🏛️", "group": "society",
     "label": {"fr": "Politiques publiques & développement", "en": "Public policy & development"},
     "guidance": "Ask for the problem definition, stakeholders, evidence base, policy options with costs, "
                 "feasibility and equity impacts, a theory of change, indicators (logframe) and implementation risks. "
                 "Present contested issues even-handedly."},
    {"id": "education", "emoji": "🎓", "group": "society",
     "label": {"fr": "Éducation & pédagogie", "en": "Education & teaching"},
     "guidance": "Specify learner level and objectives; require explanations with examples, progressive "
                 "exercises with answers, common misconceptions and an assessment method."},
    {"id": "health", "emoji": "🩺", "group": "society",
     "label": {"fr": "Santé & bien-être (information)", "en": "Health & wellbeing (information)"},
     "guidance": "Ask for evidence-based general information with the quality of evidence, red-flag symptoms "
                 "that require a professional, and a clear statement that it does not replace medical advice. "
                 "Do not ask for diagnoses or dosages."},

    # ---------- Creative & communication ----------
    {"id": "writing", "emoji": "✍️", "group": "creative",
     "label": {"fr": "Rédaction & communication", "en": "Writing & communication"},
     "guidance": "Specify audience, purpose, tone, format and length; require a ready-to-use text plus 1-2 "
                 "alternative versions and short rationale for key choices."},
    {"id": "translation", "emoji": "🌐", "group": "creative",
     "label": {"fr": "Traduction & localisation", "en": "Translation & localisation"},
     "guidance": "Specify source and target languages, regional variant, register and domain glossary; require "
                 "a faithful translation, notes on ambiguous passages and culturally adapted alternatives."},
    {"id": "creative", "emoji": "🎨", "group": "creative",
     "label": {"fr": "Créativité & storytelling", "en": "Creativity & storytelling"},
     "guidance": "Specify genre, audience, tone, constraints and length; ask for several distinct concepts, then "
                 "the best one developed, with what makes it original."},
    {"id": "media", "emoji": "🎬", "group": "creative",
     "label": {"fr": "Vidéo, musique & médias", "en": "Video, music & media"},
     "guidance": "Specify platform, format, duration and audience; require a structured script or plan "
                 "(hook, sequence, call to action), production checklist and performance metrics."},

    # ---------- Everyday life ----------
    {"id": "travel", "emoji": "✈️", "group": "life",
     "label": {"fr": "Voyage & logistique", "en": "Travel & logistics"},
     "guidance": "Ask for dates, budget, constraints and preferences; require an itinerary or plan with options, "
                 "costs as ranges, documents/requirements to verify and contingency tips."},
    {"id": "personal_finance", "emoji": "🧮", "group": "life",
     "label": {"fr": "Budget & finances personnelles", "en": "Budget & personal finance"},
     "guidance": "Require income/expense structure, goals and horizon, a budget table, savings/debt strategy with "
                 "calculations and assumptions, and a note that this is not personalised financial advice."},
    {"id": "other", "emoji": "✨", "group": "life",
     "label": {"fr": "Autre (précisez)", "en": "Other (specify)"},
     "guidance": "Use the user's additional details to identify the domain and apply the most relevant expert "
                 "perspective, structure and evaluation criteria."},
]
