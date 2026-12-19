# Product Requirements Document (PRD): FieldPulse — Telegram-to-Report NGO Field Reporting Tool

## 1. Overview & Problem Statement
Field teams operating across large geographies (e.g., **100 schools, 10 blocks, 3 districts**) excel at on-ground execution, not formal report writing. Currently, daily updates are shared informally via chat, making it difficult to roll up accurate data at the school, block, and district levels.

**Goal:** Build an AI-powered, restricted-access reporting tool connected to **Telegram** that:
1. Captures daily text updates and photos from field staff.
2. Stores photos in per-member **Google Drive** folders.
3. Collates structured data into a central **Spreadsheet / Database**.
4. Generates **hallucination-free** 1-page programme updates (for any custom date range) and **weekly reports** (programme-wide and per-team-member).
5. Includes a **full-scale dummy data generator** (100 schools, 10 blocks, 3 districts) to test aggregation, reporting, and performance before field rollout.

---

## 2. Scope & Key Decisions
* **Messaging Channel:** Telegram Bot (no WhatsApp).
* **Supported Inputs:** Text messages and photographs only. *(Voice notes are explicitly excluded to keep the system simple and reliable.)*
* **Photo Storage:** Google Drive — 1 dedicated folder per team member, with shareable/restricted links saved alongside each update row.
* **Hallucination Prevention:** Strict **2-stage pipeline**:
  * **Stage 1 (Extraction):** AI converts unstructured text into structured JSON fields. Missing required fields trigger a quick bot follow-up.
  * **Stage 2 (Reporting):** Deterministic code computes all counts and aggregations; AI only drafts narrative summaries from those verified numbers and records.
* **Access Control:** Restricted access only (allowlisted Telegram user IDs, role-based access to reports, restricted Google Sheet & Drive permissions).

---

## 3. User Roles
1. **Field Team Member:** Sends daily text updates and photos to the Telegram bot; can request their own weekly report.
2. **Block / District Coordinator:** Views collated data for their jurisdiction; generates block/district-level summaries.
3. **Programme Manager / Admin:** Manages user allowlist and master hierarchy (districts/blocks/schools); generates 1-page programme updates for any date range.

---

## 4. Functional Requirements

### 4.1 Telegram Bot Ingestion
* **Authentication:** Only allowlisted `telegram_user_id`s can interact with the bot. Unauthorized users receive a polite denial message.
* **Text Updates:** Staff send natural-language updates (e.g., *"Visited GPS Rampur today, conducted reading camp for 35 students. Need more workbooks."*).
* **Photo Handling:** Staff send photos (with or without captions). The bot downloads the image and uploads it to that team member's dedicated Google Drive folder (`/FieldPulse_Photos/<Member_Name>/`), then attaches the Drive URL to the update record.
* **Clarification Loop:** If critical metadata (e.g., `school_name`) is missing and cannot be inferred from the sender's profile, the bot replies asking for the missing detail before finalizing the row.

### 4.2 Two-Stage AI Pipeline
* **Stage 1 — Structured Extraction:**
  * Input: Raw Telegram message + sender metadata (name, assigned block/district).
  * Output: Strict JSON matching the data schema (Section 5).
  * Storage: Appended as a row in the central Google Sheet / Database.
* **Stage 2 — Deterministic Aggregation + Narrative Generation:**
  * **Metrics Engine (Code):** Queries the structured rows for the selected date range and calculates exact counts (total visits, unique schools covered, block/district coverage %, total beneficiaries, blocker counts).
  * **Narrative Engine (AI):** Receives *only* the verified metrics and structured highlights/blockers to draft:
    1. **1-Page Programme Update** (custom start & end date).
    2. **Weekly Report** (programme-wide or filtered by individual team member).

### 4.3 Access Control & Security
* Telegram bot checks `user_id` against an `authorized_users` table/sheet.
* Google Drive folders and the central Google Sheet are shared only with authorized team/management accounts (service account for bot writes).
* No public links for sensitive field photos.

---

## 5. Data Schema (Collated Spreadsheet / DB)

| Column | Type | Description |
| :--- | :--- | :--- |
| `update_id` | String (UUID) | Unique ID for the update |
| `timestamp` | ISO-8601 | Date & time of submission |
| `visit_date` | Date (YYYY-MM-DD) | Date of the field visit |
| `staff_id` | String | Telegram User ID |
| `staff_name` | String | Name of the field member |
| `district` | String | District name (1 of 3) |
| `block` | String | Block name (1 of 10) |
| `school` | String | School name (1 of 100) |
| `activity_type` | Enum/String | e.g., `Classroom Session`, `Teacher Training`, `Community Visit`, `Assessment`, `Other` |
| `beneficiaries_count` | Integer | Number of students/teachers reached (nullable) |
| `highlights` | Text | Key outcomes / what was done |
| `blockers` | Text | Issues, shortages, or escalations |
| `photo_urls` | List[URL] | Google Drive links to uploaded photos |
| `raw_message` | Text | Original Telegram text for auditability |

---

## 6. Full-Scale Dummy Data & Testing Plan
Before connecting live field staff, we will generate a realistic synthetic dataset simulating **4 weeks of operations** across:
* **3 Districts**, **10 Blocks**, **100 Schools**
* **~20–30 Field Team Members**
* **~500–800 daily updates** with varied text styles, occasional missing fields, realistic attendance numbers, blockers, and mock photo links.

**Test Scenarios:**
1. **Extraction Accuracy:** Verify Stage 1 correctly parses messy text into structured rows.
2. **Scale & Aggregation:** Verify Stage 2 computes exact school/block/district coverage across 100 schools without miscounting.
3. **Report Quality:** Generate a 1-page programme update (e.g., 14-day range) and individual weekly reports, verifying zero hallucinated numbers.

---

## 7. Proposed Tech Stack (Lightweight & Practical)
* **Backend / Bot:** Python (`python-telegram-bot` or `aiogram`)
* **LLM:** Gemini API (structured JSON output for Stage 1; controlled narrative for Stage 2)
* **Storage:** Google Sheets API (or SQLite/Postgres + Sheets sync) + Google Drive API (per-member photo folders)
* **Report Output:** Markdown / PDF / Google Doc export

---

## 8. Milestones
1. **M1:** Finalize PRD & Master Hierarchy (3 districts, 10 blocks, 100 schools).
2. **M2:** Build Dummy Data Generator & test Stage 2 Reporting Engine at full scale.
3. **M3:** Build Stage 1 Extraction Pipeline + Google Sheets & Google Drive integration.
4. **M4:** Connect Telegram Bot + Access Control + Clarification Loop.
5. **M5:** End-to-end testing & pilot with a small group of field staff.
