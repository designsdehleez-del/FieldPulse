"""
Google Drive photo uploader for FieldPulse.

Uploads Telegram photos into a per-member subfolder under GOOGLE_DRIVE_ROOT_FOLDER_ID
using a Google Cloud Service Account (credentials.json).
"""

import base64
import io
import json
import os
import urllib.request
from pathlib import Path

SCOPES = ["https://www.googleapis.com/auth/drive.file"]
BASE_DIR = Path(__file__).resolve().parent.parent
CREDENTIALS_PATH = BASE_DIR / "credentials.json"


def _get_drive_service():
    from google.oauth2 import service_account
    from googleapiclient.discovery import build

    if not CREDENTIALS_PATH.exists():
        raise FileNotFoundError(f"Missing {CREDENTIALS_PATH}. Place your Service Account JSON there.")
    creds = service_account.Credentials.from_service_account_file(str(CREDENTIALS_PATH), scopes=SCOPES)
    return build("drive", "v3", credentials=creds)


def _get_or_create_member_folder(service, root_folder_id: str, member_name: str) -> str:
    query = (
        f"name = '{member_name}' and '{root_folder_id}' in parents "
        "and mimeType = 'application/vnd.google-apps.folder' and trashed = false"
    )
    results = service.files().list(q=query, fields="files(id, name)").execute()
    files = results.get("files", [])
    if files:
        return files[0]["id"]

    metadata = {
        "name": member_name,
        "mimeType": "application/vnd.google-apps.folder",
        "parents": [root_folder_id],
    }
    folder = service.files().create(body=metadata, fields="id").execute()
    return folder["id"]


def upload_photo_bytes(image_bytes: bytes, filename: str, member_name: str) -> str:
    """Upload photo bytes to the member's Google Drive folder and return its webViewLink."""
    apps_script_url = os.environ.get("GOOGLE_APPS_SCRIPT_URL")
    if apps_script_url:
        payload = json.dumps({
            "member_name": member_name,
            "filename": filename,
            "image_base64": base64.b64encode(image_bytes).decode("utf-8"),
        }).encode("utf-8")
        req = urllib.request.Request(
            apps_script_url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read().decode("utf-8"))
            if "url" in result:
                return result["url"]
            raise RuntimeError(result.get("error", "Apps Script upload failed"))

    from googleapiclient.http import MediaIoBaseUpload

    root_folder_id = os.environ.get("GOOGLE_DRIVE_ROOT_FOLDER_ID")
    if not root_folder_id:
        raise RuntimeError("GOOGLE_DRIVE_ROOT_FOLDER_ID is not set in .env")

    service = _get_drive_service()
    folder_id = _get_or_create_member_folder(service, root_folder_id, member_name)

    media = MediaIoBaseUpload(io.BytesIO(image_bytes), mimetype="image/jpeg", resumable=True)
    file_metadata = {"name": filename, "parents": [folder_id]}
    uploaded = service.files().create(body=file_metadata, media_body=media, fields="id, webViewLink").execute()
    return uploaded.get("webViewLink", f"https://drive.google.com/file/d/{uploaded['id']}/view")
