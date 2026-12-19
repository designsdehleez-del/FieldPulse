"""
Restricted-access Telegram Bot for FieldPulse.

- Allowlists users by telegram_user_id (staff_id in master_hierarchy.json).
- Accepts text updates and photos (no voice notes).
- Runs Stage 1 AI Extraction and appends verified rows to data/field_updates.json.
"""

import csv
import json
import os
import uuid
from datetime import datetime
from pathlib import Path

import truststore
truststore.inject_into_ssl()

from dotenv import load_dotenv
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, MessageHandler, filters

from drive_uploader import upload_photo_bytes
from extractor import extract_update

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"


def load_hierarchy() -> dict:
    with open(DATA_DIR / "master_hierarchy.json", "r", encoding="utf-8") as f:
        return json.load(f)


def get_authorized_member(user) -> dict | None:
    hierarchy = load_hierarchy()
    tg_id = f"TG_{user.id}"
    username = (user.username or "").lstrip("@").lower()
    for member in hierarchy.get("team_members", []):
        if member["staff_id"] in (str(user.id), tg_id):
            return member
        if username and member.get("telegram_username", "").lstrip("@").lower() == username:
            return member
    return None


def append_update(row: dict) -> None:
    json_path = DATA_DIR / "field_updates.json"
    updates = []
    if json_path.exists():
        with open(json_path, "r", encoding="utf-8") as f:
            updates = json.load(f)
    updates.append(row)
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(updates, f, indent=2)

    csv_path = DATA_DIR / "field_updates.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(row.keys()))
        writer.writeheader()
        writer.writerows(updates)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    member = get_authorized_member(update.effective_user)
    if not member:
        await update.message.reply_text("Access denied. Your Telegram ID is not registered in FieldPulse.")
        return
    await update.message.reply_text(
        f"Welcome {member['staff_name']}! Send your daily field update as text (with an optional photo)."
    )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    member = get_authorized_member(update.effective_user)
    if not member:
        await update.message.reply_text("Access denied. Contact your Programme Manager to register your Telegram ID.")
        return

    raw_text = update.message.caption or update.message.text or ""
    if not raw_text.strip():
        await update.message.reply_text("Please include a short text description of your visit.")
        return

    extracted = extract_update(raw_text)
    if not extracted.get("school_name"):
        await update.message.reply_text("Got your update, but which school did you visit? Please reply with the school name.")
        return

    photo_urls = ""
    if update.message.photo:
        photo_file = await update.message.photo[-1].get_file()
        image_bytes = bytes(await photo_file.download_as_bytearray())
        filename = f"tg_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg"
        try:
            photo_urls = upload_photo_bytes(image_bytes, filename, member["staff_name"])
        except Exception as e:
            print(f"[Drive Upload Fallback] {e}")
            photo_urls = f"{member['drive_folder_url']}/{filename}"

    now = datetime.now()
    row = {
        "update_id": str(uuid.uuid4()),
        "timestamp": now.isoformat(),
        "visit_date": now.strftime("%Y-%m-%d"),
        "staff_id": member["staff_id"],
        "staff_name": member["staff_name"],
        "state": member["state"],
        "division": member["assigned_division"],
        "project_office": member["assigned_project_office"],
        "school_id": "LIVE",
        "school_name": extracted["school_name"],
        "stakeholder_role": extracted.get("stakeholder_role", "Other"),
        "activity_type": extracted.get("activity_type", "Other"),
        "beneficiaries_count": extracted.get("beneficiaries_count") or 0,
        "highlights": extracted.get("highlights", raw_text),
        "blockers": extracted.get("blockers", ""),
        "photo_urls": photo_urls,
        "raw_message": raw_text,
    }
    append_update(row)
    await update.message.reply_text(
        f"Logged! School: {row['school_name']} | Role: {row['stakeholder_role']} | Beneficiaries: {row['beneficiaries_count']}"
    )


def main() -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN environment variable is not set.")
    app = ApplicationBuilder().token(token).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT | filters.PHOTO, handle_message))
    print("FieldPulse Telegram Bot is running...")
    app.run_polling()


if __name__ == "__main__":
    main()
