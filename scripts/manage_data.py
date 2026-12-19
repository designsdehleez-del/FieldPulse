"""
Data management utility for FieldPulse.

Supports:
- reset: Clears all field updates and resets to either an empty state or fresh dummy data.
- upload: Validates and loads a custom master_hierarchy.json (State -> Divisions -> Project Offices -> Schools).
"""

import argparse
import json
import sys
from pathlib import Path

from generate_dummy_data import DATA_DIR, build_master_hierarchy, generate_updates, save_data

REQUIRED_HIERARCHY_KEYS = {"state", "divisions", "project_offices", "schools", "stakeholder_roles", "team_members"}


def reset_data(with_dummy: bool = False) -> None:
    """Reset data to either empty updates or freshly generated dummy data."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if with_dummy:
        hierarchy = build_master_hierarchy()
        updates = generate_updates(hierarchy)
        save_data(hierarchy, updates)
        print(f"[RESET] Regenerated dummy data: {len(hierarchy['schools'])} schools, {len(updates)} updates.")
    else:
        for filename in ("field_updates.json", "field_updates.csv"):
            path = DATA_DIR / filename
            if path.exists():
                path.unlink()
        print("[RESET] Cleared all field updates. Master hierarchy preserved.")


def upload_hierarchy(source_path: Path) -> None:
    """Validate and upload a custom master_hierarchy.json file."""
    if not source_path.exists():
        print(f"[ERROR] File not found: {source_path}", file=sys.stderr)
        sys.exit(1)

    with open(source_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    missing = REQUIRED_HIERARCHY_KEYS - set(data.keys())
    if missing:
        print(f"[ERROR] Invalid hierarchy JSON. Missing keys: {sorted(missing)}", file=sys.stderr)
        sys.exit(1)

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    dest = DATA_DIR / "master_hierarchy.json"
    with open(dest, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

    print(
        f"[UPLOAD] Loaded hierarchy for {data['state']}: "
        f"{len(data['divisions'])} divisions, "
        f"{len(data['project_offices'])} project offices, "
        f"{len(data['schools'])} schools, "
        f"{len(data['team_members'])} team members."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage FieldPulse master hierarchy and field updates.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    reset_parser = subparsers.add_parser("reset", help="Reset field updates (optionally regenerate dummy data).")
    reset_parser.add_argument("--dummy", action="store_true", help="Regenerate full-scale dummy data.")

    upload_parser = subparsers.add_parser("upload", help="Upload a custom master_hierarchy.json file.")
    upload_parser.add_argument("file", type=Path, help="Path to custom master_hierarchy.json")

    args = parser.parse_args()
    if args.command == "reset":
        reset_data(with_dummy=args.dummy)
    elif args.command == "upload":
        upload_hierarchy(args.file)


if __name__ == "__main__":
    main()
