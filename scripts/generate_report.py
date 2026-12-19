"""
Stage 2 Reporting Engine for FieldPulse.

Deterministically aggregates verified metrics from field_updates.json and
generates:
1. 1-Page Programme Update (for any custom date range)
2. Weekly Report (programme-wide or for an individual team member)
"""

import argparse
import json
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
REPORTS_DIR = BASE_DIR / "reports"


def load_data() -> tuple[dict, list[dict]]:
    with open(DATA_DIR / "master_hierarchy.json", "r", encoding="utf-8") as f:
        hierarchy = json.load(f)
    with open(DATA_DIR / "field_updates.json", "r", encoding="utf-8") as f:
        updates = json.load(f)
    return hierarchy, updates


def filter_updates(
    updates: list[dict],
    start_date: str,
    end_date: str,
    staff_name: str | None = None,
) -> list[dict]:
    filtered = [
        u for u in updates
        if start_date <= u["visit_date"] <= end_date
    ]
    if staff_name:
        filtered = [u for u in filtered if u["staff_name"].lower() == staff_name.lower()]
    return filtered


def compute_metrics(hierarchy: dict, updates: list[dict]) -> dict:
    total_schools = len(hierarchy["schools"])
    visited_schools = {u["school_id"] for u in updates}
    total_beneficiaries = sum(int(u.get("beneficiaries_count") or 0) for u in updates)
    photos_count = sum(1 for u in updates if u.get("photo_urls"))

    by_division = Counter(u["division"] for u in updates)
    by_po = Counter(u["project_office"] for u in updates)
    by_role = Counter(u["stakeholder_role"] for u in updates)
    by_activity = Counter(u["activity_type"] for u in updates)
    blockers = Counter(u["blockers"] for u in updates if u.get("blockers"))

    return {
        "total_visits": len(updates),
        "unique_schools_visited": len(visited_schools),
        "total_schools": total_schools,
        "school_coverage_pct": round((len(visited_schools) / total_schools) * 100, 1) if total_schools else 0.0,
        "total_beneficiaries": total_beneficiaries,
        "photos_uploaded": photos_count,
        "by_division": dict(by_division.most_common()),
        "by_project_office": dict(by_po.most_common()),
        "by_stakeholder_role": dict(by_role.most_common()),
        "by_activity": dict(by_activity.most_common()),
        "top_blockers": blockers.most_common(5),
    }


def render_markdown_report(
    metrics: dict,
    updates: list[dict],
    start_date: str,
    end_date: str,
    staff_name: str | None = None,
) -> str:
    title = (
        f"# Weekly Field Report: {staff_name}"
        if staff_name
        else "# 1-Page Programme Update"
    )
    scope_label = f"Field Member: {staff_name}" if staff_name else "Programme-Wide (All Divisions & Project Offices)"

    lines = [
        title,
        f"**Reporting Period:** {start_date} to {end_date} | **Scope:** {scope_label}  ",
        f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
        "## 1. Programme Objective",
        "Strengthen foundational literacy, English language proficiency (Grades 8–12), and student support across government schools and hostels through regular teacher coaching, classroom observation, and warden coordination.",
        "",
        "## 2. Executive Summary & Reach (Verified)",
        f"- **Total Field Visits Conducted:** {metrics['total_visits']}",
        f"- **School Coverage:** {metrics['unique_schools_visited']} / {metrics['total_schools']} schools ({metrics['school_coverage_pct']}%)",
        f"- **Total Beneficiaries Reached:** {metrics['total_beneficiaries']:,} students & teachers",
        f"- **Photo Evidence Logged (Google Drive):** {metrics['photos_uploaded']} updates with photos",
        "",
        "## 3. What Was Done (Activities & Stakeholder Engagement)",
        "### By Activity Type",
    ]
    for act, count in metrics["by_activity"].items():
        lines.append(f"- **{act}:** {count} sessions")

    lines.append("")
    lines.append("### By Stakeholder Role")
    for role, count in metrics["by_stakeholder_role"].items():
        lines.append(f"- **{role}:** {count} interactions")

    lines.append("")
    lines.append("### By Division")
    for div, count in metrics["by_division"].items():
        lines.append(f"- **{div}:** {count} visits")

    lines.extend([
        "",
        "## 4. Key Outcomes & Field Highlights",
    ])
    for u in updates[:5]:
        lines.append(f"- **{u['visit_date']} | {u['school_name']} ({u['project_office']}):** {u['highlights']}")

    lines.extend([
        "",
        "## 5. Challenges, Blockers & Action Items",
    ])
    if metrics["top_blockers"]:
        for blocker, count in metrics["top_blockers"]:
            lines.append(f"- {blocker} *({count} reports)*")
    else:
        lines.append("- No blockers reported in this period.")

    lines.extend([
        "",
        "## 6. Recommended Next Steps",
        "- Follow up with Project Offices on the top reported blockers above.",
        "- Prioritize visits to any uncovered schools in the next reporting cycle.",
    ])

    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate FieldPulse programme or weekly reports.")
    parser.add_argument("--start", help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end", help="End date (YYYY-MM-DD)")
    parser.add_argument("--days", type=int, default=14, help="Lookback days if --start/--end omitted (default: 14)")
    parser.add_argument("--staff", help="Optional staff_name for an individual weekly report")
    args = parser.parse_args()

    hierarchy, updates = load_data()
    if not updates:
        print("No field updates found. Run generate_dummy_data.py first.")
        return

    all_dates = sorted(u["visit_date"] for u in updates)
    end_date = args.end or all_dates[-1]
    if args.start:
        start_date = args.start
    else:
        end_dt = datetime.strptime(end_date, "%Y-%m-%d")
        start_date = (end_dt - timedelta(days=args.days - 1)).strftime("%Y-%m-%d")

    filtered = filter_updates(updates, start_date, end_date, staff_name=args.staff)
    metrics = compute_metrics(hierarchy, filtered)
    report_md = render_markdown_report(metrics, filtered, start_date, end_date, staff_name=args.staff)

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    slug = f"weekly_{args.staff.lower()}" if args.staff else f"programme_update_{start_date}_to_{end_date}"
    out_path = REPORTS_DIR / f"{slug}.md"
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(report_md)

    print(f"Report saved to {out_path}\n")
    print(report_md)


if __name__ == "__main__":
    main()
