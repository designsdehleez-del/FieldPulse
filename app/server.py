"""
Lightweight local Admin Web Dashboard server for FieldPulse.
Zero external dependencies — uses Python standard library.
"""

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR / "scripts"))

from generate_report import compute_metrics, filter_updates, load_data, render_markdown_report
from manage_data import REQUIRED_HIERARCHY_KEYS, reset_data

APP_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"


class FieldPulseHandler(BaseHTTPRequestHandler):
    def _send_json(self, status: int, payload: dict | list) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _get_route(self, parsed) -> str:
        qs = parse_qs(parsed.query)
        if "route" in qs and qs["route"][0]:
            return qs["route"][0]
        return parsed.path

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        route = self._get_route(parsed)
        if route in ("/", "/api/index"):
            html = (APP_DIR / "landing.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            return

        if route == "/dashboard":
            html = (APP_DIR / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            return

        if route == "/logo.jpg":
            img = (APP_DIR / "logo.jpg").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Content-Length", str(len(img)))
            self.end_headers()
            self.wfile.write(img)
            return

        if route == "/converter":
            html = (APP_DIR / "converter.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            return

        if route == "/api/data":
            hierarchy, updates = load_data()
            self._send_json(200, {"hierarchy": hierarchy, "updates": updates})
            return

        if route == "/api/submissions":
            qs = parse_qs(parsed.query)
            target_date = qs.get("date", [""])[0]
            hierarchy, updates = load_data()
            if not target_date and updates:
                target_date = max(u["visit_date"] for u in updates)

            submitted_ids = {u["staff_id"] for u in updates if u["visit_date"] == target_date}
            submitted = [m for m in hierarchy["team_members"] if m["staff_id"] in submitted_ids]
            missed = [m for m in hierarchy["team_members"] if m["staff_id"] not in submitted_ids]
            self._send_json(200, {
                "date": target_date,
                "total_staff": len(hierarchy["team_members"]),
                "submitted_count": len(submitted),
                "missed_count": len(missed),
                "submitted": submitted,
                "missed": missed,
            })
            return

        if route == "/api/report":
            qs = parse_qs(parsed.query)
            start = qs.get("start", [""])[0]
            end = qs.get("end", [""])[0]
            staff = qs.get("staff", [""])[0] or None

            hierarchy, updates = load_data()
            if not start or not end:
                dates = sorted(u["visit_date"] for u in updates) if updates else ["2026-12-01"]
                start = start or dates[0]
                end = end or dates[-1]

            filtered = filter_updates(updates, start, end, staff_name=staff)
            metrics = compute_metrics(hierarchy, filtered)
            markdown = render_markdown_report(metrics, filtered, start, end, staff_name=staff)
            self._send_json(200, {"metrics": metrics, "markdown": markdown, "start": start, "end": end})
            return

        self._send_json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        route = self._get_route(parsed)
        if route == "/api/reset":
            qs = parse_qs(parsed.query)
            with_dummy = qs.get("dummy", ["false"])[0].lower() == "true"
            reset_data(with_dummy=with_dummy)
            self._send_json(200, {"status": "ok", "with_dummy": with_dummy})
            return

        if route == "/api/convert":
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            text = body.get("text", "").strip()
            report_type = body.get("report_type", "Daily")
            staff_name = body.get("staff_name", "Field Team Member")

            api_key = os.environ.get("GEMINI_API_KEY")
            fallback_reason = "GEMINI_API_KEY not set" if not api_key else ""
            if api_key and text:
                try:
                    from google import genai
                    client = genai.Client(api_key=api_key)
                    prompt = f"""
You are an NGO programme reporting assistant. Convert the following raw field update (which may be in Marathi, Hindi, Hinglish, or English) into a clean, accurate, professional {report_type} Field Report in English.
Do NOT invent any numbers or facts not present in the message. Preserve specific programme/activity names (e.g., TaRL, FLN, Catch Up Course, English Corner, Midline Assessment).

Return ONLY clean HTML (no markdown, no ```html fences) using <h1>, <h2>, <p>, <ul>, <li>, <strong> tags with these exact sections:
1. Header: {report_type} Field Report (include Date, Team Member, Project Office, School, Visit Time if mentioned)
2. <h2>1. Programme Objective</h2>
3. <h2>2. Stakeholders Met</h2>
4. <h2>3. What Was Done (Activities & Discussions)</h2>
5. <h2>4. Key Outcomes &amp; Participation</h2>
6. <h2>5. Next Steps / Follow-up</h2>

Team Member (if not in text): {staff_name}
Raw Field Update:
{text}
"""
                    resp = client.models.generate_content(model="gemini-3.5-flash-lite", contents=prompt)
                    html = resp.text.strip().removeprefix("```html").removesuffix("```").strip()
                    self._send_json(200, {"html": html})
                    return
                except Exception as e:
                    fallback_reason = str(e)
                    print(f"[Converter Gemini Fallback] {e}")

            html = (
                f"<h1>{report_type} Field Report: {staff_name}</h1>"
                f"<p style='color:#dc2626;font-size:12px;'>AI Fallback Reason: {fallback_reason}</p>"
                f"<p><strong>Scope:</strong> {report_type} Update</p>"
                f"<h2>1. Programme Objective</h2>"
                f"<p>Strengthen foundational literacy, English language proficiency, and student support across government schools and hostels.</p>"
                f"<h2>2. What Was Done</h2>"
                f"<ul><li>{text}</li></ul>"
                f"<h2>3. Key Outcomes &amp; Next Steps</h2>"
                f"<ul><li>Follow up on any resource or training needs noted above.</li></ul>"
            )
            self._send_json(200, {"html": html})
            return

        if route == "/api/upload":
            length = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(length)
            try:
                data = json.loads(raw.decode("utf-8"))
            except json.JSONDecodeError:
                self._send_json(400, {"error": "Invalid JSON file"})
                return

            missing = REQUIRED_HIERARCHY_KEYS - set(data.keys())
            if missing:
                self._send_json(400, {"error": f"Missing required keys: {sorted(missing)}"})
                return

            DATA_DIR.mkdir(parents=True, exist_ok=True)
            with open(DATA_DIR / "master_hierarchy.json", "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            self._send_json(200, {"status": "ok", "schools": len(data["schools"])})
            return

        self._send_json(404, {"error": "Not found"})


def main() -> None:
    port = 8000
    server = HTTPServer(("127.0.0.1", port), FieldPulseHandler)
    print(f"FieldPulse Admin Dashboard running at http://127.0.0.1:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
