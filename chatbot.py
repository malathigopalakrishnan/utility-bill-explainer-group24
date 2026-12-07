"""
Groq LLM Orchestration, Grounded Prompt Builder, and Deterministic Fallback
Responder for the Utility Bill Explainer.

Module Owner: Member 3 (Dialogue Manager & LLM Orchestration)
Course: Conversational AI (S1-26_AIMLCZG521) - Group 24
"""

from __future__ import annotations

import json
import logging
import os
import sys
from typing import Any

from bill_calculator import (
    TARIFF_CONFIG,
    compare_bills,
    get_available_months,
    load_bills,
)
from dialogue_manager import (
    commit_turn,
    create_session,
    detect_savings_request,
    process_turn,
)
from retriever import retrieve_policy_context

logger = logging.getLogger(__name__)

DEFAULT_MODEL_NAME = "openai/gpt-oss-20b"
DEFAULT_TEMPERATURE = 0.2
DEFAULT_MAX_COMPLETION_TOKENS = 1024

_SSL_INJECTED = False
_ENV_LOADED = False
_GROQ_CLIENT: Any = None


class ChatbotConfigurationError(RuntimeError):
    """Raised when required LLM configuration (such as GROQ_API_KEY) is missing."""


class ChatbotAPIError(RuntimeError):
    """Raised when the external LLM API call fails."""


def _ensure_environment() -> None:
    """Safely load .env and inject OS SSL certificates on Windows/macOS."""
    global _SSL_INJECTED, _ENV_LOADED

    if not _SSL_INJECTED:
        if sys.platform in {"win32", "darwin"}:
            try:
                import truststore  # type: ignore

                truststore.inject_into_ssl()
            except ImportError:
                logger.debug("truststore not installed; using default SSL context.")
            except Exception as exc:
                logger.warning("Skipping truststore SSL injection: %s", exc)
        _SSL_INJECTED = True

    if not _ENV_LOADED:
        try:
            from dotenv import load_dotenv  # type: ignore

            load_dotenv()
        except ImportError:
            logger.debug("python-dotenv not installed; reading OS environment directly.")
        _ENV_LOADED = True


def get_model_name() -> str:
    """Return configured Groq model identifier."""
    _ensure_environment()
    return os.getenv("GROQ_MODEL", DEFAULT_MODEL_NAME).strip() or DEFAULT_MODEL_NAME


def get_groq_client() -> Any:
    """Lazily initialize and cache the Groq client (never runs at import time)."""
    global _GROQ_CLIENT
    _ensure_environment()

    if _GROQ_CLIENT is not None:
        return _GROQ_CLIENT

    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key or api_key == "your_groq_api_key_here":
        raise ChatbotConfigurationError(
            "GROQ_API_KEY is missing or still set to a placeholder. "
            "Add a valid key to your .env file."
        )

    try:
        from groq import Groq  # type: ignore
    except ImportError as exc:
        raise ChatbotConfigurationError(
            "The 'groq' package is not installed. Run: pip install -r requirements.txt"
        ) from exc

    _GROQ_CLIENT = Groq(api_key=api_key)
    return _GROQ_CLIENT


SYSTEM_PROMPT = """
You are an intelligent conversational AI assistant developed for Group 24's
Utility Bill Explainer project (Conversational AI - S1-26_AIMLCZG521).

Instructions:
1. Answer strictly using the verified Python-calculated electricity bill data
   and retrieved policy passages provided in the context JSON.
2. Never invent consumption values, bill amounts, meter readings, or tariff rates.
3. Never perform independent electricity charge arithmetic; always cite the
   exact Python-calculated figures in `turn_analysis`, `active_bill`,
   `monthly_comparison`, `savings_simulation`, or `last_simulation`.
4. Cite relevant policy document IDs (e.g., [POL-002], [POL-003]) when explaining
   tariff rules or line items.
5. Maintain context across follow-up turns, including clarifying missing
   information and acknowledging user corrections clearly.
6. When `unavailable_month` is present, state clearly that the requested month
   is not in the dataset and list the `available_months`.
7. When `clarification_needed` is present, ask the user for the missing
   information concisely and politely.
8. When explaining cumulative savings, clearly distinguish between additional
   savings from the latest step and total savings relative to the original bill,
   including energy and tax savings if asked.
9. When an `action_artifact` (savings action plan or mock billing review summary)
   is generated, present its key details cleanly and mention that it is ready
   for download.
10. Clearly note that the electricity tariff and bill data are synthetic and
    used for academic demonstration.
11. Keep responses clear, well-structured, and concise.
""".strip()


def process_savings_request(
    user_message: str,
    session: dict[str, Any],
) -> dict[str, Any] | None:
    """
    Backward-compatible helper that runs deterministic savings processing
    and updates `session` in place when a valid simulation is produced.
    """
    turn_result, candidate_session = process_turn(user_message, session)
    sim = turn_result.get("savings_simulation")
    if sim is not None:
        session.clear()
        session.update(candidate_session)
        return sim
    if turn_result.get("clarification_needed"):
        session.clear()
        session.update(candidate_session)
        return {"clarification_needed": turn_result["clarification_needed"]}
    return None


def build_context(
    turn_result: dict[str, Any] | None = None,
    session: dict[str, Any] | None = None,
    policy_passages: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Assemble verified bill, dialogue-state, calculation, and policy context."""
    customer_id = session["customer_id"] if session else "CUST1001"
    data = load_bills(customer_id=customer_id)
    bills = data["bills"]
    default_comparison = compare_bills(bills[0], bills[1]) if len(bills) > 1 else None

    turn_result = turn_result or {}
    return {
        "customer_name": data["customer_name"],
        "customer_id": data["customer_id"],
        "currency": data["currency"],
        "available_months": get_available_months(data),
        "all_bills": bills,
        "active_bill": turn_result.get("active_bill", bills[0]),
        "monthly_comparison": turn_result.get("comparison") or default_comparison,
        "synthetic_tariff": TARIFF_CONFIG,
        "dialogue_state": {
            "active_month": session.get("active_month") if session else bills[0]["billing_month"],
            "simulated_units": session.get("simulated_units") if session else None,
            "simulation_base_month": session.get("simulation_base_month") if session else None,
            "last_simulation": session.get("last_simulation") if session else None,
            "pending_intent": session.get("pending_intent") if session else None,
            "missing_slots": session.get("missing_slots", []) if session else [],
        },
        "turn_analysis": {
            "intent": turn_result.get("intent"),
            "is_correction": turn_result.get("is_correction", False),
            "unavailable_month": turn_result.get("unavailable_month"),
            "savings_simulation": turn_result.get("savings_simulation"),
            "clarification_needed": turn_result.get("clarification_needed"),
            "action_artifact": turn_result.get("action_artifact"),
        },
        "retrieved_policies": policy_passages or [],
    }


def generate_deterministic_response(
    user_message: str,
    context: dict[str, Any],
) -> str:
    """
    Produce a grounded, policy-cited deterministic response directly from
    Python calculations and retrieved glossary passages.

    Used in offline/evaluation mode or as a safe fallback if the LLM returns
    an empty completion.
    """
    turn = context["turn_analysis"]
    intent = turn.get("intent")
    bill = context["active_bill"]
    policies = context.get("retrieved_policies", [])
    citations = " ".join(f"[{p['doc_id']}]" for p in policies[:2])
    citation_suffix = f" {citations}" if citations else ""

    if intent == "unavailable_data":
        missing = turn["unavailable_month"]
        available = ", ".join(context["available_months"])
        return (
            f"Data for **{missing}** is not available in this synthetic dataset. "
            f"Available billing months are: **{available}**. "
            "(Note: This demonstration uses synthetic utility data [POL-010].)"
        )

    if intent == "clarification_request" and turn.get("clarification_needed"):
        return turn["clarification_needed"]["prompt"]

    if intent == "invalid_input" and turn.get("savings_simulation", {}).get("error"):
        return (
            f"{turn['savings_simulation']['error']} "
            "(Synthetic tariff policy [POL-007].)"
        )

    if intent == "reset_simulation" and turn.get("savings_simulation"):
        return (
            f"{turn['savings_simulation']['message']} "
            "You can now start a new savings estimate."
        )

    if intent == "cancel_pending":
        return (
            "Cancelled the pending request. "
            "How else can I help with your electricity bill?"
        )

    if intent in {"savings_simulation", "savings_correction"} and turn.get("savings_simulation"):
        sim = turn["savings_simulation"]
        prefix = "Updated your simulation: " if sim.get("is_correction") else ""
        if sim.get("is_cumulative"):
            body = (
                f"{prefix}Reducing an additional **{sim['reduction_units']} kWh** "
                f"(from {sim['starting_units']} kWh to **{sim['new_units']} kWh**) on your "
                f"**{sim['billing_month']}** bill lowers the estimated bill to "
                f"**INR {sim['estimated_bill']:,.2f}**.\n"
                f"- **Additional savings (this step):** INR {sim['additional_savings']:,.2f} "
                f"(Energy: INR {sim['additional_energy_savings']:,.2f}, Tax: INR {sim['additional_tax_savings']:,.2f})\n"
                f"- **Total savings (vs original INR {sim['original_bill']:,.2f}):** "
                f"**INR {sim['total_savings']:,.2f}** "
                f"(Energy: INR {sim['total_energy_savings']:,.2f}, Tax: INR {sim['total_tax_savings']:,.2f})"
            )
        else:
            body = (
                f"{prefix}Reducing consumption by **{sim['reduction_units']} kWh** "
                f"(from {sim['original_units']} kWh to **{sim['new_units']} kWh**) on your "
                f"**{sim['billing_month']}** bill lowers the estimated bill from "
                f"INR {sim['original_bill']:,.2f} to **INR {sim['estimated_bill']:,.2f}**.\n"
                f"- **Estimated savings:** **INR {sim['total_savings']:,.2f}** "
                f"(Energy: INR {sim['total_energy_savings']:,.2f}, Tax: INR {sim['total_tax_savings']:,.2f})\n"
                f"- **New breakdown:** Energy INR {sim['new_breakdown']['energy_charges']:,.2f}, "
                f"Fixed INR {sim['new_breakdown']['fixed_charges']:,.2f}, "
                f"Taxes INR {sim['new_breakdown']['taxes']:,.2f}"
            )
        return (
            f"{body}\n\n*Calculated using the synthetic residential tariff "
            f"(INR 6/kWh, INR 150 fixed, 8% tax) [POL-007] [POL-010].*"
        )

    if intent in {"action_plan", "billing_dispute"} and turn.get("action_artifact"):
        return turn["action_artifact"]["markdown"]

    if intent == "bill_comparison" and context.get("monthly_comparison"):
        comp = context["monthly_comparison"]
        return (
            f"Comparing **{comp['current_month']}** against **{comp['previous_month']}**:\n"
            f"- **Bill change:** INR {comp['amount_difference']:+,.2f} "
            f"({comp['percentage_change']:+.2f}% {comp['direction']})\n"
            f"- **Consumption change:** {comp['unit_difference']:+} kWh\n"
            f"- **Breakdown of change:** Energy charges INR {comp['energy_difference']:+,.2f}, "
            f"Taxes INR {comp['tax_difference']:+,.2f} (Fixed charge stayed at INR 150.00)\n\n"
            f"Because the synthetic tariff rate is constant, the change is driven directly by consumption.{citation_suffix}"
        )

    # Check if user asked a follow-up specifically about the last simulation's savings breakdown
    last_sim = context["dialogue_state"].get("last_simulation")
    lower_msg = user_message.lower()
    is_sim_followup = last_sim and (
        any(
            phrase in lower_msg
            for phrase in ("that savings", "those savings", "simulation", "simulated", "from that", "that reduction")
        )
        or (
            intent != "line_item_explanation"
            and any(w in lower_msg for w in ("tax", "energy", "breakdown"))
        )
    )
    if is_sim_followup:
        return (
            f"From your latest simulation on **{last_sim['billing_month']}** "
            f"({last_sim['original_units']} kWh -> {last_sim['new_units']} kWh):\n"
            f"- **Total savings:** INR {last_sim['total_savings']:,.2f}\n"
            f"- **Energy savings:** INR {last_sim['total_energy_savings']:,.2f}\n"
            f"- **Tax savings (8% of energy):** INR {last_sim['total_tax_savings']:,.2f}\n"
            f"- **Simulated bill:** INR {last_sim['estimated_bill']:,.2f} [POL-003] [POL-007]"
        )

    if intent == "line_item_explanation" and policies:
        top_policy = policies[0]
        return (
            f"**{top_policy['title']} [{top_policy['doc_id']}]:** {top_policy['content']}\n\n"
            f"On your **{bill['billing_month']}** bill (`{bill['bill_id']}`):\n"
            f"- Consumption: **{bill['units_consumed']} kWh** (Meter: {bill.get('meter_reading_start', 'N/A')} -> {bill.get('meter_reading_end', 'N/A')})\n"
            f"- Energy Charges: **INR {bill['energy_charges']:,.2f}**\n"
            f"- Fixed Charges: **INR {bill['fixed_charges']:,.2f}**\n"
            f"- Taxes (8% of energy): **INR {bill['taxes']:,.2f}**\n"
            f"- **Total Bill:** **INR {bill['total_amount']:,.2f}**"
        )

    return (
        f"Here is your **{bill['billing_month']}** synthetic electricity bill (`{bill['bill_id']}`):\n"
        f"- **Units Consumed:** {bill['units_consumed']} kWh\n"
        f"- **Energy Charges (INR 6/kWh):** INR {bill['energy_charges']:,.2f}\n"
        f"- **Fixed Charges:** INR {bill['fixed_charges']:,.2f}\n"
        f"- **Taxes (8% of energy):** INR {bill['taxes']:,.2f}\n"
        f"- **Total Amount Due:** **INR {bill['total_amount']:,.2f}** (Due: {bill.get('due_date', 'N/A')})\n\n"
        f"*Synthetic tariff used for academic demonstration.{citation_suffix}*"
    )


def chat(
    user_message: str,
    session: dict[str, Any] | None = None,
    *,
    client: Any = None,
    use_llm: bool = True,
) -> tuple[str, dict[str, Any]]:
    """
    Process a user turn through Dialogue State Tracking, BM25 policy retrieval,
    and Groq LLM generation (or deterministic fallback), returning
    `(assistant_reply, updated_session)`.

    State is committed atomically ONLY after a reply is produced.
    """
    if session is None:
        session = create_session()

    cleaned_message = (user_message or "").strip()
    if not cleaned_message:
        return (
            "Please enter a question about your electricity bill, line items, or potential savings.",
            session,
        )

    # Step 1: Deterministic NLU, Dialogue State Tracking & Billing Calculations
    turn_result, candidate_session = process_turn(cleaned_message, session)

    # Step 2: Retrieve relevant synthetic tariff policy passages (BM25 RAG)
    policy_passages = retrieve_policy_context(cleaned_message, top_k=3)

    # Step 3: Build verified context payload
    context = build_context(
        turn_result=turn_result,
        session=candidate_session,
        policy_passages=policy_passages,
    )

    # Step 4: Generate response (Groq LLM or offline deterministic mode)
    if not use_llm:
        answer = generate_deterministic_response(cleaned_message, context)
    else:
        llm_client = client if client is not None else get_groq_client()
        model_name = get_model_name()
        try:
            raw_temp = os.getenv("GROQ_TEMPERATURE", "").strip()
            temperature = float(raw_temp) if raw_temp else DEFAULT_TEMPERATURE
            raw_max_tokens = os.getenv("GROQ_MAX_TOKENS", "").strip()
            max_tokens = int(raw_max_tokens) if raw_max_tokens else DEFAULT_MAX_COMPLETION_TOKENS
        except ValueError as exc:
            raise ChatbotConfigurationError(
                "Invalid GROQ_TEMPERATURE or GROQ_MAX_TOKENS in environment configuration."
            ) from exc

        messages = [
            {
                "role": "system",
                "content": (
                    SYSTEM_PROMPT
                    + "\n\nVerified electricity bill and policy context (JSON):\n"
                    + json.dumps(context, indent=2)
                ),
            }
        ]
        messages.extend(session.get("history", []))
        messages.append({"role": "user", "content": cleaned_message})

        try:
            response = llm_client.chat.completions.create(
                model=model_name,
                messages=messages,
                temperature=temperature,
                max_completion_tokens=max_tokens,
            )
        except Exception as exc:
            logger.error("Groq completion request failed: %s", type(exc).__name__)
            raise ChatbotAPIError(
                f"LLM inference request failed ({type(exc).__name__})."
            ) from exc

        choice = response.choices[0] if getattr(response, "choices", None) else None
        answer = (
            choice.message.content.strip()
            if choice and getattr(choice.message, "content", None)
            else ""
        )

        if not answer:
            logger.warning(
                "LLM returned empty content (finish_reason=%s); using deterministic fallback.",
                getattr(choice, "finish_reason", "unknown"),
            )
            answer = generate_deterministic_response(cleaned_message, context)

    # Step 5: Atomically commit updated session state and bounded history
    committed_session = commit_turn(candidate_session, cleaned_message, answer)
    return answer, committed_session


__all__ = [
    "ChatbotAPIError",
    "ChatbotConfigurationError",
    "SYSTEM_PROMPT",
    "build_context",
    "chat",
    "create_session",
    "detect_savings_request",
    "generate_deterministic_response",
    "get_groq_client",
    "get_model_name",
    "process_savings_request",
]
