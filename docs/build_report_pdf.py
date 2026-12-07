"""Build a formatted PDF Technical Report for Group 24 using ReportLab."""

from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

BASE_DIR = Path(__file__).resolve().parent
PDF_PATH = BASE_DIR / "Group24_UtilityBillExplainer_Technical_Report.pdf"
IMG_PATH = BASE_DIR / "architecture_diagram.png"


def make_table(data, col_widths, header_bg=colors.HexColor("#1e3a8a")):
    t = Table(data, colWidths=col_widths, repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), header_bg),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 8.5),
                ("FONTSIZE", (0, 1), (-1, -1), 8),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return t


def build_pdf():
    doc = SimpleDocTemplate(
        str(PDF_PATH),
        pagesize=A4,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.60 * inch,
        bottomMargin=0.60 * inch,
        title="Group 24 - Utility Bill Explainer Technical Report",
        author="Group 24 - Conversational AI (S1-26_AIMLCZG521)",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Title"],
        fontSize=18,
        leading=22,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=6,
    )
    subtitle_style = ParagraphStyle(
        "SubTitle",
        parent=styles["Normal"],
        fontSize=10.2,
        leading=13.5,
        textColor=colors.HexColor("#475569"),
        alignment=1,
        spaceAfter=12,
    )
    h1 = ParagraphStyle(
        "H1",
        parent=styles["Heading1"],
        fontSize=12.5,
        leading=16,
        textColor=colors.HexColor("#1e3a8a"),
        spaceBefore=10,
        spaceAfter=4,
    )
    h2 = ParagraphStyle(
        "H2",
        parent=styles["Heading2"],
        fontSize=10.2,
        leading=13.5,
        textColor=colors.HexColor("#0f172a"),
        spaceBefore=7,
        spaceAfter=3,
    )
    body = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        fontSize=9.0,
        leading=12.5,
        textColor=colors.HexColor("#1e293b"),
        spaceAfter=4,
    )
    cell = ParagraphStyle(
        "Cell",
        parent=styles["Normal"],
        fontSize=7.7,
        leading=10.2,
        textColor=colors.HexColor("#1e293b"),
    )
    cell_b = ParagraphStyle(
        "CellB",
        parent=cell,
        fontName="Helvetica-Bold",
        textColor=colors.white,
    )
    quote = ParagraphStyle(
        "Quote",
        parent=body,
        fontSize=8.4,
        leading=11.3,
        leftIndent=10,
        rightIndent=6,
        backColor=colors.HexColor("#f8fafc"),
        borderPadding=5,
        spaceAfter=5,
    )

    def P(text, st=cell):
        return Paragraph(text, st)

    story = []

    # Cover Header
    story.append(Paragraph("Assignment 1 — Phase I Technical Report", title_style))
    story.append(
        Paragraph(
            "<b>Group 24: Intelligent Utility Bill Explainer</b><br/>"
            "Course: Conversational AI (S1-26_AIMLCZG521) | Project Choice #24 (Finance Domain)<br/>"
            "GitHub Repo (Tag: assignment-1): https://github.com/spjena-gh/utility-bill-explainer-group24 | Microsoft Stream Video: [Insert Stream URL]",
            subtitle_style,
        )
    )

    # Group Identification Table
    group_rows = [
        [P("Member", cell_b), P("Student Name", cell_b), P("Registration No.", cell_b), P("Owned Technical Module", cell_b)],
        [P("Member 1"), P("MALATHI G"), P("2025AA05476"), P("Billing Engine &amp; Synthetic Dataset (bill_calculator.py, data/electricity_bills.json)")],
        [P("Member 2"), P("SARADA PRASAD JENA"), P("2025AA05289"), P("Tariff Knowledge Base &amp; BM25F Retriever (retriever.py, data/tariff_glossary.json)")],
        [P("Member 3"), P("SINTHANA DEVI N"), P("2025AA05477"), P("Multi-Turn Dialogue Manager &amp; LLM Orchestration (dialogue_manager.py, chatbot.py)")],
        [P("Member 4"), P("PEDNEKAR VARSHA RUSHIKUMAR"), P("2025AA05356"), P("Streamlit UI, Automated Tests &amp; Evaluation Harness (app.py, test_automated.py, evaluate.py)")],
    ]
    story.append(make_table(group_rows, [0.9 * inch, 1.35 * inch, 1.15 * inch, 3.6 * inch]))
    story.append(Spacer(1, 8))

    # 1. Abstract
    story.append(Paragraph("1. Abstract", h1))
    story.append(
        Paragraph(
            "Residential electricity bills combine consumption-based energy charges, fixed infrastructure fees, taxes, and meter readings that are often opaque to household consumers. While Large Language Models (LLMs) excel at plain-language explanations, relying solely on an LLM introduces arithmetic hallucination, ungrounded policy claims, and fragile multi-turn state. We present Group 24's <b>Intelligent Utility Bill Explainer</b>, a hybrid task-oriented conversational AI application built in Python and Streamlit. Our architecture isolates deterministic Python tariff calculations, pure-Python field-weighted BM25F policy retrieval (10 synthetic policies, POL-001 to POL-010), and an explicit multi-turn Dialogue State Tracker (supporting missing-information slot-filling, user corrections, cancel/pivot recovery, and atomic state rollback) from Groq LLM generation (openai/gpt-oss-20b, with an offline deterministic fallback). Verified across 27 automated tests and a 10-scenario evaluation workload, the system achieves 100% calculation accuracy, 100% intent accuracy, and 100% policy citation grounding, and outputs downloadable Savings Action Plans and Mock Billing Review Summaries.",
            body,
        )
    )

    # 2. Problem Definition & 5 Use Cases (D1)
    story.append(Paragraph("2. Problem Definition, Requirements &amp; Five Use Cases (D1)", h1))
    story.append(
        Paragraph(
            "<b>Real-World Problem &amp; Target Users:</b> Residential electricity consumers and household budget planners need an accessible way to understand itemized bill charges, diagnose month-over-month cost spikes, simulate usage reductions, and prepare billing discrepancy documentation. <b>Scope &amp; Boundaries:</b> Strictly synthetic residential electricity bills (CUST1001 Sep-Nov 2026; CUST1002 Oct-Nov 2026) under a synthetic tariff (INR 6.00/kWh, INR 150.00 fixed charge, 8% tax on energy charges). Zero real PII or external ticket submissions.",
            body,
        )
    )
    story.append(
        Paragraph(
            "<b>Measurable Objectives:</b> (1) 100% arithmetic accuracy via deterministic Python calculations; (2) explicit multi-turn context retention covering missing-slot clarification and user corrections; (3) &gt;=95% policy citation grounding ([POL-xxx]); (4) graceful rejection of negative, excessive, and unavailable-month inputs; and (5) actionable downloadable Markdown outputs.",
            body,
        )
    )

    uc_rows = [
        [P("ID", cell_b), P("Use Case", cell_b), P("Example User Input(s)", cell_b), P("Expected Behavior &amp; Output", cell_b), P("Success Criteria", cell_b)],
        [P("UC1"), P("Bill Breakdown Explanation"), P("What is my November electricity bill?"), P("Resolve BILL202611; return 350 kWh, Energy INR 2,100.00, Fixed INR 150.00, Tax INR 168.00, Total INR 2,418.00."), P("Exact match with calculate_bill(350) + synthetic disclaimer.")],
        [P("UC2"), P("Month-over-Month Comparison"), P("T1: What is my November bill?<br/>T2: Why is it higher than October?"), P("Keep November active; compare vs October: +70 kWh, +INR 453.60 (+23.09%), Energy +420, Tax +33.60."), P("Exact match with compare_bills(Nov, Oct) + [POL-005] citation.")],
        [P("UC3"), P("Grounded Line-Item &amp; Policy Q&amp;A"), P("What are fixed charges?"), P("BM25F retrieves POL-002; explains INR 150.00 monthly fee billed even at 0 kWh."), P("Top-1 retrieved doc is POL-002; [POL-002] cited in answer.")],
        [P("UC4"), P("Multi-Turn Savings, Clarification &amp; Correction"), P("T1: I want to reduce usage<br/>T2: 50 units<br/>T3: Reduce another 20 units<br/>T4: Actually, make that 30 units"), P("Asks for missing units -&gt; 300 kWh (INR 2,094, saves 324) -&gt; 280 kWh (add 129.60, total 453.60) -&gt; revises to 320 kWh (saves 194.40)."), P("Exact state transitions None-&gt;300-&gt;280-&gt;320; zero math error.")],
        [P("UC5"), P("Actionable Outcome Generation"), P("Create a savings action plan to cut 50 units / File a billing dispute"), P("Generates appliance savings checklist or asks for dispute reason and emits MOCK-REV-BILL202611."), P("Downloadable .md artifact in session with exact Customer/Bill IDs.")],
    ]
    story.append(make_table(uc_rows, [0.45 * inch, 1.15 * inch, 1.55 * inch, 2.35 * inch, 1.5 * inch]))

    # 3. Architecture & Technical Design (D2)
    story.append(PageBreak())
    story.append(Paragraph("3. Architecture &amp; Technical Design (D2)", h1))
    if IMG_PATH.exists():
        img = Image(str(IMG_PATH), width=6.9 * inch, height=3.95 * inch)
        story.append(img)
        story.append(
            Paragraph(
                "<i>Figure 1: Annotated system architecture and user-to-response data flow across the four member-owned modules.</i>",
                ParagraphStyle("Caption", parent=body, fontSize=8, alignment=1, textColor=colors.HexColor("#475569")),
            )
        )

    story.append(Paragraph("3.1 Module Interface Descriptions &amp; Dialogue State Design", h2))
    iface_rows = [
        [P("Module File", cell_b), P("Key Public APIs", cell_b), P("Input Contract", cell_b), P("Output Contract", cell_b)],
        [P("bill_calculator.py"), P("load_bills, validate_dataset, calculate_bill, compare_bills, estimate_savings, generate_savings_action_plan, generate_billing_dispute_summary"), P("Customer ID, non-negative finite kWh, bill dicts, dispute reason"), P("Verified breakdown dicts, validation error list, downloadable .md artifact dicts")],
        [P("retriever.py"), P("TariffRetriever.retrieve, retrieve_policy_context"), P("Raw user query string, top_k integer"), P("Ranked policy dicts (doc_id, title, category, content, score)")],
        [P("dialogue_manager.py"), P("create_session, extract_months, detect_savings_request, process_turn, commit_turn"), P("User utterance string, current session state dict"), P("(turn_result, candidate_session) for atomic commit; bounded history (&lt;=20 msgs)")],
        [P("chatbot.py"), P("get_groq_client, build_context, generate_deterministic_response, chat"), P("User utterance, session, injectable LLM client, use_llm flag"), P("(assistant_reply, committed_session) tuple")],
        [P("app.py"), P("Streamlit UI session &amp; render loop"), P("Chat input, customer selector, offline/LLM toggle, demo buttons"), P("Chat view, KPI metrics, breakdown chart, DST inspector, .md downloads")],
    ]
    story.append(make_table(iface_rows, [1.28 * inch, 1.85 * inch, 1.80 * inch, 2.07 * inch]))
    story.append(Spacer(1, 4))
    story.append(
        Paragraph(
            "<b>Dialogue State &amp; Atomicity:</b> Each session tracks <i>customer_id</i>, <i>active_month</i>, <i>comparison_month</i>, <i>simulated_units</i>, <i>simulation_base_month</i>, <i>last_simulation</i>, <i>pending_intent</i>, <i>missing_slots</i>, <i>action_artifacts</i>, and a bounded <i>history</i> window (MAX_HISTORY_TURNS = 10). <i>process_turn()</i> mutates a deep copy (<i>candidate_session</i>); <i>commit_turn()</i> persists state only after response generation succeeds, guaranteeing zero state corruption on Groq API failures.",
            body,
        )
    )

    story.append(Paragraph("3.2 Technology Decision Table", h2))
    tech_rows = [
        [P("Component", cell_b), P("Chosen Technology", cell_b), P("Alternatives", cell_b), P("Justification &amp; Trade-Offs", cell_b)],
        [P("Billing Engine"), P("Pure Python (bill_calculator.py)"), P("LLM arithmetic"), P("Eliminates numerical hallucination; 100% deterministic &amp; testable.")],
        [P("Policy RAG"), P("Field-Weighted BM25F (retriever.py)"), P("FAISS + dense embeddings"), P("Zero download overhead, ~1 ms latency, works offline on BITS Prayogshala; planned for dense hybrid upgrade in Phase II.")],
        [P("Dialogue State"), P("Explicit Python DST (dialogue_manager.py)"), P("Stateless prompt stuffing"), P("Guarantees slot-filling, user corrections, cancel/pivot recovery, negative-number rejection, and atomic rollback on API failures.")],
        [P("LLM Inference"), P("Groq API (openai/gpt-oss-20b, temp=0.2) + Deterministic Fallback"), P("Local Ollama / OpenAI"), P("Fast cloud inference without local GPU; lazy init + fallback ensures 100% offline test reproducibility.")],
        [P("UI &amp; Exports"), P("Streamlit (app.py)"), P("React + FastAPI / CLI"), P("Interactive chat, breakdown bar chart, live DST inspector, and one-click Markdown downloads.")],
    ]
    story.append(make_table(tech_rows, [1.05 * inch, 1.65 * inch, 1.2 * inch, 3.1 * inch]))

    story.append(Paragraph("3.3 Reproducibility &amp; Evaluation Metrics", h2))
    story.append(
        Paragraph(
            "<b>Environment:</b> Python 3.12.10; pinned dependencies in requirements.txt (groq==0.18.0, streamlit==1.43.2, python-dotenv==1.0.1, pytest==8.3.5, truststore==0.10.1); model config via .env.example (GROQ_MODEL=openai/gpt-oss-20b, temperature=0.2, max_completion_tokens=1024). "
            "<b>Metrics Defined:</b> Scenario Pass Rate (100%), Intent &amp; Slot Accuracy (100%), Policy Citation Grounding Rate (100%), Dataset Mathematical Integrity (Valid), and Turn Latency (Mean 1.42 ms offline; live Groq API benchmark supported via <i>python evaluate.py --live</i>).",
            body,
        )
    )

    # 4. Five Working Conversation Transcripts (D3)
    story.append(PageBreak())
    story.append(Paragraph("4. Five Working Conversation Transcripts (Captured via evaluate.py)", h1))
    transcripts = [
        ("Transcript 1 (UC1 — Bill Breakdown):", "User: What is my November electricity bill?<br/>Assistant: Here is your November 2026 synthetic electricity bill (BILL202611): Units Consumed: 350 kWh | Energy Charges (INR 6/kWh): INR 2,100.00 | Fixed Charges: INR 150.00 | Taxes (8% of energy): INR 168.00 | Total Amount Due: INR 2,418.00 (Due: 2026-12-15). Synthetic tariff used for academic demonstration. [POL-003] [POL-005]"),
        ("Transcript 2 (UC2 — Multi-Turn Comparison):", "User: What is my November electricity bill? -&gt; Assistant: [November 2026: 350 kWh, INR 2,418.00]<br/>User: Why is it higher than October?<br/>Assistant: Comparing November 2026 against October 2026: Bill change INR +453.60 (+23.09% increase), Consumption change +70 kWh (Energy +INR 420.00, Taxes +INR 33.60, Fixed unchanged at INR 150.00). [POL-005] [POL-010]"),
        ("Transcript 3 (UC3 — Grounded Policy RAG):", "User: What are fixed charges?<br/>Assistant: Fixed Charges (Connection &amp; Infrastructure Fee) [POL-002]: Cover grid maintenance, meter infrastructure, and account servicing. Under this synthetic tariff, INR 150.00 is billed every month regardless of consumption, including 0 kWh. On November 2026 (BILL202611): Energy INR 2,100.00, Fixed INR 150.00, Taxes INR 168.00, Total INR 2,418.00."),
        ("Transcript 4 (UC4 — Clarification &amp; User Correction):", "User: I want to reduce my electricity consumption -&gt; Assistant: Sure! For your November 2026 bill (350 kWh), how many units (kWh) would you like to reduce consumption by?<br/>User: 50 units -&gt; Assistant: Reducing by 50 kWh (350 -&gt; 300 kWh) lowers the bill to INR 2,094.00 (Savings: INR 324.00 = INR 300.00 energy + INR 24.00 tax). [POL-007] [POL-010]<br/>User: Actually, make that 30 units instead -&gt; Assistant: Updated your simulation: Reducing by 30 kWh (350 -&gt; 320 kWh) lowers the bill to INR 2,223.60 (Savings: INR 194.40). [POL-007] [POL-010]"),
        ("Transcript 5 (UC5 &amp; Negative Edge Cases):", "User: Create a savings action plan to cut 50 units -&gt; Assistant: Generates downloadable Electricity Savings Action Plan (300 kWh, INR 2,094.00, saves INR 324.00, Cooling &amp; Water Heating checklist).<br/>User: What if I reduce consumption by -50 units? -&gt; Assistant: Invalid reduction (-50 kWh). Consumption reduction cannot be negative. [POL-007]<br/>User: What is my December electricity bill? -&gt; Assistant: Data for December is not available in this synthetic dataset. Available months: November 2026, October 2026, September 2026. [POL-010]"),
    ]
    for title_t, text_t in transcripts:
        story.append(Paragraph(f"<b>{title_t}</b><br/>{text_t}", quote))

    # 5. Testing, Results & Limitations (D4)
    story.append(PageBreak())
    story.append(Paragraph("5. Functional Tests, Results &amp; Limitations (D4)", h1))
    story.append(
        Paragraph(
            "All <b>27 automated tests</b> in test_automated.py (pytest/unittest) and all <b>10 evaluation scenarios</b> in evaluate.py pass 100% offline. Representative functional, multi-turn, negative/edge, and fault-injection test cases are summarized below:",
            body,
        )
    )
    test_rows = [
        [P("ID", cell_b), P("Category", cell_b), P("Test Input / Scenario", cell_b), P("Expected Output", cell_b), P("Actual Output", cell_b), P("Status", cell_b)],
        [P("T01"), P("Functional"), P("calculate_bill(350)"), P("Total 2418.0, Tax 168.0"), P("Total 2418.0, Tax 168.0"), P("PASS")],
        [P("T02"), P("Edge"), P("calculate_bill(0)"), P("Total 150.0 (fixed only)"), P("Total 150.0"), P("PASS")],
        [P("T03"), P("Negative"), P("calculate_bill(-10) / bool / NaN"), P("Raise ValueError"), P("ValueError raised"), P("PASS")],
        [P("T04"), P("Integrity"), P("validate_dataset()"), P("0 math, meter, or sync errors"), P("[] (0 errors)"), P("PASS")],
        [P("T05"), P("RAG"), P("retrieve('What are fixed charges?')"), P("Top-1 POL-002"), P("Top-1 POL-002"), P("PASS")],
        [P("T06"), P("DST"), P("Missing slot ('reduce usage' -&gt; '50 units')"), P("Prompts, then 300 kWh / 2094"), P("Exact match"), P("PASS")],
        [P("T07"), P("DST"), P("User correction ('Actually 30 units')"), P("Revises to 320 kWh / 194.40"), P("Exact match"), P("PASS")],
        [P("T08"), P("Negative"), P("Reduce by -50 units &amp; 500 units"), P("Reject with error; state unchanged"), P("Rejected cleanly"), P("PASS")],
        [P("T09"), P("Negative"), P("What is my December bill?"), P("Unavailable + list months"), P("unavailable_data"), P("PASS")],
        [P("T10"), P("Fault"), P("Mocked Groq API failure during turn"), P("Raise ChatbotAPIError; atomic rollback"), P("simulated_units=None"), P("PASS")],
        [P("T11"), P("Edge/NLU"), P("'My bill may be overcharged' vs 'May bill'"), P("Modal 'may' -&gt; dispute; 'May bill' -&gt; unavailable"), P("Exact match"), P("PASS")],
        [P("T12"), P("DST"), P("Cancel / pivot out of pending dispute"), P("Clears pending_intent; 0 tickets created"), P("cancel_pending / POL-002"), P("PASS")],
    ]
    story.append(make_table(test_rows, [0.45 * inch, 0.72 * inch, 1.95 * inch, 1.68 * inch, 1.55 * inch, 0.65 * inch]))

    story.append(Paragraph("5.1 Unsuccessful / Out-of-Scope Scenarios &amp; Resolved Defects", h2))
    story.append(
        Paragraph(
            "<b>Observed Unsuccessful / Out-of-Scope Behavior:</b> Queries requesting unsupported tariff models (e.g., <i>'Calculate my bill under Time-of-Use peak/off-peak slabs'</i>) or complex multi-constraint counterfactuals (e.g., <i>'Keep my bill under INR 1,800 while running AC 2 hours more'</i>) fall outside Phase I's flat-rate deterministic toolset and gracefully fall back to general bill explanation with the synthetic-tariff disclaimer. "
            "<b>Defects Caught &amp; Resolved During Testing:</b> (1) Signed-decimal regex fixed so '-50 units' and '25.5 units' parse accurately; (2) modal verb 'may' disambiguated from month 'May'; (3) post-simulation line-item queries ('What are taxes?') no longer hijacked by prior simulation state; (4) cancel/pivot escape added to pending billing-dispute slot filling.",
            body,
        )
    )

    story.append(Paragraph("5.2 BITS Prayogshala &amp; Streamlit UI Verification Screenshots", h2))
    story.append(
        Paragraph(
            "<i>Verification evidence: 27/27 automated tests passed and 10/10 evaluation scenarios passed; reproducible logs are stored in docs/evidence/. BITS Prayogshala terminal screenshots and Streamlit UI screenshots are attached by the team in the final submission.</i>",
            quote,
        )
    )

    story.append(Paragraph("5.3 Known Limitations &amp; Phase II Extension Plan", h2))
    story.append(
        Paragraph(
            "<b>Limitations:</b> Flat synthetic tariff (no progressive slabs/ToU), lexical BM25F retrieval without dense semantic embeddings, mock-only dispute tickets, and internet/API key requirement for live Groq NLG. "
            "<b>Phase II Roadmap:</b> Extend the same GitHub repository with tiered slab tariffs, PDF bill upload &amp; OCR parsing, native LLM tool-calling + hybrid dense/BM25 RAG, and AgentOps guardrails/telemetry (Course L9-L16).",
            body,
        )
    )

    # 6. Individual Contribution Matrix (D5)
    story.append(Paragraph("6. Individual Contribution Matrix (D5)", h1))
    contrib_rows = [
        [P("Member", cell_b), P("Reg. No.", cell_b), P("Owned Module", cell_b), P("Video Time", cell_b), P("Demonstrated Component", cell_b), P("Repository Evidence", cell_b)],
        [P("Member 1<br/>MALATHI G"), P("2025AA05476"), P("Billing Engine &amp; Dataset"), P("02:00-06:00"), P("App startup, UC1/UC2, dataset validation"), P("bill_calculator.py, electricity_bills.json, [Commit]")],
        [P("Member 2<br/>SARADA PRASAD JENA"), P("2025AA05289"), P("Policy KB &amp; BM25F Retriever"), P("06:00-10:00"), P("UC3, retriever tests, POL-002 citations"), P("retriever.py, tariff_glossary.json, [Commit]")],
        [P("Member 3<br/>SINTHANA DEVI N"), P("2025AA05477"), P("Multi-Turn DST &amp; Groq Orchestrator"), P("10:00-14:00"), P("UC4 clarification, correction, -50/may/cancel fixes"), P("dialogue_manager.py, chatbot.py, [Commit]")],
        [P("Member 4<br/>PEDNEKAR VARSHA RUSHIKUMAR"), P("2025AA05356"), P("Streamlit UI, Tests &amp; Evaluation"), P("14:00-18:00"), P("UC5 downloads, 27 tests, evaluate.py"), P("app.py, test_automated.py, evaluate.py, [Commit]")],
    ]
    story.append(make_table(contrib_rows, [1.10 * inch, 0.92 * inch, 1.25 * inch, 0.78 * inch, 1.50 * inch, 1.45 * inch]))

    # 7. AI Disclosure & References
    story.append(Paragraph("7. Disclosure of AI Assistance &amp; References", h1))
    story.append(
        Paragraph(
            "<b>AI Assistance Disclosure:</b> AI coding assistance was used to audit rubric compliance, refine NLU edge-case regexes, scaffold offline tests, and format report documentation. Every member reviewed, tested, and can independently reproduce and explain their owned module.",
            body,
        )
    )
    story.append(
        Paragraph(
            "<b>References:</b> [1] BITS Pilani WILP, Conversational AI (S1-26_AIMLCZG521) Assignment 1 Specification, 2026. "
            "[2] Robertson &amp; Zaragoza (2009), The Probabilistic Relevance Framework: BM25 and Beyond. "
            "[3] Groq API Documentation (console.groq.com/docs). [4] Streamlit Documentation (docs.streamlit.io).",
            body,
        )
    )

    doc.build(story)
    print(f"Generated PDF report at: {PDF_PATH}")


if __name__ == "__main__":
    build_pdf()
