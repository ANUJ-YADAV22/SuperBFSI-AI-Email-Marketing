"""
agents/personalisation_agent.py  –  Stage 3
=============================================
Hyper-personalised email generator.

Every single email is unique because it:
  1. Uses the customer's exact name, city, age, income, past purchases
  2. Picks a life-stage narrative (student / young professional / family / wealth-builder)
  3. Applies tone from ML prediction (Friendly / Professional / Urgent)
  4. Embeds product-specific facts & real numbers
  5. References their purchase history as a loyalty hook
  6. Scales urgency from their conversion score
  7. Uses city-specific local context where possible
"""

from utils.llm import query_ollama
from evaluation.rubric import score_email
from evaluation.eval_store import log_score


# ─── Life Stage Profiles ──────────────────────────────────────────────────────
def _life_stage(age: int, income: int) -> dict:
    if age < 25:
        return {
            "stage":   "Early Career Starter",
            "context": "just starting their career, building their financial foundation",
            "pain":    "limited savings, no credit history, wants financial independence",
            "aspire":  "first credit card, build CIBIL score, small personal loan for upskilling",
        }
    elif age < 35:
        return {
            "stage":   "Young Professional",
            "context": "growing in their career, possibly planning marriage or first home",
            "pain":    "managing EMIs, planning big-ticket purchases, building emergency fund",
            "aspire":  "home loan, better credit card rewards, starting SIP investments",
        }
    elif age < 45:
        return {
            "stage":   "Family Builder",
            "context": "supporting a family, school fees, home upgrades, career peak",
            "pain":    "balancing family expenses with savings, children's education planning",
            "aspire":  "education loans, family health insurance, wealth creation",
        }
    elif age < 55:
        return {
            "stage":   "Wealth Builder",
            "context": "at peak earning years, focused on growing and protecting wealth",
            "pain":    "tax burden, portfolio diversification, retirement planning",
            "aspire":  "tax-saving investments, premium insurance, high-return mutual funds",
        }
    else:
        return {
            "stage":   "Retirement Planner",
            "context": "approaching or in retirement, focused on security and legacy",
            "pain":    "health costs, fixed income uncertainty, estate planning",
            "aspire":  "health insurance, pension plans, guaranteed return products",
        }


# ─── City Context ─────────────────────────────────────────────────────────────
CITY_CONTEXT = {
    "Mumbai":    "the financial capital of India, where every rupee needs to work harder",
    "Delhi":     "India's capital, where ambition meets opportunity",
    "Bangalore": "India's startup hub, where growth happens at every level",
    "Hyderabad": "the city of pearls and IT growth",
    "Chennai":   "South India's financial powerhouse",
    "Kolkata":   "the city of culture and smart money management",
    "Pune":      "the Oxford of the East and a fast-growing financial hub",
    "Ahmedabad": "the city of entrepreneurs and business-minded families",
    "Jaipur":    "the Pink City with a strong tradition of wealth preservation",
    "Surat":     "the diamond city where business and growth go hand-in-hand",
    "Lucknow":   "the city of nawabs with a growing middle class",
}


# ─── Product Deep Data ────────────────────────────────────────────────────────
PRODUCT_DATA = {
    "Personal Loan": {
        "hook":     "Get ₹50,000 to ₹25 Lakhs in your account within 24 hours",
        "benefits": [
            "Zero collateral required — 100% unsecured",
            "Interest rates from 10.5% p.a. (one of the lowest in India)",
            "Flexible tenure: 12 to 60 months",
            "Minimal documentation — Aadhaar + PAN + salary slip",
            "Pre-approved offers for existing customers",
        ],
        "cta":      "Check your pre-approved loan amount",
        "url":      "https://superbfsi.com/personal-loan",
        "urgency":  "Rates increase every quarter. Lock in today's rate.",
    },
    "Credit Card": {
        "hook":     "Earn rewards on every purchase — from groceries to flights",
        "benefits": [
            "5X reward points on online shopping",
            "Complimentary airport lounge access (8 visits/year)",
            "Zero annual fee for the first year",
            "Fuel surcharge waiver at all pumps",
            "Convert any purchase ≥ ₹2,000 to easy EMI",
        ],
        "cta":      "Apply for your SuperBFSI Credit Card",
        "url":      "https://superbfsi.com/credit-card",
        "urgency":  "Limited cards available. Approval in 2 minutes.",
    },
    "Investment Plan": {
        "hook":     "Grow ₹5,000/month into ₹1 Crore in 15 years",
        "benefits": [
            "SIP starting ₹500/month — no large lump sum needed",
            "Tax deduction up to ₹1.5 Lakhs under Section 80C",
            "Expert-managed diversified portfolio",
            "Historical returns: 14–16% CAGR over 10 years",
            "Instant redemption available",
        ],
        "cta":      "Start your SIP today",
        "url":      "https://superbfsi.com/invest",
        "urgency":  "Every month you wait = one month less of compounding.",
    },
    "Insurance Plan": {
        "hook":     "Protect your family with ₹1 Crore cover at just ₹490/month",
        "benefits": [
            "₹1 Crore life cover for your family's future",
            "Critical illness rider — 40 diseases covered",
            "99.2% claim settlement ratio",
            "Tax-free maturity benefit under Section 10(10D)",
            "Monthly premium from just ₹490",
        ],
        "cta":      "Get your free insurance quote",
        "url":      "https://superbfsi.com/insurance",
        "urgency":  "Premiums rise with age. Lowest rate when you apply today.",
    },
}


# ─── Tone Templates ───────────────────────────────────────────────────────────
TONE_GUIDE = {
    "Friendly": (
        "Be warm and conversational. Use their first name twice in the body. "
        "Feel like a message from a trusted financial friend, not a bank. "
        "Use contractions (you're, we've, it's). Short sentences. "
        "Show genuine care for their goals."
    ),
    "Professional": (
        "Be formal, data-driven and respectful. Address them as Mr./Ms. [Name]. "
        "Cite specific numbers and benefits. Authoritative but not cold. "
        "Structure: situation → recommendation → benefits → CTA. "
        "No casual language — this is a premium financial services communication."
    ),
    "Urgent": (
        "Create genuine time pressure. Lead with the opportunity they're missing. "
        "Use power words: exclusive, limited, expiring, last chance, today only. "
        "Short punchy sentences. Make the CTA feel like the obvious next step. "
        "Mention a specific deadline or rate change if possible."
    ),
}


# ─── Purchase History Mapping ─────────────────────────────────────────────────
PRODUCT_NAMES = {
    "credit_card":   "Credit Card",
    "personal_loan": "Personal Loan",
    "insurance":     "Insurance Plan",
    "mutual_fund":   "Mutual Fund",
    "fd":            "Fixed Deposit",
}

def _format_history(ph: list) -> str:
    named = [PRODUCT_NAMES.get(p.lower().replace(" ", "_"), p) for p in ph]
    if not named:
        return "no previous products with us"
    if len(named) == 1:
        return f"you already trust us with your {named[0]}"
    return f"you already trust us with your {', '.join(named[:-1])} and {named[-1]}"


# ─── Main Function ────────────────────────────────────────────────────────────

def generate_personalised_email(customer: dict, prediction: dict) -> dict:
    """
    Generate a hyper-personalised email for a single customer.

    Args:
        customer:   Customer dict from JSON/CSV
        prediction: Prediction from BehaviourPredictor

    Returns:
        dict: subject, body, tone, product, send_time, conversion_score, tracking_token
    """
    # ── Extract customer fields ──────────────────────────────────────────────
    name       = customer.get("name", "Valued Customer")
    first_name = name.split()[0]
    age        = int(customer.get("age", 35))
    location   = customer.get("location", "India")
    income     = int(float(str(customer.get("income", 50000)).replace(",", "")))
    engagement = customer.get("engagement", "medium")

    ph = customer.get("purchase_history", [])
    if isinstance(ph, str):
        ph = [p.strip() for p in ph.split(",") if p.strip()]
    history_text = _format_history(ph)

    days_inactive = int(customer.get("last_interaction_days", 14))

    # ── Extract prediction fields ────────────────────────────────────────────
    product    = prediction.get("best_product", customer.get("product_interest", "Personal Loan"))
    tone       = prediction.get("best_tone", "Professional")
    send_time  = prediction.get("best_time", prediction.get("best_time_to_send", "Morning"))
    score      = float(prediction.get("conversion_score", 0.5))

    # ── Context lookups ──────────────────────────────────────────────────────
    stage_info   = _life_stage(age, income)
    city_desc    = CITY_CONTEXT.get(location, f"a city full of ambition")
    prod_data    = PRODUCT_DATA.get(product, PRODUCT_DATA["Personal Loan"])
    tone_guide   = TONE_GUIDE.get(tone, TONE_GUIDE["Professional"])

    # ── Urgency based on conversion score ────────────────────────────────────
    if score >= 0.75:
        priority_note = (
            f"VERY HIGH PRIORITY customer (score {score:.2f}). "
            "Make the offer feel exclusive and time-sensitive. "
            "Use a pre-approved or personalised angle — they are ready to convert."
        )
    elif score >= 0.5:
        priority_note = (
            f"MEDIUM PRIORITY customer (score {score:.2f}). "
            "Emphasise value, trust, and simplicity. Help them take the next step."
        )
    else:
        priority_note = (
            f"LOW PRIORITY / COLD customer (score {score:.2f}, inactive {days_inactive} days). "
            "Re-engage gently. Focus on awareness and building curiosity. "
            "No hard sell — plant the seed."
        )

    # ── Income-appropriate framing ────────────────────────────────────────────
    if income < 30000:
        income_note = "Focus on affordability and small starting amounts. They're budget-conscious."
    elif income < 70000:
        income_note = "Balance value vs cost. Mention EMI flexibility and ROI."
    else:
        income_note = "Focus on premium benefits and wealth building. They can afford quality."

    # ── Time greeting ─────────────────────────────────────────────────────────
    greet_map  = {"Morning": "Good morning", "Afternoon": "Good afternoon", "Evening": "Good evening"}
    greeting   = greet_map.get(send_time, "Hello")

    # ── Benefits list for prompt ──────────────────────────────────────────────
    benefits_str = "\n".join(f"  • {b}" for b in prod_data["benefits"])

    # ─────────────────────────────────────────────────────────────────────────
    # PROMPT
    # ─────────────────────────────────────────────────────────────────────────
    prompt = f"""You are an expert BFSI email copywriter at SuperBFSI Financial Services.
Write ONE hyper-personalised marketing email for this specific customer ONLY.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
CUSTOMER PROFILE
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Full Name          : {name}
Age                : {age} years
City               : {location} ({city_desc})
Monthly Income     : ₹{income:,}
Engagement Level   : {engagement}
Past Products      : {history_text}
Days Since Last Contact : {days_inactive}
Life Stage         : {stage_info["stage"]}
  - Context  : {stage_info["context"]}
  - Pain     : {stage_info["pain"]}
  - Aspires  : {stage_info["aspire"]}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ML PREDICTIONS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Recommended Product : {product}
Email Tone          : {tone}
Best Send Time      : {send_time}
Conversion Score    : {score:.2f}/1.0

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
PRODUCT TO RECOMMEND: {product}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Hook     : {prod_data["hook"]}
Benefits :
{benefits_str}
Urgency  : {prod_data["urgency"]}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
TONE INSTRUCTIONS ({tone})
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
{tone_guide}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
PRIORITY & STRATEGY NOTE
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
{priority_note}
Income framing: {income_note}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
WRITING RULES (follow strictly)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
1. Start the email body (NOT subject) with exactly: "{greeting}, {first_name}!"
2. Reference {location} naturally in the first 2 lines
3. Connect their life stage ("{stage_info["stage"]}") to why {product} is relevant NOW
4. If they have past products (not "no previous products"), mention the loyalty bond
5. Include exactly ONE specific number from the product benefits (e.g. "10.5% p.a.")
6. CTA must be ONE clear action: "{prod_data["cta"]}"
7. Sign off as: "Warm regards, Priya Sharma | Relationship Manager, SuperBFSI"
8. Email body: 120–160 words maximum
9. NO spam trigger words: free, guaranteed, no risk, act now, click here
10. Make it feel like this email was written ONLY for {first_name}, not a template

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
OUTPUT FORMAT (exact)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Subject: <compelling personal subject line — mention their name or city>

<email body — 120 to 160 words>
"""

    raw = query_ollama(prompt, stage="personalisation")

    # ── Parse subject and body ────────────────────────────────────────────────
    subject = f"A special {product} offer for you, {first_name}"
    body    = raw.strip()
    lines   = raw.strip().split("\n")

    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.lower().startswith("subject:"):
            subject = stripped.split(":", 1)[1].strip()
            body    = "\n".join(lines[i + 1:]).strip()
            break

    result = {
        "subject":          subject,
        "body":             body,
        "tone":             tone,
        "product":          product,
        "send_time":        send_time,
        "conversion_score": score,
        "cta_url":          prod_data["url"],
    }

    # ── Rubric eval: does this email actually follow the contract the prompt
    # asked for? Logged regardless of demo/live mode so the Eval &
    # Observability dashboard reflects every generation, not just real ones.
    try:
        eval_result = score_email(customer, prediction, result)
        log_score(eval_result)
    except Exception:
        # Eval logging must never be able to break email generation itself.
        pass

    return result
