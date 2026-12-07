"""
Streamlit Conversational UI for Group 24: Intelligent Utility Bill Explainer.

Module Owner: Member 4 (Streamlit UI, Automated Tests & Evaluation Harness)
Course: Conversational AI (S1-26_AIMLCZG521) - Group 24
"""

from __future__ import annotations

import logging
import streamlit as st

from bill_calculator import (
    compare_bills,
    generate_savings_action_plan,
    get_bill_by_month,
    list_customers,
    load_bills,
)
from chatbot import (
    ChatbotAPIError,
    ChatbotConfigurationError,
    chat,
    create_session,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

st.set_page_config(
    page_title="Utility Bill Explainer — Group 24",
    page_icon="⚡",
    layout="wide",
)

# --------------------------------------------------
# Session Initialization
# --------------------------------------------------
if "selected_customer" not in st.session_state:
    st.session_state.selected_customer = "CUST1001"

if "chat_session" not in st.session_state:
    st.session_state.chat_session = create_session(st.session_state.selected_customer)

if "messages" not in st.session_state:
    st.session_state.messages = []

if "use_llm" not in st.session_state:
    st.session_state.use_llm = True

# --------------------------------------------------
# Load Selected Customer & Bills
# --------------------------------------------------
customers = list_customers()
customer_options = {
    f"{c['customer_name']} ({c['customer_id']})": c["customer_id"]
    for c in customers
}

with st.sidebar:
    st.header("Customer & Mode")

    selected_label = st.selectbox(
        "Synthetic Customer Profile",
        options=list(customer_options.keys()),
        index=list(customer_options.values()).index(st.session_state.selected_customer),
    )
    chosen_cid = customer_options[selected_label]
    if chosen_cid != st.session_state.selected_customer:
        st.session_state.selected_customer = chosen_cid
        st.session_state.chat_session = create_session(chosen_cid)
        st.session_state.messages = []
        st.rerun()

    st.session_state.use_llm = st.toggle(
        "Use Groq LLM (off = deterministic offline mode)",
        value=st.session_state.use_llm,
    )

    data = load_bills(customer_id=st.session_state.selected_customer)
    bills = data["bills"]
    active_month = st.session_state.chat_session.get("active_month") or bills[0]["billing_month"]
    current = get_bill_by_month(data, active_month) or bills[0]
    current_idx = next(
        (i for i, b in enumerate(bills) if b["billing_month"] == current["billing_month"]),
        0,
    )
    previous = bills[current_idx + 1] if current_idx + 1 < len(bills) else None
    comparison = compare_bills(current, previous) if previous else None

    st.divider()
    st.header("Bill Overview")
    st.write(f"**Customer:** {data['customer_name']} (`{data['customer_id']}`)")
    st.write(f"**Active Month:** {current['billing_month']} (`{current['bill_id']}`)")

    st.metric("Total Bill", f"₹{current['total_amount']:,.2f}")
    st.metric("Consumption", f"{current['units_consumed']} kWh")
    if comparison:
        st.metric(
            f"Change vs {comparison['previous_month']}",
            f"₹{comparison['amount_difference']:+,.2f}",
            delta=f"{comparison['percentage_change']:+.2f}%",
            delta_color="inverse",
        )

    st.caption("Charge Breakdown (INR)")
    st.bar_chart(
        {
            "Amount (INR)": {
                "Energy": current["energy_charges"],
                "Fixed": current["fixed_charges"],
                "Taxes": current["taxes"],
            }
        }
    )

    st.divider()
    with st.expander("Dialogue State Inspector", expanded=False):
        sess = st.session_state.chat_session
        st.json(
            {
                "active_month": sess.get("active_month"),
                "simulated_units": sess.get("simulated_units"),
                "pending_intent": sess.get("pending_intent"),
                "missing_slots": sess.get("missing_slots"),
                "last_intent": sess.get("last_intent"),
                "turn_count": sess.get("turn_count"),
            }
        )

    st.subheader("Actionable Exports")
    artifacts = st.session_state.chat_session.get("action_artifacts", [])
    if artifacts:
        latest_artifact = artifacts[-1]
        st.download_button(
            label=f"⬇️ Download {latest_artifact['artifact_type'].replace('_', ' ').title()}",
            data=latest_artifact["markdown"],
            file_name=latest_artifact["filename"],
            mime="text/markdown",
            use_container_width=True,
        )
    else:
        quick_plan = generate_savings_action_plan(data, current)
        st.download_button(
            label="⬇️ Download Sample Savings Plan (.md)",
            data=quick_plan["markdown"],
            file_name=quick_plan["filename"],
            mime="text/markdown",
            use_container_width=True,
        )

    st.divider()
    if st.button("🔄 Reset Conversation", use_container_width=True):
        st.session_state.chat_session = create_session(st.session_state.selected_customer)
        st.session_state.messages = []
        st.rerun()

# --------------------------------------------------
# Main Chat Area
# --------------------------------------------------
st.title("⚡ Intelligent Utility Bill Explainer")
st.caption(
    "Group 24 | Conversational AI (S1-26_AIMLCZG521) — Phase I | "
    "Hybrid Deterministic Billing Engine + BM25 Policy RAG + Multi-Turn DST"
)

st.info(
    "Academic demonstration only. All electricity bills, customer profiles, and tariff "
    "rates (₹6/kWh, ₹150 fixed charge, 8% tax on energy charges) are synthetic."
)

# Quick demo buttons arranged in two clean rows covering all 5 core use cases + edge cases
demo_rows = [
    [
        "What is my November electricity bill?",
        "Why is it higher than October?",
        "What are fixed charges?",
        "I want to reduce my electricity usage",
    ],
    [
        "Reduce consumption by 50 units",
        "Actually, make that 30 units",
        "Create a savings action plan",
        "What is my December bill?",
    ],
]

selected_demo_prompt = None
for row_idx, row_prompts in enumerate(demo_rows):
    cols = st.columns(len(row_prompts))
    for col_idx, (col, label) in enumerate(zip(cols, row_prompts)):
        if col.button(label, key=f"demo_{row_idx}_{col_idx}", use_container_width=True):
            selected_demo_prompt = label

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

prompt = st.chat_input("Ask about bill charges, comparisons, savings, or review tickets...")
if selected_demo_prompt and not prompt:
    prompt = selected_demo_prompt

if prompt:
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Analyzing your electricity bill and tariff policies..."):
            try:
                answer, updated_session = chat(
                    prompt,
                    st.session_state.chat_session,
                    use_llm=st.session_state.use_llm,
                )
                st.session_state.chat_session = updated_session
                st.session_state.messages.append({"role": "user", "content": prompt})
                st.session_state.messages.append({"role": "assistant", "content": answer})
                st.markdown(answer)
            except ChatbotConfigurationError as exc:
                logger.error("Configuration error: %s", exc)
                st.error(
                    f"Configuration issue: {exc} "
                    "You can also toggle off 'Use Groq LLM' in the sidebar to run in offline deterministic mode."
                )
            except ChatbotAPIError as exc:
                logger.error("Groq API error: %s", exc)
                st.error(
                    "Unable to reach the Groq API right now (check internet connectivity, "
                    "API key validity, or rate limits). Your conversation state was preserved."
                )
            except Exception as exc:
                logger.exception("Unexpected application error: %s", exc)
                st.error(
                    "An unexpected application error occurred while processing your request. "
                    "Please try again or reset the conversation."
                )
