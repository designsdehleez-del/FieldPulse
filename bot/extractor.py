"""
Stage 1 AI Extractor for FieldPulse.

Parses raw Telegram field updates into structured JSON using Gemini.
"""

import json
import os
from google import genai
from google.genai import types

EXTRACTION_PROMPT = """
You are a structured data extractor for an NGO field reporting system.
Extract the following fields from the field worker's message.
If a field is not mentioned, set it to null (or empty string for blockers).

Allowed stakeholder_role values:
- Teacher (Grade 1-2)
- Teacher (Grade 3-4)
- Teacher (Grade 5-7)
- Teacher (Grade 8-12)
- English Language Teacher (Grade 8-12)
- Warden (Superintendent)
- Other

Allowed activity_type values:
- Classroom Observation
- Teacher Coaching
- English Language Workshop
- Hostel / Warden Review
- TLM Distribution
- Assessment & Baseline
- Other

Return ONLY valid JSON with these keys:
{
  "school_name": string or null,
  "stakeholder_role": string,
  "activity_type": string,
  "beneficiaries_count": integer or null,
  "highlights": string,
  "blockers": string
}
"""


def extract_update(raw_text: str) -> dict:
    """Extract structured fields from a raw Telegram message using Gemini."""
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY environment variable is not set.")

    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=f"{EXTRACTION_PROMPT}\n\nField Worker Message:\n{raw_text}",
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.1,
        ),
    )
    return json.loads(response.text)
