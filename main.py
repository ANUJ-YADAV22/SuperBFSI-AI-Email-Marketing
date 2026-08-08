"""
main.py  –  Stage 2 Campaign Pipeline
========================================
Accepts a JSON or CSV file path.
1. Loads & validates customer data
2. ML-based segmentation (KMeans) with rule-based fallback
3. Per-segment AI email generation (cached)
4. QA refinement
5. Personalised bulk send (parallel)
6. Summary report
"""

import argparse
import sys
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

from data_loader import load_customers, summarise_customers
from agents.segmentation_agent import segment_customers
from agents.email_agent import generate_email, qa_agent
from email_sender import send_email


# ─────────────────────────────────────────
# CACHE (1 LLM call per segment, not per user)
# ─────────────────────────────────────────
_cache = {}

def cached_generate(segment_name: str, sample_user: dict, user_count: int) -> str:
    key = f"{segment_name}"
    if key in _cache:
        print(f"⚡ Cache hit for segment: {segment_name}")
        return _cache[key]
    result = generate_email(segment_name, user_count, sample_user)
    _cache[key] = result
    return result


# ─────────────────────────────────────────
# PERSONALISATION
# ─────────────────────────────────────────
def personalise(email_body: str, user: dict) -> str:
    """Replace placeholders in the email template with user-specific data."""
    name = user.get("name", "Valued Customer")
    product = user.get("product_interest", "our products")
    location = user.get("location", "")

    email_body = email_body.replace("{{name}}", name)
    email_body = email_body.replace("{{product}}", product)
    email_body = email_body.replace("{{location}}", location)
    return email_body


# ─────────────────────────────────────────
# PROCESS ONE SEGMENT
# ─────────────────────────────────────────
def process_segment(segment_name: str, users: list) -> list[tuple]:
    print(f"\n🚀 Segment: [{segment_name}]  ({len(users)} customers)")

    sample_user = users[0] if users else {}
    raw_email = cached_generate(segment_name, sample_user, len(users))
    final_email = qa_agent(raw_email)

    results = []
    for user in users:
        try:
            personalised = personalise(final_email, user)
            subject = f"Exclusive offer for you – {user.get('product_interest', 'Special Deal')}"
            status = send_email(user["email"], subject, personalised)
            results.append({"email": user["email"], "segment": segment_name, "status": "sent"})
        except Exception as e:
            results.append({"email": user["email"], "segment": segment_name, "status": f"error: {e}"})

    sent = sum(1 for r in results if r["status"] == "sent")
    print(f"   ✅ {sent}/{len(users)} sent in [{segment_name}]")
    return results


# ─────────────────────────────────────────
# MAIN CAMPAIGN RUNNER
# ─────────────────────────────────────────
def run_campaign(filepath: str, use_ml: bool = True, max_workers: int = 3) -> dict:
    print("=" * 60)
    print("  🏦 AI EMAIL MARKETING CAMPAIGN  –  STAGE 2")
    print("=" * 60)
    print(f"  📂 Input file : {filepath}")
    print(f"  🤖 ML mode    : {'Enabled' if use_ml else 'Disabled (rules)'}")
    print()

    # Step 1: Load data
    customers = load_customers(filepath)
    if not customers:
        print("❌ No valid customers found. Aborting.")
        return {}

    summary = summarise_customers(customers)
    print("\n📊 Dataset Summary:")
    for k, v in summary.items():
        print(f"   {k}: {v}")

    # Step 2: Segment
    print("\n🔍 Segmenting customers...")
    segments = segment_customers(customers, use_ml=use_ml)
    print(f"\n📌 Segments identified: {list(segments.keys())}")

    # Step 3: Parallel email processing per segment
    print("\n📧 Generating & sending emails...")
    all_results = []

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(process_segment, seg_name, users): seg_name
            for seg_name, users in segments.items()
        }
        for future in as_completed(futures):
            seg = futures[future]
            try:
                all_results.extend(future.result())
            except Exception as e:
                print(f"❌ Segment '{seg}' failed: {e}")

    # Step 4: Final report
    sent_count = sum(1 for r in all_results if r["status"] == "sent")
    failed_count = len(all_results) - sent_count

    print("\n" + "=" * 60)
    print("  ✅ CAMPAIGN COMPLETE")
    print("=" * 60)
    print(f"  Total customers : {len(all_results)}")
    print(f"  Emails sent     : {sent_count}")
    print(f"  Failures        : {failed_count}")
    print(f"  Segments used   : {len(segments)}")
    print()

    # Save report
    report = {
        "timestamp": datetime.now().isoformat(),
        "input_file": filepath,
        "total_customers": len(all_results),
        "emails_sent": sent_count,
        "failures": failed_count,
        "segments": list(segments.keys()),
        "results": all_results,
    }
    report_path = f"campaign_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)
    print(f"  📄 Report saved : {report_path}")

    return report


# ─────────────────────────────────────────
# CLI
# ─────────────────────────────────────────
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AI Email Marketing – Stage 2 Bulk Campaign")
    parser.add_argument(
        "file",
        nargs="?",
        default="customers.csv",
        help="Path to customers JSON or CSV file (default: customers.csv)",
    )
    parser.add_argument(
        "--no-ml",
        action="store_true",
        help="Disable ML segmentation and use rule-based fallback",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=3,
        help="Number of parallel worker threads (default: 3)",
    )
    args = parser.parse_args()

    run_campaign(
        filepath=args.file,
        use_ml=not args.no_ml,
        max_workers=args.workers,
    )
