"""
Full-scale dummy data generator for FieldPulse.

Generates:
1. data/master_hierarchy.json:
   - 1 State -> 3 Divisions -> 10 Project Offices -> 100 Schools
   - Stakeholder roles (Grade 1-2, 3-4, 5-7, 8-12 Teachers, English 8-12 Teachers, Wardens/Superintendents)
   - 25 Field Team Members assigned to Project Offices
2. data/field_updates.csv & data/field_updates.json:
   - ~600 realistic field updates over 4 weeks
"""

import csv
import json
import random
import uuid
from datetime import datetime, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

STAKEHOLDER_ROLES = [
    "Teacher (Grade 1-2)",
    "Teacher (Grade 3-4)",
    "Teacher (Grade 5-7)",
    "Teacher (Grade 8-12)",
    "English Language Teacher (Grade 8-12)",
    "Warden (Superintendent)",
]

ACTIVITY_TYPES = [
    "Classroom Observation",
    "Teacher Coaching",
    "English Language Workshop",
    "Hostel / Warden Review",
    "TLM Distribution",
    "Assessment & Baseline",
]

HIGHLIGHTS_TEMPLATES = [
    "Conducted {activity} with {role}; {count} participants engaged actively.",
    "Observed {role} using new lesson plan; student participation was high ({count} present).",
    "Met {role} to review weekly progress and attendance registers ({count} students).",
    "Facilitated {activity} focusing on foundational literacy with {role}.",
    "Reviewed hostel & study hours with {role}; {count} students attended evening remedial.",
]

BLOCKERS_POOL = [
    "",
    "",
    "",
    "Shortage of English workbooks for Grade 8-12.",
    "Teacher absent due to training; session rescheduled.",
    "Power/internet disruption during digital module.",
    "Need additional TLM kits before next week.",
    "Hostel water supply issue reported to Warden (Superintendent).",
]


def build_master_hierarchy(seed: int = 42) -> dict:
    rng = random.Random(seed)
    state_name = "State-1"
    divisions = ["North Division", "Central Division", "South Division"]

    # Distribute 10 project offices across 3 divisions (4, 3, 3)
    po_distribution = [4, 3, 3]
    project_offices = []
    schools = []
    team_members = []

    po_counter = 1
    school_counter = 1
    staff_counter = 1

    for div_idx, div_name in enumerate(divisions):
        num_pos = po_distribution[div_idx]
        for _ in range(num_pos):
            po_name = f"PO-{po_counter:02d} ({div_name.split()[0]})"
            project_offices.append({
                "project_office_id": f"PO_{po_counter:02d}",
                "project_office_name": po_name,
                "division": div_name,
                "state": state_name,
            })

            # 10 schools per project office = 100 schools total
            for _ in range(10):
                school_id = f"SCH_{school_counter:03d}"
                school_name = f"Govt School {school_counter:03d}"
                schools.append({
                    "school_id": school_id,
                    "school_name": school_name,
                    "project_office": po_name,
                    "division": div_name,
                    "state": state_name,
                    "has_hostel": rng.choice([True, False]),
                })
                school_counter += 1

            # 2-3 field team members per project office (~25 total)
            num_staff = 3 if po_counter <= 5 else 2
            for _ in range(num_staff):
                staff_name = f"Field_Member_{staff_counter:02d}"
                team_members.append({
                    "staff_id": f"TG_{100000 + staff_counter}",
                    "staff_name": staff_name,
                    "assigned_project_office": po_name,
                    "assigned_division": div_name,
                    "state": state_name,
                    "drive_folder_url": f"https://drive.google.com/drive/folders/mock_{staff_name.lower()}",
                })
                staff_counter += 1

            po_counter += 1

    return {
        "state": state_name,
        "divisions": divisions,
        "project_offices": project_offices,
        "schools": schools,
        "stakeholder_roles": STAKEHOLDER_ROLES,
        "team_members": team_members,
    }


def generate_updates(hierarchy: dict, num_days: int = 28, seed: int = 42) -> list[dict]:
    rng = random.Random(seed)
    end_date = datetime(2026, 12, 18)
    start_date = end_date - timedelta(days=num_days - 1)

    schools_by_po = {}
    for s in hierarchy["schools"]:
        schools_by_po.setdefault(s["project_office"], []).append(s)

    updates = []
    for day_offset in range(num_days):
        visit_date = start_date + timedelta(days=day_offset)
        # Skip Sundays
        if visit_date.weekday() == 6:
            continue

        for member in hierarchy["team_members"]:
            # ~85% chance a member submits an update on a working day
            if rng.random() > 0.85:
                continue

            po_schools = schools_by_po[member["assigned_project_office"]]
            school = rng.choice(po_schools)
            role = rng.choice(hierarchy["stakeholder_roles"])
            activity = rng.choice(ACTIVITY_TYPES)
            count = rng.randint(15, 65)
            highlight = rng.choice(HIGHLIGHTS_TEMPLATES).format(
                activity=activity, role=role, count=count
            )
            blocker = rng.choice(BLOCKERS_POOL)
            has_photo = rng.random() < 0.65
            photo_urls = (
                [f"{member['drive_folder_url']}/img_{visit_date.strftime('%Y%m%d')}_{rng.randint(100,999)}.jpg"]
                if has_photo
                else []
            )

            updates.append({
                "update_id": str(uuid.UUID(int=rng.getrandbits(128))),
                "timestamp": (visit_date + timedelta(hours=rng.randint(14, 19), minutes=rng.randint(0, 59))).isoformat(),
                "visit_date": visit_date.strftime("%Y-%m-%d"),
                "staff_id": member["staff_id"],
                "staff_name": member["staff_name"],
                "state": member["state"],
                "division": member["assigned_division"],
                "project_office": member["assigned_project_office"],
                "school_id": school["school_id"],
                "school_name": school["school_name"],
                "stakeholder_role": role,
                "activity_type": activity,
                "beneficiaries_count": count,
                "highlights": highlight,
                "blockers": blocker,
                "photo_urls": ";".join(photo_urls),
                "raw_message": f"Visited {school['school_name']} ({member['assigned_project_office']}). {highlight} {blocker}".strip(),
            })

    return updates


def save_data(hierarchy: dict, updates: list[dict]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    with open(DATA_DIR / "master_hierarchy.json", "w", encoding="utf-8") as f:
        json.dump(hierarchy, f, indent=2)

    with open(DATA_DIR / "field_updates.json", "w", encoding="utf-8") as f:
        json.dump(updates, f, indent=2)

    if updates:
        fieldnames = list(updates[0].keys())
        with open(DATA_DIR / "field_updates.csv", "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(updates)


if __name__ == "__main__":
    hierarchy = build_master_hierarchy()
    updates = generate_updates(hierarchy)
    save_data(hierarchy, updates)
    print(
        f"Generated {len(hierarchy['divisions'])} divisions, "
        f"{len(hierarchy['project_offices'])} project offices, "
        f"{len(hierarchy['schools'])} schools, "
        f"{len(hierarchy['team_members'])} team members, "
        f"and {len(updates)} field updates."
    )
