from utils.llm import query_ollama


def generate_email(segment_name: str, user_count: int, sample_user: dict = None) -> str:
    """
    Generate a marketing email for a specific ML-identified customer segment.
    Uses sample_user context for richer personalisation hints.
    """
    product_hint = sample_user.get("product_interest", "BFSI product") if sample_user else "BFSI product"
    income_hint = sample_user.get("income", 50000) if sample_user else 50000

    prompt = f"""
    You are an expert BFSI email marketing copywriter.

    Write a high-converting marketing email for this customer segment:

    Segment name    : {segment_name}
    Customers count : {user_count}
    Primary product : {product_hint}
    Avg. income     : ₹{income_hint:,}/month

    Personalisation placeholders to include:
      - {{{{name}}}}     → customer name
      - {{{{product}}}}  → their product of interest
      - {{{{location}}}} → their city

    Email structure:
    Subject: <compelling subject line>

    Body:
    <personalised greeting using {{{{name}}}}>
    <1 sentence empathy / pain point hook>
    <2-3 sentences about the solution / product benefits>
    <1 strong CTA with urgency>
    <professional sign-off>

    Keep it under 150 words. No spam words. Professional tone suited for BFSI.
    """
    return query_ollama(prompt, stage="segment_email")


def qa_agent(email_text: str) -> str:
    """QA pass: make the email more engaging and remove spam triggers."""
    prompt = f"""
    You are a BFSI email quality reviewer.

    Review and improve this email:
    - Remove spam trigger words (free, guaranteed, click now)
    - Improve clarity and flow
    - Keep the {{{{name}}}}, {{{{product}}}}, {{{{location}}}} placeholders intact
    - Keep it concise (under 150 words)
    - Ensure a clear CTA exists

    Email:
    {email_text}

    Return only the improved email, nothing else.
    """
    return query_ollama(prompt, stage="qa")
