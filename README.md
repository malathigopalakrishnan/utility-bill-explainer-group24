# Group 24: Intelligent Utility Bill Explainer

**Course:** Conversational AI (`S1-26_AIMLCZG521`) — Assignment 1 (Phase I: Core Implementation)  
**Project Choice:** Appendix A, #24 — *Utility Bill Explainer*

A hybrid, task-oriented conversational AI application that explains **synthetic electricity bills**, compares monthly usage, retrieves grounded tariff policy passages (field-weighted BM25F RAG), tracks multi-turn dialogue state (including **missing-information clarification** and **user corrections**), and generates **actionable downloadable outcomes** (Savings Action Plans and Mock Billing Review Summaries).

> **Academic Demonstration Only:** All customer records, meter readings, and tariff rates (₹6.00/kWh energy charge, ₹150.00 fixed charge, 8% tax on energy charges) are synthetic and contain no real PII or credentials.

---

## Architecture & Four-Member Module Ownership

The codebase is organized into four distinct technical modules (one per group member):

| Module | Owner | Files | Core Responsibility |
| --- | --- | --- | --- |
| **1. Billing Engine & Dataset** | Malathi G | `bill_calculator.py`, `data/electricity_bills.json` | Deterministic tariff calculator, dataset & meter integrity validator, month-over-month comparator, itemized savings estimator, and downloadable Markdown plan/dispute generators. |
| **2. Tariff Policy Knowledge Base & Retrieval** | Sarada Prasad Jena | `retriever.py`, `data/tariff_glossary.json` | Pure-Python BM25 + synonym-aware retriever over 10 synthetic policy documents (`POL-001`–`POL-010`) providing grounded citations for line-item explanations. |
| **3. Multi-Turn Dialogue Manager & LLM Orchestration** | Sinthana Devi N | `dialogue_manager.py`, `chatbot.py` | Explicit Dialogue State Tracker (DST), signed/decimal NLU parser, missing-slot clarification, user-correction handling, atomic state commits, lazy Groq client init, and offline deterministic fallback. |
| **4. Streamlit UI, Automated Tests & Evaluation** | Pednekar Varsha Rushikumar | `app.py`, `test_automated.py`, `evaluate.py` | Interactive Streamlit UI with bill breakdown chart, live Dialogue State Inspector, downloadable artifacts, 27 offline automated tests, and reproducible evaluation harness. |

### User-to-Response Pipeline

```text
User Prompt
   │
   ▼
[app.py] Streamlit UI (Customer/Month context + Error Boundary)
   │
   ▼
[dialogue_manager.py] NLU + Multi-Turn DST (Slot-filling, Corrections, Unavailable Months)
   ├──► [bill_calculator.py] Deterministic Math / Comparison / Savings / Action Artifacts
   └──► [retriever.py] BM25 Policy Retrieval (Top-k Citations [POL-xxx])
   │
   ▼
[chatbot.py] Grounded Context Assembly → Groq LLM (or Deterministic Fallback)
   │
   ▼
Atomic Session Commit (Bounded History) → UI Response + Downloadable Markdown Artifact
```

---

## Five Core Use Cases Covered

1. **UC1 — Bill Breakdown Explanation:** Explain November 2026 charges (`₹2,418.00` for `350 kWh`) with itemized energy, fixed, and tax amounts.
2. **UC2 — Month-over-Month Comparison:** Compare November vs. October (`+70 kWh`, `+₹453.60`, `+23.09%`) and explain why the bill increased.
3. **UC3 — Grounded Line-Item & Policy Q&A:** Explain fixed charges, taxes, or meter readings citing retrieved synthetic policy rules (`[POL-002]`, `[POL-003]`, `[POL-006]`).
4. **UC4 — Multi-Turn Savings Simulation, Clarification & User Correction:**
   - Missing-info clarification: `"I want to reduce my electricity consumption"` → asks for units → `"50 units"` → computes `₹2,094.00` (saves `₹324.00`).
   - Cumulative follow-up: `"Reduce another 20 units"` → additional `₹129.60`, total `₹453.60` (`280 kWh`).
   - User correction: `"Actually, make that 30 units instead"` → revises simulation to `320 kWh` (`₹194.40` saved).
5. **UC5 — Actionable Outcomes:** Generate and download a **Savings Action Plan (`.md`)** or a **Mock Billing Review Summary (`MOCK-REV-BILL202611`)** after collecting the dispute reason.

---

## Setup & Installation (Windows PowerShell & BITS Prayogshala / Linux)

### 1. Clone and create a virtual environment

**Windows PowerShell:**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

**Linux / BITS Prayogshala:**
```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
```

### 2. Configure environment variables

Copy `.env.example` to `.env` and set your Groq API key:

```bash
cp .env.example .env
```

Edit `.env`:
```dotenv
GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=openai/gpt-oss-20b
GROQ_TEMPERATURE=0.2
GROQ_MAX_TOKENS=1024
```

> Never commit `.env` or share API keys in screenshots or recordings. The app also supports an **offline deterministic mode** (sidebar toggle) that runs without a Groq API key.

---

## Running the Application

```bash
python -m streamlit run app.py
```

Open **http://localhost:8501** in your browser. Press **Ctrl+C** in the terminal to stop.

---

## Running Automated Tests (Offline, Zero API Key Required)

Run with `pytest`:
```bash
python -m pytest test_automated.py -v
```

Or with Python's built-in `unittest`:
```bash
python -m unittest test_automated.py -v
```

The **27 automated tests** verify:
- Bill calculation, zero-consumption edge case, negative/invalid-type rejection
- Synthetic dataset mathematical, sync & meter-reading integrity (`validate_dataset`)
- Month-over-month comparisons and itemized savings (energy + tax)
- BM25 policy retrieval & synonym matching
- Regex & NLU edge cases (`-50 units`, `25.5 units`, target usage, modal verb `"may"` disambiguation, false-positive prevention)
- Multi-turn missing-slot clarification, user corrections, cumulative memory, cancel/pivot out of pending dispute, post-simulation policy queries, and unavailable-month handling
- Mocked Groq LLM integration, invalid env config handling, empty-completion fallback, and atomic state rollback on API error

---

## Running the Reproducible Evaluation Harness

Generate benchmark metrics (Pass Rate, Intent Accuracy, Policy Grounding Rate, Mean/P95 Latency) and full transcripts for the Phase I report:

```bash
# Offline deterministic benchmark (reproducible everywhere)
python evaluate.py --output eval_report.json

# Live Groq API benchmark (requires valid GROQ_API_KEY in .env)
python evaluate.py --live --output eval_report_live.json
```

---

## GitHub Phase I Tagging Checklist

Before final submission, verify the repository contains clean per-member commits and the required Phase I tag:

```bash
git status
git tag -a assignment-1 -m "Phase I submission - Group 24 Utility Bill Explainer"
git push origin main --tags
```

---

## Known Limitations

- Tariff rates and customer bills are synthetic flat-rate residential data (`₹6/kWh`, `₹150` fixed, `8%` tax) rather than tiered/slab utility tariffs (planned for Phase II).
- BM25 retrieval uses lexical + synonym matching; semantic dense-vector retrieval over real PDF utility tariff schedules is planned for Phase II.
- Billing review tickets are local mock Markdown summaries only; no external utility API calls are performed.
- Live natural-language generation requires internet access and a valid Groq API key (subject to Groq free-tier rate limits).
