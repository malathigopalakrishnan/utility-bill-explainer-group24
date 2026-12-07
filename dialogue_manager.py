"""
Multi-Turn Dialogue State Tracker (DST), Intent & Entity Parser,
Slot-Filling Clarifier, and User-Correction Handler.

Module Owner: Member 3 (Dialogue Manager & Multi-Turn State)
Course: Conversational AI (S1-26_AIMLCZG521) - Group 24
"""

from __future__ import annotations

import copy
import re
from typing import Any

from bill_calculator import (
    calculate_bill,
    compare_bills,
    estimate_savings,
    generate_billing_dispute_summary,
    generate_savings_action_plan,
    get_available_months,
    get_bill_by_month,
    load_bills,
)

MAX_HISTORY_TURNS = 10

MONTH_NAMES = {
    "january": "January",
    "jan": "January",
    "february": "February",
    "feb": "February",
    "march": "March",
    "mar": "March",
    "april": "April",
    "apr": "April",
    "may": "May",
    "june": "June",
    "jun": "June",
    "july": "July",
    "jul": "July",
    "august": "August",
    "aug": "August",
    "september": "September",
    "sep": "September",
    "sept": "September",
    "october": "October",
    "oct": "October",
    "november": "November",
    "nov": "November",
    "december": "December",
    "dec": "December",
}

REDUCTION_VERB_RE = re.compile(
    r"\b(?:reduce|reducing|reduced|decrease|decreasing|cut|cutting|lower|lowering|trim)\b",
    re.IGNORECASE,
)

CORRECTION_CUE_RE = re.compile(
    r"\b(?:actually|instead|sorry|correction|meant|make\s+that|change\s+(?:it|that)\s+to|wait|no,?\s*(?:use|check|make|i\s+meant))\b",
    re.IGNORECASE,
)

CUMULATIVE_CUE_RE = re.compile(
    r"\b(?:another|additional|further)\b|\bmore\s+(?:units?|kwh)\b|\b(?:reduce|cut|decrease|lower)\s+.*?\bmore\b",
    re.IGNORECASE,
)

TARGET_USAGE_RE = re.compile(
    r"\b(?:if\s+i\s+(?:only\s+)?use(?:d)?|target(?:\s+of)?|down\s+to|drop\s+to|keep\s+(?:it|usage)\s+at|usage\s+(?:is|were|of))\s+(-?\d+(?:\.\d+)?)\s*(?:units?|kwh)?\b",
    re.IGNORECASE,
)

NUMBER_WITH_UNIT_RE = re.compile(
    r"(?<![.\d])(-?\d+(?:\.\d+)?)\s*(?:units?|kwh)\b",
    re.IGNORECASE,
)

STANDALONE_NUMBER_RE = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*(?:units?|kwh)?\s*[.?!]?\s*$", re.IGNORECASE)

RESET_SIM_RE = re.compile(
    r"\b(?:reset|clear|undo|cancel)\b.*\b(?:simulation|savings|reduction|estimate)\b",
    re.IGNORECASE,
)

ACTION_PLAN_RE = re.compile(
    r"\b(?:action\s+plan|savings?\s+plan|tips?|how\s+can\s+i\s+(?:save|reduce|lower)|checklist|recommendations?)\b",
    re.IGNORECASE,
)

DISPUTE_RE = re.compile(
    r"\b(?:dispute|complaint|overcharged|billing\s+error|review\s+(?:ticket|summary|request)|report\s+(?:a\s+)?(?:problem|error|issue))\b",
    re.IGNORECASE,
)

COMPARE_RE = re.compile(
    r"\b(?:compare|comparison|higher|lower|increase|increased|decrease|decreased|difference|change|versus|vs\.?|why\s+is\s+it\s+(?:more|higher|less))\b",
    re.IGNORECASE,
)

LINE_ITEM_RE = re.compile(
    r"\b(?:fixed\s+charges?|energy\s+charges?|tax(?:es)?|duty|meter\s+readings?|tariff|rate|breakdown|due\s+date)\b",
    re.IGNORECASE,
)

CANCEL_PENDING_RE = re.compile(
    r"\b(?:cancel|never\s*mind|nevermind|stop|abort|forget\s+it|exit)\b",
    re.IGNORECASE,
)

MAY_AS_MONTH_RE = re.compile(
    r"(?:\b(?:in|for|of|from|than|vs\.?|versus|during|between|month\s+of)\s+may\b"
    r"|\bmay\s+(?:bill|electricity|usage|consumption|charges?|statement|20\d{2})\b)",
    re.IGNORECASE,
)


def create_session(customer_id: str = "CUST1001") -> dict[str, Any]:
    """Create a fresh structured multi-turn conversation session."""
    data = load_bills(customer_id=customer_id)
    bills = data.get("bills", [])
    default_month = bills[0]["billing_month"] if bills else None
    previous_month = bills[1]["billing_month"] if len(bills) > 1 else None

    return {
        "customer_id": data["customer_id"],
        "active_month": default_month,
        "comparison_month": previous_month,
        "simulated_units": None,
        "simulation_base_month": None,
        "last_simulation": None,
        "pending_intent": None,
        "missing_slots": [],
        "last_intent": None,
        "turn_count": 0,
        "history": [],
        "action_artifacts": [],
    }


def extract_months(user_message: str) -> list[str]:
    """Extract canonical month names mentioned in the user message in order."""
    found: list[str] = []
    may_is_month = bool(MAY_AS_MONTH_RE.search(user_message))
    for match in re.finditer(r"\b([a-zA-Z]+)\b", user_message):
        token = match.group(1).lower()
        if token == "may" and not may_is_month:
            continue
        if token in MONTH_NAMES:
            canonical = MONTH_NAMES[token]
            if canonical not in found:
                found.append(canonical)
    return found


def extract_unit_number(user_message: str, allow_standalone: bool = False) -> float | None:
    """
    Extract a signed numeric value (supports negatives and decimals)
    attached to units/kWh, or standalone when answering a slot prompt.
    """
    unit_match = NUMBER_WITH_UNIT_RE.search(user_message)
    if unit_match:
        return float(unit_match.group(1))

    if allow_standalone:
        standalone = STANDALONE_NUMBER_RE.match(user_message)
        if standalone:
            return float(standalone.group(1))

        # Also handle correction phrases like "actually make that 30"
        corr_num = re.search(
            r"\b(?:actually|meant|make\s+that|change\s+(?:it|that)\s+to|try|use)\s+(?:by\s+)?(-?\d+(?:\.\d+)?)\b",
            user_message,
            re.IGNORECASE,
        )
        if corr_num:
            return float(corr_num.group(1))

    return None


def detect_savings_request(
    user_message: str,
    pending_intent: str | None = None,
    has_prior_simulation: bool = False,
) -> dict[str, Any] | None:
    """
    Parse consumption-reduction, target-usage, cumulative-reduction,
    missing-unit savings, or user-correction requests.

    Returns a structured dict or None if not a savings/simulation turn.
    """
    text = user_message.strip()
    lower = text.lower()

    if RESET_SIM_RE.search(text):
        return {"mode": "reset"}

    is_correction = bool(CORRECTION_CUE_RE.search(text))

    # 1. Target consumption phrasing ("What if I only use 280 units?")
    target_match = TARGET_USAGE_RE.search(text)
    if target_match:
        target_units = float(target_match.group(1))
        return {
            "mode": "target",
            "target_units": target_units,
            "is_additional": False,
            "is_correction": is_correction,
        }

    # 2. Avoid false positive on past comparison questions ("Why did I save 70 units in October?")
    if re.search(r"\bwhy\s+did\s+i\s+save\b", lower):
        return None

    has_reduction_verb = bool(REDUCTION_VERB_RE.search(text)) or bool(
        re.search(r"\b(?:what\s+if|suppose|if)\b.*\bsav(?:e|ing)\b", lower)
    )
    is_additional = bool(CUMULATIVE_CUE_RE.search(text))

    # 3. Follow-up answering a pending savings slot or correcting a prior simulation
    allow_standalone = (
        pending_intent == "savings_simulation"
        or (is_correction and has_prior_simulation)
    )

    if has_reduction_verb or allow_standalone or (is_additional and has_prior_simulation):
        number = extract_unit_number(text, allow_standalone=allow_standalone)
        if number is not None:
            # A correction replaces the prior simulation instead of stacking on it
            if is_correction and not re.search(r"\b(another|additional|further)\b", lower):
                is_additional = False
            return {
                "mode": "reduction",
                "reduction": int(number) if number.is_integer() else number,
                "is_additional": is_additional,
                "is_correction": is_correction,
            }

        # User asked to reduce consumption but omitted the unit amount -> missing slot!
        if has_reduction_verb and not ACTION_PLAN_RE.search(text):
            return {
                "mode": "missing_units",
                "is_additional": is_additional,
                "is_correction": is_correction,
            }

    return None


def _resolve_bill_for_turn(
    customer_data: dict[str, Any],
    mentioned_months: list[str],
    active_month: str | None,
) -> tuple[dict[str, Any] | None, str | None]:
    """
    Resolve target bill and detect unavailable months (e.g., December).
    Returns (resolved_bill, unavailable_month_name).
    """
    if mentioned_months:
        first_month = mentioned_months[0]
        bill = get_bill_by_month(customer_data, first_month)
        if bill is None:
            return None, first_month
        return bill, None

    bill = get_bill_by_month(customer_data, active_month) or customer_data["bills"][0]
    return bill, None


def process_turn(
    user_message: str,
    session: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """
    Execute deterministic NLU, Dialogue State Tracking, and backend calculations
    on a copy of `session`.

    Returns `(turn_result, candidate_session)`. The caller commits
    `candidate_session` only after response generation succeeds (atomic state).
    """
    candidate = copy.deepcopy(session)
    customer_data = load_bills(customer_id=candidate["customer_id"])
    available_months = get_available_months(customer_data)

    mentioned_months = extract_months(user_message)
    is_correction = bool(CORRECTION_CUE_RE.search(user_message))

    # Resolve target bill & check for unavailable months
    target_bill, unavailable_month = _resolve_bill_for_turn(
        customer_data, mentioned_months, candidate.get("active_month")
    )

    if unavailable_month is not None:
        candidate["pending_intent"] = None
        candidate["missing_slots"] = []
        candidate["last_intent"] = "unavailable_data"
        return (
            {
                "intent": "unavailable_data",
                "unavailable_month": unavailable_month,
                "available_months": available_months,
                "active_bill": get_bill_by_month(customer_data, candidate.get("active_month")),
                "comparison": None,
                "savings_simulation": None,
                "clarification_needed": None,
                "action_artifact": None,
                "is_correction": is_correction,
            },
            candidate,
        )

    assert target_bill is not None
    prior_active_month = candidate.get("active_month")
    is_relative_compare_to_other_month = (
        bool(COMPARE_RE.search(user_message))
        and len(mentioned_months) == 1
        and prior_active_month is not None
        and target_bill["billing_month"] != prior_active_month
    )

    # Update active month unless the user is comparing the current active month
    # against another month (e.g., "Why is it higher than October?").
    if mentioned_months and not is_relative_compare_to_other_month:
        candidate["active_month"] = target_bill["billing_month"]
        if len(mentioned_months) >= 2:
            second_bill = get_bill_by_month(customer_data, mentioned_months[1])
            if second_bill is None:
                candidate["last_intent"] = "unavailable_data"
                return (
                    {
                        "intent": "unavailable_data",
                        "unavailable_month": mentioned_months[1],
                        "available_months": available_months,
                        "active_bill": target_bill,
                        "comparison": None,
                        "savings_simulation": None,
                        "clarification_needed": None,
                        "action_artifact": None,
                        "is_correction": is_correction,
                    },
                    candidate,
                )
            candidate["comparison_month"] = second_bill["billing_month"]
    elif is_relative_compare_to_other_month:
        candidate["comparison_month"] = target_bill["billing_month"]
        target_bill = get_bill_by_month(customer_data, prior_active_month) or target_bill

    # 1. Pending billing dispute follow-up (user supplying missing dispute reason)
    if candidate.get("pending_intent") == "billing_dispute" and not DISPUTE_RE.search(user_message):
        if CANCEL_PENDING_RE.search(user_message):
            candidate["pending_intent"] = None
            candidate["missing_slots"] = []
            candidate["last_intent"] = "cancel_pending"
            return (
                {
                    "intent": "cancel_pending",
                    "active_bill": target_bill,
                    "comparison": None,
                    "savings_simulation": None,
                    "clarification_needed": None,
                    "action_artifact": None,
                    "is_correction": True,
                },
                candidate,
            )

        # Allow the user to pivot cleanly to another explicit intent instead of
        # blindly recording an unrelated question as a dispute reason.
        is_explicit_pivot = bool(
            ACTION_PLAN_RE.search(user_message)
            or COMPARE_RE.search(user_message)
            or LINE_ITEM_RE.search(user_message)
            or RESET_SIM_RE.search(user_message)
            or (mentioned_months and re.search(r"\bbill\b", user_message, re.IGNORECASE))
            or detect_savings_request(
                user_message,
                pending_intent=None,
                has_prior_simulation=candidate.get("simulated_units") is not None,
            )
            is not None
        )
        if not is_explicit_pivot:
            artifact = generate_billing_dispute_summary(
                customer_data, target_bill, reason=user_message.strip()
            )
            candidate["pending_intent"] = None
            candidate["missing_slots"] = []
            candidate["last_intent"] = "billing_dispute"
            candidate["action_artifacts"].append(artifact)
            return (
                {
                    "intent": "billing_dispute",
                    "active_bill": target_bill,
                    "comparison": None,
                    "savings_simulation": None,
                    "clarification_needed": None,
                    "action_artifact": artifact,
                    "is_correction": is_correction,
                },
                candidate,
            )
        candidate["pending_intent"] = None
        candidate["missing_slots"] = []

    # 2. Billing dispute request
    if DISPUTE_RE.search(user_message):
        reason_match = re.search(
            r"\b(?:because|since|reason[:\s]+|about|for)\s+(.+)$",
            user_message,
            re.IGNORECASE,
        )
        if reason_match and len(reason_match.group(1).strip()) >= 5:
            artifact = generate_billing_dispute_summary(
                customer_data, target_bill, reason=reason_match.group(1).strip()
            )
            candidate["pending_intent"] = None
            candidate["missing_slots"] = []
            candidate["last_intent"] = "billing_dispute"
            candidate["action_artifacts"].append(artifact)
            return (
                {
                    "intent": "billing_dispute",
                    "active_bill": target_bill,
                    "comparison": None,
                    "savings_simulation": None,
                    "clarification_needed": None,
                    "action_artifact": artifact,
                    "is_correction": is_correction,
                },
                candidate,
            )

        candidate["pending_intent"] = "billing_dispute"
        candidate["missing_slots"] = ["dispute_reason"]
        candidate["last_intent"] = "clarification_request"
        return (
            {
                "intent": "clarification_request",
                "active_bill": target_bill,
                "comparison": None,
                "savings_simulation": None,
                "clarification_needed": {
                    "pending_intent": "billing_dispute",
                    "missing_slots": ["dispute_reason"],
                    "prompt": (
                        f"I can prepare a Billing Review Summary for your {target_bill['billing_month']} "
                        f"bill (`{target_bill['bill_id']}`). What specific issue or discrepancy would you "
                        "like to report (for example, suspected meter-reading error or unexpected jump)?"
                    ),
                },
                "action_artifact": None,
                "is_correction": is_correction,
            },
            candidate,
        )

    # 3. Actionable savings plan request
    if ACTION_PLAN_RE.search(user_message):
        explicit_units = extract_unit_number(user_message, allow_standalone=False)
        if explicit_units is not None and (explicit_units <= 0 or explicit_units > target_bill["units_consumed"]):
            candidate["last_intent"] = "invalid_input"
            return (
                {
                    "intent": "invalid_input",
                    "active_bill": target_bill,
                    "comparison": None,
                    "savings_simulation": {
                        "error": (
                            f"Invalid target reduction ({explicit_units} kWh). "
                            f"Please specify a value between 1 and {target_bill['units_consumed']} kWh."
                        )
                    },
                    "clarification_needed": None,
                    "action_artifact": None,
                    "is_correction": is_correction,
                },
                candidate,
            )

        artifact = generate_savings_action_plan(
            customer_data,
            target_bill,
            target_reduction=explicit_units,
        )
        candidate["pending_intent"] = None
        candidate["missing_slots"] = []
        candidate["last_intent"] = "action_plan"
        candidate["action_artifacts"].append(artifact)
        return (
            {
                "intent": "action_plan",
                "active_bill": target_bill,
                "comparison": None,
                "savings_simulation": None,
                "clarification_needed": None,
                "action_artifact": artifact,
                "is_correction": is_correction,
            },
            candidate,
        )

    # 4. Savings simulation / missing-units clarification / user correction / reset
    savings_req = detect_savings_request(
        user_message,
        pending_intent=candidate.get("pending_intent"),
        has_prior_simulation=candidate.get("simulated_units") is not None,
    )

    if savings_req is not None:
        mode = savings_req["mode"]

        if mode == "reset":
            candidate["simulated_units"] = None
            candidate["simulation_base_month"] = None
            candidate["last_simulation"] = None
            candidate["pending_intent"] = None
            candidate["missing_slots"] = []
            candidate["last_intent"] = "reset_simulation"
            return (
                {
                    "intent": "reset_simulation",
                    "active_bill": target_bill,
                    "comparison": None,
                    "savings_simulation": {
                        "reset": True,
                        "message": f"Simulation reset to your actual {target_bill['billing_month']} usage ({target_bill['units_consumed']} kWh).",
                    },
                    "clarification_needed": None,
                    "action_artifact": None,
                    "is_correction": True,
                },
                candidate,
            )

        if mode == "missing_units":
            candidate["pending_intent"] = "savings_simulation"
            candidate["missing_slots"] = ["reduction_units"]
            candidate["last_intent"] = "clarification_request"
            return (
                {
                    "intent": "clarification_request",
                    "active_bill": target_bill,
                    "comparison": None,
                    "savings_simulation": None,
                    "clarification_needed": {
                        "pending_intent": "savings_simulation",
                        "missing_slots": ["reduction_units"],
                        "prompt": (
                            f"Sure! For your {target_bill['billing_month']} bill "
                            f"({target_bill['units_consumed']} kWh), how many units (kWh) "
                            "would you like to reduce consumption by?"
                        ),
                    },
                    "action_artifact": None,
                    "is_correction": is_correction,
                },
                candidate,
            )

        original_units = target_bill["units_consumed"]

        if mode == "target":
            target_units = savings_req["target_units"]
            if target_units < 0 or target_units > original_units:
                candidate["last_intent"] = "invalid_input"
                return (
                    {
                        "intent": "invalid_input",
                        "active_bill": target_bill,
                        "comparison": None,
                        "savings_simulation": {
                            "error": (
                                f"Invalid target consumption ({target_units} kWh). "
                                f"For {target_bill['billing_month']}, target usage must be between 0 and {original_units} kWh."
                            )
                        },
                        "clarification_needed": None,
                        "action_artifact": None,
                        "is_correction": savings_req["is_correction"],
                    },
                    candidate,
                )
            starting_units = original_units
            reduction = round(original_units - target_units, 2)
            if reduction % 1 == 0:
                reduction = int(reduction)
        else:
            reduction = savings_req["reduction"]
            same_month = candidate.get("simulation_base_month") == target_bill["billing_month"]
            if (
                savings_req["is_additional"]
                and candidate.get("simulated_units") is not None
                and same_month
            ):
                starting_units = candidate["simulated_units"]
            else:
                starting_units = original_units

            if reduction <= 0 or reduction > starting_units:
                candidate["last_intent"] = "invalid_input"
                if reduction < 0:
                    err_msg = (
                        f"Invalid reduction ({reduction} kWh). Consumption reduction cannot be negative."
                    )
                elif reduction == 0:
                    err_msg = "A 0 kWh reduction does not change your bill. Please enter a positive number of units."
                else:
                    err_msg = (
                        f"Invalid reduction ({reduction} kWh). The requested reduction exceeds "
                        f"the available consumption of {starting_units} kWh for {target_bill['billing_month']}."
                    )
                return (
                    {
                        "intent": "invalid_input",
                        "active_bill": target_bill,
                        "comparison": None,
                        "savings_simulation": {"error": err_msg},
                        "clarification_needed": None,
                        "action_artifact": None,
                        "is_correction": savings_req["is_correction"],
                    },
                    candidate,
                )

        original_calc = calculate_bill(original_units)
        starting_calc = calculate_bill(starting_units)
        savings_result = estimate_savings(starting_units, reduction)
        new_units = savings_result["new_units"]
        new_calc = savings_result["new_breakdown"]

        total_savings = round(
            original_calc["total_amount"] - new_calc["total_amount"], 2
        )
        total_energy_savings = round(
            original_calc["energy_charges"] - new_calc["energy_charges"], 2
        )
        total_tax_savings = round(
            original_calc["taxes"] - new_calc["taxes"], 2
        )

        sim_payload = {
            "billing_month": target_bill["billing_month"],
            "original_units": original_units,
            "starting_units": starting_units,
            "reduction_units": savings_result["reduction_units"],
            "new_units": new_units,
            "original_bill": original_calc["total_amount"],
            "starting_bill": starting_calc["total_amount"],
            "estimated_bill": new_calc["total_amount"],
            "new_breakdown": new_calc,
            "additional_savings": savings_result["savings"],
            "additional_energy_savings": savings_result["energy_savings"],
            "additional_tax_savings": savings_result["tax_savings"],
            "total_savings": total_savings,
            "total_energy_savings": total_energy_savings,
            "total_tax_savings": total_tax_savings,
            "is_cumulative": starting_units != original_units,
            "is_correction": savings_req["is_correction"],
        }

        candidate["simulated_units"] = new_units
        candidate["simulation_base_month"] = target_bill["billing_month"]
        candidate["last_simulation"] = sim_payload
        candidate["pending_intent"] = None
        candidate["missing_slots"] = []
        candidate["last_intent"] = (
            "savings_correction" if savings_req["is_correction"] else "savings_simulation"
        )

        return (
            {
                "intent": candidate["last_intent"],
                "active_bill": target_bill,
                "comparison": None,
                "savings_simulation": sim_payload,
                "clarification_needed": None,
                "action_artifact": None,
                "is_correction": savings_req["is_correction"],
            },
            candidate,
        )

    # 5. Month-over-month comparison
    comparison = None
    intent = "bill_explanation"
    if COMPARE_RE.search(user_message) or len(mentioned_months) >= 2:
        intent = "bill_comparison"
        bills = customer_data["bills"]
        if len(mentioned_months) >= 2:
            bill_a = get_bill_by_month(customer_data, mentioned_months[0])
            bill_b = get_bill_by_month(customer_data, mentioned_months[1])
            if bill_a and bill_b:
                comparison = compare_bills(bill_a, bill_b)
        elif is_relative_compare_to_other_month:
            other_bill = get_bill_by_month(customer_data, mentioned_months[0])
            if other_bill:
                comparison = compare_bills(target_bill, other_bill)
        else:
            # Compare active bill against the next chronologically older bill
            idx = next(
                (i for i, b in enumerate(bills) if b["billing_month"] == target_bill["billing_month"]),
                0,
            )
            if idx + 1 < len(bills):
                comparison = compare_bills(bills[idx], bills[idx + 1])
            elif len(bills) > 1:
                comparison = compare_bills(bills[0], bills[1])
    elif LINE_ITEM_RE.search(user_message):
        intent = "line_item_explanation"

    candidate["pending_intent"] = None
    candidate["missing_slots"] = []
    candidate["last_intent"] = intent

    return (
        {
            "intent": intent,
            "active_bill": target_bill,
            "comparison": comparison,
            "savings_simulation": None,
            "clarification_needed": None,
            "action_artifact": None,
            "is_correction": is_correction,
        },
        candidate,
    )


def commit_turn(
    candidate_session: dict[str, Any],
    user_message: str,
    assistant_response: str,
) -> dict[str, Any]:
    """Commit conversation history with bounded context windowing."""
    committed = copy.deepcopy(candidate_session)
    committed["turn_count"] = committed.get("turn_count", 0) + 1
    committed["history"].append({"role": "user", "content": user_message})
    committed["history"].append({"role": "assistant", "content": assistant_response})

    max_messages = MAX_HISTORY_TURNS * 2
    if len(committed["history"]) > max_messages:
        committed["history"] = committed["history"][-max_messages:]

    return committed
