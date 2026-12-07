# Phase I Technical Report — Group 24: Intelligent Utility Bill Explainer

**Course:** Conversational AI (`S1-26_AIMLCZG521`)  
**Assessment:** Assignment 1 — Phase I (Core Implementation, 10 Marks)  
**Project Choice:** Appendix A, #24 — *Utility Bill Explainer* (Finance Domain)  
**GitHub Repository:** `https://github.com/spjena-gh/utility-bill-explainer-group24` (Tag: `assignment-1`)  
**Microsoft Stream Demo Video (18 min: 00:00–02:00 shared introduction, 18:00 wrap-up):** `[Insert Microsoft Stream Institutional Link]`

---

## Group Identification

| Member | Student Name | Registration No. | Owned Technical Module |
| --- | --- | --- | --- |
| **Member 1** | `MALATHI G` | `2025AA05476` | Billing Engine & Synthetic Dataset (`bill_calculator.py`, `data/electricity_bills.json`) |
| **Member 2** | `SARADA PRASAD JENA` | `2025AA05289` | Tariff Knowledge Base & BM25F Retriever (`retriever.py`, `data/tariff_glossary.json`) |
| **Member 3** | `SINTHANA DEVI N` | `2025AA05477` | Multi-Turn Dialogue State Tracker & LLM Orchestration (`dialogue_manager.py`, `chatbot.py`) |
| **Member 4** | `PEDNEKAR VARSHA RUSHIKUMAR` | `2025AA05356` | Streamlit UI, Automated Tests & Evaluation Harness (`app.py`, `test_automated.py`, `evaluate.py`) |

---

## 1. Abstract

Residential electricity bills frequently contain itemized energy charges, fixed infrastructure fees, taxes, and meter readings that are difficult for everyday consumers to interpret, compare across billing cycles, or translate into concrete cost-saving actions. Large Language Models (LLMs) alone can explain financial terminology in natural language, but are prone to arithmetic hallucination, silent state drift, and ungrounded policy claims.

This report presents **Group 24's Intelligent Utility Bill Explainer**, a hybrid task-oriented conversational AI system built in Python and Streamlit. Our architecture strictly separates deterministic billing arithmetic (`bill_calculator.py`), lexical/synonym-aware policy retrieval (`retriever.py` using field-weighted BM25F over 10 synthetic tariff policies), and explicit multi-turn Dialogue State Tracking (`dialogue_manager.py`) from natural-language generation via the Groq API (`openai/gpt-oss-20b`, with an offline deterministic fallback in `chatbot.py`). Across 27 offline automated tests and a 10-scenario reproducible evaluation workload, the system achieves **100% calculation accuracy**, **100% intent/slot accuracy**, **100% policy citation grounding**, and atomic state preservation under API failures, while producing downloadable Markdown Savings Action Plans and Mock Billing Review Summaries.

---

## 2. Problem Definition, Scope & Five Use Cases (D1)

### 2.1 Real-World Problem & Target Users
- **Domain:** Consumer Finance / Residential Utility Billing.
- **Real-World Problem:** Household consumers struggle to understand why their monthly electricity bill increased, how fixed charges and taxes interact with consumption (kWh), how much money specific usage reductions would save, and how to document a suspected billing discrepancy.
- **Target Users:** Residential electricity customers, tenants, and household budget planners who want plain-language bill explanations and actionable cost-reduction plans without manually working through tariff formulas.
- **Expected Benefits:** Zero-hallucination bill explanations, immediate month-over-month variance diagnostics, interactive what-if savings estimation, and exportable checklists/dispute summaries.
- **Scope Boundaries:** Uses only synthetic residential electricity bills (`CUST1001` Sep–Nov 2026; `CUST1002` Oct–Nov 2026) and a flat synthetic tariff (`INR 6.00/kWh`, `INR 150.00` fixed charge, `8%` tax on energy charges). No real customer PII, no real utility API integrations, and no external ticket submission.

### 2.2 Measurable Objectives & Functional Requirements
1. **Arithmetic Fidelity:** 100% of billed totals, month-over-month differences, and savings estimates computed deterministically in Python (`0` LLM arithmetic errors).
2. **Multi-Turn Context & Dialogue Control:** Retain active customer, active billing month, cumulative simulated units, pending missing slots, and user corrections across turns with atomic rollback on API errors.
3. **Policy Grounding:** Cite retrieved synthetic policy IDs (`[POL-001]`–`[POL-010]`) on line-item and tariff rule explanations (≥95% target; 100% achieved).
4. **Robust Error & Edge-Case Handling:** Gracefully reject negative/excessive/non-numeric inputs and unavailable months (`December`) without fabricating data.
5. **Actionable Outcome:** Generate downloadable Markdown artifacts (`savings_plan_*.md`, `dispute_summary_*.md`) directly from conversation turns.

### 2.3 Five Distinct Conversational Use Cases

| ID | Use Case | Example User Input(s) | Expected System Behavior | Expected Output | Measurable Success Criteria |
| --- | --- | --- | --- | --- | --- |
| **UC1** | Bill Breakdown Explanation | `"What is my November electricity bill?"` | Resolve `November 2026` bill (`BILL202611`), set `active_month`, inject verified line items. | Total `INR 2,418.00` (`350 kWh`), Energy `INR 2,100.00`, Fixed `INR 150.00`, Tax `INR 168.00`, Due `2026-12-15`. | 100% exact match with `calculate_bill(350)` and synthetic disclaimer present. |
| **UC2** | Month-over-Month Comparison | Turn 1: `"What is my November electricity bill?"`<br>Turn 2: `"Why is it higher than October?"` | Preserve `active_month = November 2026`, compare against `October 2026`, compute unit/energy/tax deltas. | `+70 kWh`, `+INR 453.60` (`+23.09%`), Energy `+INR 420.00`, Tax `+INR 33.60`, Fixed unchanged. | Exact match with `compare_bills(nov, oct)` and policy citation `[POL-005]`. |
| **UC3** | Grounded Line-Item & Policy Q&A | `"What are fixed charges?"` | Classify `line_item_explanation`, retrieve top-k BM25F policy passages (`POL-002`). | Explains fixed connection fee (`INR 150.00/month`, billed even at `0 kWh`) citing `[POL-002]`. | Top-1 BM25F retrieval is `POL-002`; exact citation `[POL-002]` in response. |
| **UC4** | Multi-Turn Savings Simulation, Clarification & User Correction | Turn 1: `"I want to reduce my electricity consumption"`<br>Turn 2: `"50 units"`<br>Turn 3: `"Reduce another 20 units"`<br>Turn 4: `"Actually, make that 30 units instead"` | Ask for missing units (`pending_intent = savings_simulation`), compute `300 kWh`, stack cumulative `280 kWh`, then revise cleanly to `320 kWh` on correction. | T2: `INR 2,094.00` (saves `INR 324.00`); T3: `INR 1,964.40` (add `INR 129.60`, total `INR 453.60`); T4: `INR 2,223.60` (saves `INR 194.40`). | Exact `simulated_units` transitions (`None -> 300 -> 280 -> 320`) and zero math errors. |
| **UC5** | Actionable Outcome Generation (Savings Plan & Mock Billing Review Summary) | `"Create a savings action plan to cut 50 units"` or `"I want to file a billing dispute"` -> `"My physical meter shows 12940"` | Generate structured appliance checklist or ask for missing dispute reason and emit `MOCK-REV-BILL202611`. | Structured Markdown summary stored in `session["action_artifacts"]` with one-click download in Streamlit. | Artifact generated, downloadable as `.md`, contains exact Customer/Bill ID and totals. |

---

## 3. Architecture & Technical Design (D2)

### 3.1 Annotated Architecture & Data-Flow Diagram

![System Architecture Diagram](architecture_diagram.png)

*Figure 1: End-to-end hybrid architecture of Group 24's Utility Bill Explainer showing the four member-owned modules, data stores, and user-to-response pipeline.*

### 3.2 Module Interface Descriptions

| Module File | Key Public Functions / Classes | Input Contract | Output Contract |
| --- | --- | --- | --- |
| `bill_calculator.py` | `load_bills(customer_id)`, `validate_dataset()`, `calculate_bill(units)`, `compare_bills(curr, prev)`, `estimate_savings(units, red)`, `generate_savings_action_plan(...)`, `generate_billing_dispute_summary(...)` | Customer ID, numeric kWh (`int`/`float` ≥ 0), bill dicts, dispute reason string | Verified numeric breakdown dicts, validation error list, downloadable Markdown artifact dicts |
| `retriever.py` | `TariffRetriever.retrieve(query, top_k=3)`, `retrieve_policy_context(query)` | Raw user query string, `top_k` integer | Ranked list of policy dicts (`doc_id`, `title`, `category`, `content`, `score`) |
| `dialogue_manager.py` | `create_session(customer_id)`, `detect_savings_request(...)`, `process_turn(msg, session)`, `commit_turn(candidate, msg, reply)` | User utterance string, current `session` state dict | `(turn_result, candidate_session)` tuple for atomic commit; bounded `history` (`≤ 20` msgs) |
| `chatbot.py` | `get_groq_client()`, `build_context(...)`, `generate_deterministic_response(...)`, `chat(msg, session, client, use_llm)` | User utterance, optional session, injectable LLM client, `use_llm` bool | `(assistant_reply, committed_session)` tuple |
| `app.py` | Streamlit session & rendering loop | Interactive chat input, customer dropdown, offline/LLM toggle, demo buttons | Rendered chat, metrics, breakdown bar chart, DST inspector, `.md` download buttons |

### 3.3 Dialogue State & Context Design
Each session tracks an explicit, inspectable state dictionary:
- `customer_id`, `active_month`, `comparison_month`: Resolves pronouns and relative follow-ups (e.g., `"Why is it higher than October?"`).
- `simulated_units`, `simulation_base_month`, `last_simulation`: Supports cumulative reductions (`"another 20 units"`), itemized tax/energy follow-ups, and clean resets/corrections.
- `pending_intent`, `missing_slots`: Enables two-turn slot-filling when users omit reduction units or billing dispute reasons.
- `history`: Bounded sliding window (`MAX_HISTORY_TURNS = 10`, max 20 messages) to prevent unbounded context growth.
- **Atomicity:** `process_turn()` operates on a deep copy (`candidate_session`). `commit_turn()` runs only *after* response generation succeeds, ensuring Groq API errors never corrupt conversation state.

### 3.4 Technology Decision Table

| Component | Chosen Technology | Alternatives Considered | Justification & Trade-Offs |
| --- | --- | --- | --- |
| **Billing Arithmetic** | Pure Python (`bill_calculator.py`) | Pure LLM calculation | Eliminates arithmetic hallucinations; 100% deterministic and unit-testable. |
| **Policy Retrieval (RAG)** | Pure-Python Field-Weighted BM25F (`retriever.py`) | Dense vector DB (FAISS + embeddings) | Zero model download overhead, runs instantaneously (`~1 ms`) on BITS Prayogshala/offline; lexical limits mitigated via domain synonyms and planned for dense hybrid upgrade in Phase II. |
| **Dialogue State Management** | Explicit Python DST (`dialogue_manager.py`) | Stateless prompt stuffing | Guarantees deterministic slot-filling, user corrections, negative-number rejection, and atomic rollback on API failures. |
| **LLM Inference** | Groq API (`openai/gpt-oss-20b`, `temp=0.2`) + Offline Fallback | Local Ollama / OpenAI API | Fast free-tier cloud inference without local GPU requirement; lazy client init + deterministic fallback keeps tests 100% reproducible offline. |
| **User Interface** | Streamlit (`app.py`) | FastAPI + React / CLI | Rapid interactive prototyping with built-in chat widgets, charts, JSON state inspector, and file download buttons. |

---

## 4. Deployment, Reproducibility & Evaluation Metrics

### 4.1 Reproducibility Configuration
- **Python Version:** `3.12.10` (compatible with Python `3.10+` on Windows & BITS Prayogshala Linux).
- **Pinned Dependencies (`requirements.txt`):** `groq==0.18.0`, `streamlit==1.43.2`, `python-dotenv==1.0.1`, `pytest==8.3.5`, `truststore==0.10.1`.
- **LLM Configuration (`.env.example`):** `GROQ_MODEL=openai/gpt-oss-20b`, `GROQ_TEMPERATURE=0.2`, `GROQ_MAX_TOKENS=1024`, cloud inference via Groq API (provider-managed quantization).
- **Test & Benchmark Commands:**
  - `python -m pytest test_automated.py -v` (or `python -m unittest test_automated.py -v`)
  - `python evaluate.py --output eval_report.json` (offline deterministic mode)
  - `python evaluate.py --live --output eval_report_live.json` (live Groq API mode)

### 4.2 Evaluation Metrics Justification
1. **Scenario Pass Rate (%):** Fraction of end-to-end multi-turn scenarios whose final output contains all verified numeric figures, expected simulated units, and expected artifacts.
2. **Intent & Slot Accuracy (%):** Measures whether the DST classifies the turn intent (`bill_explanation`, `bill_comparison`, `line_item_explanation`, `savings_simulation`, `savings_correction`, `action_plan`, `invalid_input`, `unavailable_data`) accurately.
3. **Policy Grounding / Citation Rate (%):** Fraction of policy-relevant responses citing retrieved synthetic policy IDs (`[POL-xxx]`), preventing ungrounded claims.
4. **Dataset Mathematical Integrity:** Boolean check (`validate_dataset()`) confirming every bill's energy/tax/total and meter-reading difference matches the tariff engine.
5. **Turn Latency (Mean & P95 ms):** Tracks responsiveness across the 10-scenario workload (`Mean: 1.00 ms`, `P95: 1.98 ms` in offline deterministic mode).

---

## 5. Implementation Summary & Verification Evidence

Reproducible execution logs captured on the development machine (Python 3.12.10, Windows 11) are committed under [`docs/evidence/`](evidence/):

| Evidence | File | Result |
| --- | --- | --- |
| Verbose unit/integration test log (`python -m unittest test_automated -v`) | `docs/evidence/unit_test_log.txt` | 27/27 passed |
| Offline evaluation harness output (`python evaluate.py`) | `docs/evidence/evaluate_output.txt` | 10/10 scenarios passed |
| Full evaluation JSON with transcripts | `docs/evidence/eval_report.json` | Dataset valid, 100% intent accuracy and policy grounding |
| Interpreter / environment | `docs/evidence/environment.txt` | Python 3.12.10 |

BITS Prayogshala terminal screenshots and a Streamlit UI screenshot (chat, charge chart, Dialogue State Inspector, Download button) are to be attached in the final PDF by the team after running the commands above on Prayogshala.
---

## 6. Five Working Conversation Transcripts (Captured from `evaluate.py`)

### Transcript 1 — UC1: Bill Breakdown Explanation
> **User:** What is my November electricity bill?  
> **Assistant:** Here is your **November 2026** synthetic electricity bill (`BILL202611`):  
> - **Units Consumed:** 350 kWh  
> - **Energy Charges (INR 6/kWh):** INR 2,100.00  
> - **Fixed Charges:** INR 150.00  
> - **Taxes (8% of energy):** INR 168.00  
> - **Total Amount Due:** **INR 2,418.00** (Due: 2026-12-15)  
> *Synthetic tariff used for academic demonstration. [POL-003] [POL-005]*

### Transcript 2 — UC2: Multi-Turn Month-over-Month Comparison
> **User:** What is my November electricity bill?  
> **Assistant:** *(Displays November 2026 bill: 350 kWh, INR 2,418.00)*  
> **User:** Why is it higher than October?  
> **Assistant:** Comparing **November 2026** against **October 2026**:  
> - **Bill change:** INR +453.60 (+23.09% increase)  
> - **Consumption change:** +70 kWh  
> - **Breakdown of change:** Energy charges INR +420.00, Taxes INR +33.60 (Fixed charge stayed at INR 150.00)  
> Because the synthetic tariff rate is constant, the change is driven directly by consumption. [POL-005] [POL-010]

### Transcript 3 — UC3: Grounded Line-Item Explanation (BM25F Policy RAG)
> **User:** What are fixed charges?  
> **Assistant:** **Fixed Charges (Connection & Infrastructure Fee) [POL-002]:** Fixed charges cover grid maintenance, meter infrastructure, and account servicing costs. Under this synthetic residential tariff, a flat fixed charge of INR 150.00 is billed every month regardless of consumption, including when consumption is 0 kWh.  
> On your **November 2026** bill (`BILL202611`): Consumption 350 kWh (Meter: 12630 -> 12980), Energy INR 2,100.00, Fixed INR 150.00, Taxes INR 168.00, **Total INR 2,418.00**.

### Transcript 4 — UC4: Missing-Info Clarification, Cumulative Savings & User Correction
> **User:** I want to reduce my electricity consumption  
> **Assistant:** Sure! For your November 2026 bill (350 kWh), how many units (kWh) would you like to reduce consumption by?  
> **User:** 50 units  
> **Assistant:** Reducing consumption by **50 kWh** (from 350 kWh to **300 kWh**) on your **November 2026** bill lowers the estimated bill from INR 2,418.00 to **INR 2,094.00**. Estimated savings: **INR 324.00** (Energy: INR 300.00, Tax: INR 24.00). [POL-007] [POL-010]  
> **User:** Actually, make that 30 units instead  
> **Assistant:** Updated your simulation: Reducing consumption by **30 kWh** (from 350 kWh to **320 kWh**) on your **November 2026** bill lowers the estimated bill from INR 2,418.00 to **INR 2,223.60**. Estimated savings: **INR 194.40** (Energy: INR 180.00, Tax: INR 14.40). [POL-007] [POL-010]

### Transcript 5 — UC5: Actionable Outcome (Downloadable Savings Plan) & Negative Edge Cases
> **User:** Create a savings action plan to cut 50 units  
> **Assistant:** `# Electricity Savings Action Plan — November 2026` — Target Reduction: 50 kWh -> Projected Usage: 300 kWh, Projected Bill: INR 2,094.00 (Savings: **INR 324.00**), with itemized Cooling (~30 kWh / INR 194.40) and Water Heating (~25 kWh / INR 162.00) checklist ready for download.  
> **User:** What if I reduce consumption by -50 units?  
> **Assistant:** Invalid reduction (-50 kWh). Consumption reduction cannot be negative. (Synthetic tariff policy [POL-007].)  
> **User:** What is my December electricity bill?  
> **Assistant:** Data for **December** is not available in this synthetic dataset. Available billing months are: **November 2026, October 2026, September 2026**. [POL-010]

---

## 7. Functional Tests, Results & Limitations (D4)

### 7.1 Automated Test & Scenario Verification Table (27/27 Unit/Integration + 10/10 Eval Passed)

| Test ID | Type | Scenario / Input | Expected Result | Actual Result | Status |
| --- | --- | --- | --- | --- | --- |
| `T01` | Functional | `calculate_bill(350)` | Total `2418.0`, Energy `2100.0`, Fixed `150.0`, Tax `168.0` | Exact match (`2418.0`) | **PASS** |
| `T02` | Edge Case | `calculate_bill(0)` | Total `150.0` (fixed charge only) | Exact match (`150.0`) | **PASS** |
| `T03` | Negative | `calculate_bill(-10)` & invalid types (`bool`/`str`/`NaN`) | Raise `ValueError` | `ValueError` raised on all cases | **PASS** |
| `T04` | Data Integrity | `validate_dataset()` across `CUST1001` & `CUST1002` | `0` math or meter mismatches | `[]` (0 errors) | **PASS** |
| `T05` | Functional | `compare_bills(Nov, Oct)` | `+70 kWh`, `+453.60`, `+23.09%`, `increase` | Exact match | **PASS** |
| `T06` | Functional | `TariffRetriever.retrieve("What are fixed charges...")` | Top-1 doc is `POL-002`; GST query returns `POL-003` | Top-1 `POL-002`, `POL-003` | **PASS** |
| `T07` | Multi-Turn DST | Missing-slot (`"I want to reduce..."` -> `"50 units"`) | Prompts for units, then computes `300 kWh` / `2094.00` | Exact match | **PASS** |
| `T08` | Multi-Turn DST | User correction (`"50 units"` -> `"Actually, make that 30 units"`) | Replaces simulation to `320 kWh` / `194.40` saved | Exact match | **PASS** |
| `T09` | Negative | `"Reduce consumption by -50 units"` & `"500 units"` | Reject both with `error` in result; `simulated_units` stays `None` | Rejected cleanly | **PASS** |
| `T10` | Negative / Edge | `"What is my December electricity bill?"` | Report `December` unavailable and list available months | Exact match (`unavailable_data`) | **PASS** |
| `T11` | Fault Tolerance | Mocked Groq API failure during savings turn | Raise `ChatbotAPIError`; session state remains **unmutated** | `simulated_units=None`, `history=[]` | **PASS** |
| `T12` | Functional | Actionable plan & 2-turn billing dispute ticket | Generate downloadable `.md` plan & `MOCK-REV-BILL202611` | Exact match | **PASS** |
| `T13` | Edge / NLU | `"My bill may be overcharged"` vs `"What is my May bill?"` | Modal `"may"` -> dispute clarification; `"May bill"` -> `unavailable_data` | Exact match | **PASS** |
| `T14` | Multi-Turn DST | Post-simulation `"What are taxes?"` & `"Cancel"` pending dispute | Hits `POL-003` (not stale sim); cancels pending dispute cleanly | Exact match | **PASS** |

### 7.2 Unsuccessful / Out-of-Scope Scenarios & Resolved Defects
- **Out-of-Scope / Unsuccessful Scenario:** Queries requesting unsupported tariff models (e.g., *"Calculate my bill under Time-of-Use peak/off-peak slabs"*) or multi-constraint counterfactuals (*"Keep my bill under INR 1,800 while running AC 2 hours more"*) fall outside Phase I's flat-rate deterministic toolset and gracefully fall back to general bill explanation with the synthetic-tariff disclaimer.
- **Defects Resolved During Development:** Fixed signed-decimal extraction (`-50 units`, `25.5 units`), disambiguated modal verb `"may"` from month `"May"`, prevented stale simulation state from overriding subsequent policy line-item queries, and added cancel/pivot recovery to pending billing-dispute slot filling.

### 7.3 Current Limitations & Known Constraints
1. **Flat Synthetic Tariff:** Phase I models a flat residential rate (`INR 6/kWh`) rather than progressive tiered/slab tariffs or Time-of-Use (ToU) peak/off-peak rates.
2. **Lexical BM25 Retrieval:** Policy retrieval relies on BM25F + curated synonyms; paraphrased queries far outside the glossary vocabulary may benefit from dense semantic embeddings.
3. **Rule-Assisted NLU:** Very unusual phrasings (e.g., implicit multi-constraint counterfactuals) may fall back to general LLM explanation rather than triggering a structured Python tool.
4. **Cloud LLM Dependency for Rich NLG:** Live natural-language generation requires internet access and a valid Groq API key (mitigated by the offline deterministic fallback mode).

### 7.4 Proposed Phase II Extension
- **Progressive Slab & Time-of-Use Tariff Engine** with user-uploaded PDF/CSV bill parsing.
- **Native LLM Function/Tool Calling + Hybrid Dense/BM25 RAG** over real regulatory tariff schedules.
- **AgentOps & Governance Layer (Course L9–L16):** Automated hallucination guardrails, prompt-injection filtering, latency/token telemetry dashboard, and persistent SQLite conversation storage.

---

## 8. Individual Contribution Matrix (D5)

| Member | Registration No. | Technical Contribution (Owned Module) | Video Timestamp | Demonstrated Component | Repository Evidence (Files & Commits) |
| --- | --- | --- | --- | --- | --- |
| **Member 1** | `2025AA05476` | Billing Engine, Dataset Schema Validation & Actionable Generators | `02:00–06:00` | Dataset validation, `calculate_bill`, `compare_bills`, downloadable Savings Plan | `bill_calculator.py`, `data/electricity_bills.json`, `[Commit/PR #1]` |
| **Member 2** | `2025AA05289` | Tariff Policy Knowledge Base & Field-Weighted BM25F Retriever | `06:00–10:00` | `TariffRetriever` ranking, synonym canonicalization, grounded `[POL-xxx]` citations | `retriever.py`, `data/tariff_glossary.json`, `[Commit/PR #2]` |
| **Member 3** | `2025AA05477` | Multi-Turn Dialogue State Tracker, NLU & Groq LLM Orchestration | `10:00–14:00` | Slot-filling clarification, user corrections, negative-regex fix, atomic rollback | `dialogue_manager.py`, `chatbot.py`, `[Commit/PR #3]` |
| **Member 4** | `2025AA05356` | Streamlit UI, 27-Test Automated Suite & Reproducible Evaluation Harness | `14:00–18:00` | App startup, UI walkthrough, `pytest` (27/27), `evaluate.py` (10/10) | `app.py`, `test_automated.py`, `evaluate.py`, `README.md`, `[Commit/PR #4]` |

---

## 9. Disclosure of AI Assistance & References

### AI Assistance Disclosure
AI coding assistance was used to review rubric compliance, refine regular-expression edge cases, scaffold unit tests, and format technical documentation. All architectural decisions, module implementations, dataset verifications, and test executions were independently reviewed, verified, and understood by all four group members.

### References
1. BITS Pilani WILP, *Conversational AI (`S1-26_AIMLCZG521`) — Course Handout & Assignment 1 Specification*, 2026.
2. Robertson, S., & Zaragoza, H. (2009). *The Probabilistic Relevance Framework: BM25 and Beyond*. Foundations and Trends in Information Retrieval.
3. Groq API Documentation — Chat Completions & Python SDK (`https://console.groq.com/docs`).
4. Streamlit Documentation — Conversational Apps & Session State (`https://docs.streamlit.io`).
