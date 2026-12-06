# Microsoft Stream Demo Script — Group 24: Utility Bill Explainer

**Total Duration:** 20 minutes (4 members × exactly 5:00 each — fits within the 12–20 minute assignment requirement)  
**Platform:** Microsoft Stream (ensure institutional/faculty playback permissions are tested before submitting)  
**Pre-Recording Checklist:**
- [ ] Close any window showing `.env` or your real `GROQ_API_KEY`!
- [ ] Have VS Code / BITS Prayogshala terminal open in the project root with virtual environment activated.
- [ ] Have `README.md`, GitHub commit history (`assignment-1` tag), and `http://localhost:8501` ready.
- [ ] Keep screen font large (`14–16pt`) so code, terminal output, and chat text are legible.

---

## Member 1 (`00:00 – 05:00`) — Problem Overview, App Startup & Billing Engine
**Owned Files:** `bill_calculator.py`, `data/electricity_bills.json`

### 00:00 – 01:00 | Introduction & Project Overview (Shared Intro)
- **On Screen:** Show GitHub repository root (showing `assignment-1` tag and clean folder layout) and `README.md`.
- **Script:**
  > "Hello Professor, welcome to Group 24's Phase I demonstration for Conversational AI (`S1-26_AIMLCZG521`). Our project is **Project #24: Intelligent Utility Bill Explainer**. I am **[Member 1 Name]**, Registration Number **[Reg No. 1]**, and I own Module 1: the **Deterministic Billing Engine and Synthetic Dataset** (`bill_calculator.py` and `data/electricity_bills.json`).  
  > Real-world utility bills confuse customers with energy rates, fixed fees, taxes, and meter readings. Pure LLMs hallucinate arithmetic, so we built a hybrid architecture where Python handles 100% of billing math, BM25 retrieves grounded policy rules, a Dialogue State Tracker manages multi-turn context, and Groq generates natural-language explanations."

### 01:00 – 02:30 | Code Walkthrough & Design Decision
- **On Screen:** Open `data/electricity_bills.json` and `bill_calculator.py` (`TARIFF_CONFIG`, `calculate_bill`, `validate_dataset`, `generate_savings_action_plan`).
- **Script:**
  > "Here is my GitHub commit history for `bill_calculator.py` and `data/electricity_bills.json`. All data is 100% synthetic—two households (`CUST1001` with Sep–Nov 2026 bills and `CUST1002` with Oct–Nov 2026 bills) under a synthetic tariff of ₹6/kWh, ₹150 fixed charge, and 8% tax on energy charges.  
  > **Key Design Decision:** I centralized all tariff constants in `TARIFF_CONFIG` as a single source of truth and added `validate_dataset()` to verify both arithmetic and meter-reading consistency (`meter_end - meter_start == units_consumed`). I also added `generate_savings_action_plan()` and `generate_billing_dispute_summary()` so the assistant produces downloadable Markdown artifacts the user can actually act on."

### 02:30 – 04:00 | Live Execution (Use Cases 1 & 2)
- **On Screen:** Start the Streamlit app in terminal (`python -m streamlit run app.py`) and open `http://localhost:8501`.
- **Script:**
  > "Let's start the application using the README command `python -m streamlit run app.py`. Now let's run **Use Case 1** and **Use Case 2**:  
  > 1. I type: **`What is my November electricity bill?`** — Notice the exact Python-verified breakdown: 350 kWh, ₹2,100 energy, ₹150 fixed, ₹168 tax, total **₹2,418.00**.  
  > 2. Now I ask a multi-turn follow-up: **`Why is it higher than October?`** — It preserves November as the active month and compares against October: **+70 kWh**, **+₹453.60 (+23.09%)**, broken into +₹420 energy and +₹33.60 tax."

### 04:00 – 05:00 | Technical Challenge Resolved & Handoff
- **On Screen:** Highlight `_validate_numeric()` and `estimate_savings()` in `bill_calculator.py`.
- **Script:**
  > "**Technical Challenge Resolved:** Initially, Python accepted `bool` values (`True`/`False`) as integers in `calculate_bill()`, and `estimate_savings()` only returned total savings—meaning follow-up questions about how much savings came from taxes forced the LLM to guess. I resolved this with `_validate_numeric()` (rejecting booleans, `NaN`, and negatives) and expanded `estimate_savings()` to return full itemized `energy_savings`, `tax_savings`, and `new_breakdown`.  
  > I now hand over to **[Member 2 Name]** to present our policy knowledge base and retriever."

---

## Member 2 (`05:00 – 10:00`) — Tariff Knowledge Base & BM25F Policy Retriever
**Owned Files:** `retriever.py`, `data/tariff_glossary.json`

### 05:00 – 06:00 | Introduction & Module Ownership
- **On Screen:** Show GitHub commits for `retriever.py` and `data/tariff_glossary.json`.
- **Script:**
  > "Thank you [Member 1]. I am **[Member 2 Name]**, Registration Number **[Reg No. 2]**. I own Module 2: the **Tariff Policy Knowledge Base and Grounded Retrieval Engine** (`data/tariff_glossary.json` and `retriever.py`)."

### 06:00 – 07:30 | Code Walkthrough & Design Decision
- **On Screen:** Open `data/tariff_glossary.json` (`POL-001`–`POL-010`) and `retriever.py` (`SYNONYM_MAP`, `TariffRetriever._load_and_index`, `retrieve`).
- **Script:**
  > "Instead of letting the LLM explain billing terms from ungrounded world knowledge, I authored a 10-document synthetic policy glossary (`POL-001` through `POL-010`) covering energy charges, fixed charges, taxes, meter verification, savings rules, dispute procedures, and the synthetic data disclaimer.  
  > **Key Design Decision:** I implemented a **pure-Python field-weighted BM25F retriever** with domain synonym canonicalization (`gst`/`duty` -> `tax`, `standing`/`rent` -> `fixed`, `kwh` -> `unit`). Why BM25F over a heavy embedding vector database for Phase I? It has zero model download latency (~1 ms per query), runs identically offline and on BITS Prayogshala without GPU dependencies, and is 100% deterministic for reproducible testing."

### 07:30 – 09:00 | Live Execution (Use Case 3 + Unit Tests)
- **On Screen:** Run `python -m unittest test_automated.TestTariffRetriever -v` in terminal, then demonstrate **Use Case 3** in Streamlit.
- **Script:**
  > "Let's run my retriever unit tests first: `python -m unittest test_automated.TestTariffRetriever -v` — both fixed-charge and synonym-based GST/duty tests pass immediately.  
  > Now in the live app, I ask **Use Case 3**: **`What are fixed charges?`** — Notice the response explicitly cites **`[POL-002]`** and explains that ₹150.00 is billed even at 0 kWh, alongside November's exact line items."

### 09:00 – 10:00 | Technical Challenge Resolved & Handoff
- **On Screen:** Highlight `SYNONYM_MAP` and title-overlap boost in `retriever.py`.
- **Script:**
  > "**Technical Challenge Resolved:** During testing, querying *'What are fixed charges on my electricity bill?'* initially ranked `POL-004` (Total Bill Formula) above `POL-002` (Fixed Charges) because my synonym map converted the domain-generic word `'electricity'` into `'energy'`, boosting `POL-004` on four terms. Removing `'electricity' -> 'energy'` and adding field weighting (title 3×, keywords 2×, plus title-overlap boost) pushed `POL-002` cleanly to Rank 1 across all queries.  
  > Next, **[Member 3 Name]** will demonstrate our multi-turn Dialogue State Tracker and LLM orchestration."

---

## Member 3 (`10:00 – 15:00`) — Multi-Turn Dialogue Manager & Groq Orchestration
**Owned Files:** `dialogue_manager.py`, `chatbot.py`

### 10:00 – 11:00 | Introduction & Module Ownership
- **On Screen:** Show GitHub commits for `dialogue_manager.py` and `chatbot.py`.
- **Script:**
  > "Thanks [Member 2]. I am **[Member 3 Name]**, Registration Number **[Reg No. 3]**, and I own Module 3: the **Multi-Turn Dialogue State Tracker and Groq LLM Orchestrator** (`dialogue_manager.py` and `chatbot.py`)."

### 11:00 – 12:30 | Code Walkthrough & Design Decision
- **On Screen:** Show `create_session`, `detect_savings_request`, `process_turn`, `commit_turn` in `dialogue_manager.py`, and `get_groq_client` + `chat` in `chatbot.py`.
- **Script:**
  > "A core Phase I requirement is carrying context across turns, asking for missing information, applying user corrections, and handling errors safely.  
  > **Key Design Decisions:**  
  > 1. **Explicit Dialogue State Tracker (`process_turn`)**: Tracks `active_month`, `simulated_units`, `last_simulation`, `pending_intent`, and `missing_slots`.  
  > 2. **Atomic State Commits**: `process_turn()` works on a deep copy (`candidate_session`). We only call `commit_turn()` *after* the LLM responds—so if Groq times out or hits a 429 rate limit, conversation state is never corrupted.  
  > 3. **Lazy Groq Client + Offline Fallback**: Earlier, importing `chatbot.py` crashed without a `.env` API key. Making `get_groq_client()` lazy and adding `generate_deterministic_response()` allows offline testing and safe recovery if `openai/gpt-oss-20b` returns an empty completion."

### 12:30 – 14:00 | Live Execution (Use Case 4: Clarification, Cumulative Savings, Correction & Negative Edge Case)
- **On Screen:** Open the **Dialogue State Inspector** in the Streamlit sidebar and run a 5-turn live conversation.
- **Script:**
  > "Watch the **Dialogue State Inspector** in the sidebar as I demonstrate **Use Case 4**:  
  > 1. **Missing info:** I type **`I want to reduce my electricity consumption`** — `pending_intent` becomes `savings_simulation`, `missing_slots` becomes `["reduction_units"]`, and the bot asks how many units.  
  > 2. **Slot resolution:** I reply **`50 units`** — `simulated_units` updates to `300`, saving **₹324.00** (bill ₹2,094.00).  
  > 3. **Cumulative memory:** **`Reduce another 20 units`** — `simulated_units` moves to `280`, clearly distinguishing ₹129.60 additional savings from ₹453.60 total savings.  
  > 4. **User correction:** **`Actually, make that 30 units instead`** — replaces the simulation cleanly to `320 kWh` (₹194.40 saved).  
  > 5. **Negative input:** **`What if I reduce consumption by -50 units?`** — rejected cleanly as an invalid negative reduction!"

### 14:00 – 15:00 | Technical Challenge Resolved & Handoff
- **On Screen:** Highlight `NUMBER_WITH_UNIT_RE` (`r"(?<![.\d])(-?\d+(?:\.\d+)?)\s*(?:units?|kwh)\b"`) and `test_21_atomic_state_preserved_when_llm_api_fails`.
- **Script:**
  > "**Technical Challenge Resolved:** Our initial regex `.*?\b(\d+)\s*units` had two subtle bugs: in `'-50 units'`, `.*?` swallowed the minus sign and treated `-50` as `+50`; and in `'25.5 units'`, it swallowed `'25.'` and parsed `5`! Rewriting extraction with a signed-decimal lookbehind regex fixed both bugs, and our unit tests verify them offline.  
  > Over to **[Member 4 Name]** for the Streamlit UI, actionable exports, automated test suite, and evaluation harness."

---

## Member 4 (`15:00 – 20:00`) — Streamlit UI, Actionable Exports, Tests & Evaluation
**Owned Files:** `app.py`, `test_automated.py`, `evaluate.py`, `README.md`, `requirements.txt`

### 15:00 – 16:00 | Introduction & Module Ownership
- **On Screen:** Show GitHub commits for `app.py`, `test_automated.py`, `evaluate.py`, and `requirements.txt`.
- **Script:**
  > "Thanks [Member 3]. I am **[Member 4 Name]**, Registration Number **[Reg No. 4]**, and I own Module 4: the **Streamlit User Interface, Automated Test Suite, and Reproducible Evaluation Harness** (`app.py`, `test_automated.py`, `evaluate.py`, and `requirements.txt`)."

### 16:00 – 17:30 | Live Execution (Use Case 5: Actionable Outcomes & Unavailable Month)
- **On Screen:** Streamlit UI showing customer switcher (`CUST1001`/`CUST1002`), breakdown chart, and download buttons.
- **Script:**
  > "Let's demonstrate **Use Case 5** and our unavailable-data edge case:  
  > 1. I type **`Create a savings action plan to cut 50 units`** — it generates a concrete appliance checklist and enables the **Download Savings Action Plan (.md)** button in the sidebar.  
  > 2. I type **`I want to file a billing dispute`** -> the bot asks for the discrepancy -> I reply **`My physical meter shows 12940 instead of 12980`** -> it generates a downloadable mock ticket **`MOCK-REV-BILL202611`**.  
  > 3. Finally, I test our negative edge case: **`What is my December electricity bill?`** — it clearly states December is unavailable and lists the available months (`November`, `October`, `September 2026`)."

### 17:30 – 19:00 | Live Test Suite & Reproducible Evaluation Harness
- **On Screen:** Run `python -m pytest test_automated.py -v` (or `python -m unittest test_automated.py -v`) and `python evaluate.py` in terminal.
- **Script:**
  > "**Key Design Decision:** To guarantee reproducibility without burning API quota or requiring secrets in CI, I built **23 offline automated tests** (using a mocked Groq client for LLM and fault-injection tests) plus `evaluate.py` to benchmark 10 end-to-end scenarios.  
  > Watch as I run them live:  
  > - `test_automated.py`: **23 / 23 tests pass** in under 0.05 seconds.  
  > - `evaluate.py`: **10 / 10 scenarios pass (100% Pass Rate, 100% Intent Accuracy, 100% Policy Grounding, Dataset Valid: True)**, outputting environment versions and full transcripts for our report."

### 19:00 – 20:00 | Technical Challenge Resolved & Wrap-Up
- **On Screen:** Show `app.py` error handling (`ChatbotConfigurationError`, `ChatbotAPIError`) and `README.md`.
- **Script:**
  > "**Technical Challenge Resolved:** Previously, `app.py` appended the user's message to `st.session_state.messages` before calling `chat()` and caught all exceptions generically—so any API error left orphaned messages in the UI and mislabeled local errors as Groq connection failures. I restructured the UI commit flow to update messages only on success and added typed exception handling plus a sidebar offline-mode toggle for reliable demos.  
  > That concludes Group 24's Phase I demonstration. Our code is tagged `assignment-1` on GitHub, and in Phase II we plan to extend this repository with tiered slab tariffs, PDF bill parsing, and hybrid dense retrieval. Thank you!"
