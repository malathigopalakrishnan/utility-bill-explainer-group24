"""
Deterministic Electricity Bill Calculation, Comparison, Validation,
and Actionable Artifact Generation Engine.

Module Owner: Member 1 (Billing Engine & Synthetic Dataset)
Course: Conversational AI (S1-26_AIMLCZG521) - Group 24
"""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DATA_FILE = Path(__file__).parent / "data" / "electricity_bills.json"

UNIT_RATE = 6.0
FIXED_CHARGE = 150.0
TAX_RATE = 0.08

TARIFF_CONFIG = {
    "unit_rate": UNIT_RATE,
    "fixed_charge": FIXED_CHARGE,
    "tax_rate": TAX_RATE,
    "effective_rate_per_unit": round(UNIT_RATE * (1 + TAX_RATE), 2),
    "tariff_type": "Synthetic Residential",
    "currency": "INR",
}

APPLIANCE_SAVING_RECOMMENDATIONS = [
    {
        "action": "Set air conditioner thermostat to 24-26 C instead of 20-22 C",
        "estimated_kwh_saved": 30,
        "category": "Cooling",
    },
    {
        "action": "Reduce electric water-heater run time by 15 minutes per day",
        "estimated_kwh_saved": 25,
        "category": "Water Heating",
    },
    {
        "action": "Replace remaining incandescent/CFL bulbs with LED bulbs",
        "estimated_kwh_saved": 18,
        "category": "Lighting",
    },
    {
        "action": "Unplug idle chargers, set-top boxes, and standby electronics overnight",
        "estimated_kwh_saved": 12,
        "category": "Standby Loads",
    },
    {
        "action": "Run washing machine on cold-water full-load cycles",
        "estimated_kwh_saved": 15,
        "category": "Appliances",
    },
]


def _validate_numeric(value: Any, field_name: str) -> float:
    """Validate that value is a real, finite number (rejecting booleans)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field_name} must be a valid number")
    numeric = float(value)
    if math.isnan(numeric) or math.isinf(numeric):
        raise ValueError(f"{field_name} must be a finite number")
    return numeric


def load_bills(
    customer_id: str | None = None,
    data_file: Path = DATA_FILE,
) -> dict[str, Any]:
    """
    Load synthetic electricity bill data.

    When customer_id is omitted, returns the default customer record
    (backward-compatible with top-level keys). When customer_id is provided,
    returns that specific customer's record.
    """
    if not data_file.exists():
        raise FileNotFoundError(f"Bill dataset not found at {data_file}")

    with open(data_file, "r", encoding="utf-8") as file:
        raw_data = json.load(file)

    if customer_id is None:
        return raw_data

    customers = raw_data.get("customers", {})
    if customer_id in customers:
        return customers[customer_id]

    if raw_data.get("customer_id") == customer_id:
        return raw_data

    raise KeyError(f"Unknown customer_id: {customer_id}")


def list_customers(data_file: Path = DATA_FILE) -> list[dict[str, str]]:
    """Return available synthetic customer profiles."""
    raw_data = load_bills(data_file=data_file)
    customers = raw_data.get("customers")
    if not customers:
        return [
            {
                "customer_id": raw_data["customer_id"],
                "customer_name": raw_data["customer_name"],
            }
        ]
    return [
        {
            "customer_id": cid,
            "customer_name": profile["customer_name"],
        }
        for cid, profile in customers.items()
    ]


def calculate_bill(units: float) -> dict[str, float]:
    """Calculate electricity bill breakdown using the synthetic tariff."""
    validated_units = _validate_numeric(units, "Consumption")
    if validated_units < 0:
        raise ValueError("Consumption cannot be negative")

    energy = round(validated_units * UNIT_RATE, 2)
    fixed = FIXED_CHARGE
    tax = round(energy * TAX_RATE, 2)
    total = round(energy + fixed + tax, 2)

    return {
        "units": round(validated_units, 2) if validated_units % 1 else int(validated_units),
        "energy_charges": energy,
        "fixed_charges": fixed,
        "taxes": tax,
        "total_amount": total,
    }


def validate_dataset(data: dict[str, Any] | None = None) -> list[str]:
    """
    Verify internal mathematical and meter-reading consistency of the dataset.

    Returns a list of validation error strings (empty list means valid).
    """
    if data is None:
        data = load_bills()

    errors: list[str] = []
    profiles: list[dict[str, Any]] = []
    if "customers" in data and isinstance(data["customers"], dict):
        profiles.extend(data["customers"].values())
        # Also verify top-level legacy bills stay synchronized with default customer
        if "bills" in data and "customer_id" in data:
            top_cid = data["customer_id"]
            if top_cid in data["customers"] and data["bills"] != data["customers"][top_cid].get("bills"):
                errors.append(
                    f"{top_cid}: top-level 'bills' out of sync with customers['{top_cid}']['bills']"
                )
            profiles.append({"customer_id": f"{top_cid}(top-level)", "bills": data["bills"]})
    else:
        profiles.append(data)

    for profile in profiles:
        cid = profile.get("customer_id", "UNKNOWN")
        bills = profile.get("bills", [])
        if not bills:
            errors.append(f"{cid}: no bills present")
            continue

        for bill in bills:
            bid = bill.get("bill_id", "UNKNOWN")
            expected = calculate_bill(bill["units_consumed"])
            for field in ("energy_charges", "fixed_charges", "taxes", "total_amount"):
                actual_val = round(float(bill[field]), 2)
                expected_val = round(float(expected[field]), 2)
                if actual_val != expected_val:
                    errors.append(
                        f"{cid}/{bid}: {field} mismatch "
                        f"(expected {expected_val}, got {actual_val})"
                    )

            if "meter_reading_start" in bill and "meter_reading_end" in bill:
                meter_diff = bill["meter_reading_end"] - bill["meter_reading_start"]
                if meter_diff != bill["units_consumed"]:
                    errors.append(
                        f"{cid}/{bid}: meter difference ({meter_diff}) "
                        f"!= units_consumed ({bill['units_consumed']})"
                    )

    return errors


def get_bill_by_month(
    data: dict[str, Any],
    month_query: str | None = None,
) -> dict[str, Any] | None:
    """
    Find a bill by month name, abbreviation, or relative alias
    ('current', 'latest', 'previous', 'last'). Returns None if unavailable.
    """
    bills = data.get("bills", [])
    if not bills:
        return None

    if not month_query:
        return bills[0]

    normalized = month_query.strip().lower()
    if normalized in {"current", "latest", "this month"}:
        return bills[0]
    if normalized in {"previous", "last", "prior", "last month"}:
        return bills[1] if len(bills) > 1 else None

    for bill in bills:
        bill_month = bill["billing_month"].lower()
        month_word = bill_month.split()[0]
        if (
            normalized == bill_month
            or normalized == month_word
            or normalized == month_word[:3]
            or normalized in bill_month
        ):
            return bill

    return None


def get_available_months(data: dict[str, Any]) -> list[str]:
    """Return ordered list of billing months present in customer data."""
    return [bill["billing_month"] for bill in data.get("bills", [])]


def compare_bills(
    current: dict[str, Any],
    previous: dict[str, Any],
) -> dict[str, Any]:
    """Compare two monthly electricity bills with itemized differences."""
    unit_difference = round(
        current["units_consumed"] - previous["units_consumed"], 2
    )
    if unit_difference % 1 == 0:
        unit_difference = int(unit_difference)

    energy_difference = round(
        current["energy_charges"] - previous["energy_charges"], 2
    )
    tax_difference = round(current["taxes"] - previous["taxes"], 2)
    amount_difference = round(
        current["total_amount"] - previous["total_amount"], 2
    )

    percentage_change = (
        round((amount_difference / previous["total_amount"]) * 100, 2)
        if previous["total_amount"] != 0
        else None
    )

    if amount_difference > 0:
        direction = "increase"
    elif amount_difference < 0:
        direction = "decrease"
    else:
        direction = "unchanged"

    return {
        "current_month": current["billing_month"],
        "previous_month": previous["billing_month"],
        "unit_difference": unit_difference,
        "energy_difference": energy_difference,
        "tax_difference": tax_difference,
        "amount_difference": amount_difference,
        "percentage_change": percentage_change,
        "direction": direction,
    }


def estimate_savings(
    current_units: float,
    reduction: float,
) -> dict[str, Any]:
    """Estimate itemized savings when electricity consumption is reduced."""
    validated_current = _validate_numeric(current_units, "Current consumption")
    validated_reduction = _validate_numeric(reduction, "Consumption reduction")

    if validated_current < 0:
        raise ValueError("Current consumption cannot be negative")
    if validated_reduction < 0 or validated_reduction > validated_current:
        raise ValueError("Invalid consumption reduction")

    current_bill = calculate_bill(validated_current)
    new_units = round(validated_current - validated_reduction, 2)
    if new_units % 1 == 0:
        new_units = int(new_units)
    new_bill = calculate_bill(new_units)

    energy_savings = round(
        current_bill["energy_charges"] - new_bill["energy_charges"], 2
    )
    tax_savings = round(current_bill["taxes"] - new_bill["taxes"], 2)
    total_savings = round(
        current_bill["total_amount"] - new_bill["total_amount"], 2
    )

    return {
        "current_units": current_bill["units"],
        "reduction_units": (
            int(validated_reduction)
            if validated_reduction % 1 == 0
            else round(validated_reduction, 2)
        ),
        "new_units": new_units,
        "current_bill": current_bill["total_amount"],
        "estimated_bill": new_bill["total_amount"],
        "energy_savings": energy_savings,
        "tax_savings": tax_savings,
        "savings": total_savings,
        "current_breakdown": current_bill,
        "new_breakdown": new_bill,
    }


def generate_savings_action_plan(
    customer_data: dict[str, Any],
    bill: dict[str, Any],
    target_reduction: float | None = None,
) -> dict[str, Any]:
    """
    Produce an actionable electricity savings plan that the user can follow
    or download as Markdown.
    """
    current_units = bill["units_consumed"]
    if target_reduction is None or target_reduction <= 0:
        target_reduction = min(50, max(10, int(round(current_units * 0.15))))
    if target_reduction > current_units:
        raise ValueError("Target reduction exceeds current consumption")

    sim = estimate_savings(current_units, target_reduction)

    selected_actions: list[dict[str, Any]] = []
    accumulated = 0
    for item in APPLIANCE_SAVING_RECOMMENDATIONS:
        action_savings = round(
            item["estimated_kwh_saved"] * TARIFF_CONFIG["effective_rate_per_unit"],
            2,
        )
        selected_actions.append(
            {
                **item,
                "estimated_inr_saved": action_savings,
            }
        )
        accumulated += item["estimated_kwh_saved"]
        if accumulated >= target_reduction:
            break

    lines = [
        f"# Electricity Savings Action Plan — {bill['billing_month']}",
        "",
        f"- **Customer:** {customer_data['customer_name']} (`{customer_data['customer_id']}`)",
        f"- **Reference Bill:** `{bill['bill_id']}` ({bill['units_consumed']} kWh | INR {bill['total_amount']:,.2f})",
        f"- **Target Reduction:** {sim['reduction_units']} kWh -> Projected Usage: {sim['new_units']} kWh",
        f"- **Projected Bill:** INR {sim['estimated_bill']:,.2f} "
        f"(Total Savings: **INR {sim['savings']:,.2f}** = INR {sim['energy_savings']:,.2f} energy + INR {sim['tax_savings']:,.2f} tax)",
        "",
        "## Recommended Action Checklist",
    ]
    for idx, act in enumerate(selected_actions, start=1):
        lines.append(
            f"{idx}. **[{act['category']}]** {act['action']} "
            f"(~{act['estimated_kwh_saved']} kWh / ~INR {act['estimated_inr_saved']:,.2f} per month)"
        )
    lines.extend(
        [
            "",
            "> *Note: Generated using synthetic residential tariff rates (INR 6/kWh, INR 150 fixed, 8% tax) for academic demonstration.*",
        ]
    )

    return {
        "artifact_type": "savings_action_plan",
        "filename": f"savings_plan_{bill['bill_id'].lower()}.md",
        "target_reduction": sim["reduction_units"],
        "projected_bill": sim["estimated_bill"],
        "projected_savings": sim["savings"],
        "actions": selected_actions,
        "markdown": "\n".join(lines),
    }


def generate_billing_dispute_summary(
    customer_data: dict[str, Any],
    bill: dict[str, Any],
    reason: str,
) -> dict[str, Any]:
    """
    Produce an actionable mock Billing Review / Dispute Summary ticket
    (no external submission is performed).
    """
    cleaned_reason = (reason or "").strip()
    if not cleaned_reason:
        raise ValueError("A dispute reason is required to create a review summary")

    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    ticket_id = f"MOCK-REV-{bill['bill_id']}"

    markdown = "\n".join(
        [
            f"# Mock Billing Review Summary — `{ticket_id}`",
            "",
            f"- **Generated:** {timestamp}",
            f"- **Customer:** {customer_data['customer_name']} (`{customer_data['customer_id']}`)",
            f"- **Bill ID / Month:** `{bill['bill_id']}` ({bill['billing_month']})",
            f"- **Meter Reading:** {bill.get('meter_reading_start', 'N/A')} -> {bill.get('meter_reading_end', 'N/A')} ({bill['units_consumed']} kWh)",
            f"- **Billed Breakdown:** Energy INR {bill['energy_charges']:,.2f} | Fixed INR {bill['fixed_charges']:,.2f} | Tax INR {bill['taxes']:,.2f} | **Total INR {bill['total_amount']:,.2f}**",
            f"- **Customer-Reported Issue:** {cleaned_reason}",
            "",
            "## Suggested Next Steps",
            "1. Verify the physical meter display against the closing reading above.",
            "2. Attach a photo of the meter display if the reading is lower than billed.",
            "3. Share this summary with your utility provider's billing support desk.",
            "",
            "> *Academic demonstration only: no external support ticket was submitted.*",
        ]
    )

    return {
        "artifact_type": "billing_dispute_summary",
        "ticket_id": ticket_id,
        "filename": f"dispute_summary_{bill['bill_id'].lower()}.md",
        "bill_id": bill["bill_id"],
        "billing_month": bill["billing_month"],
        "reason": cleaned_reason,
        "markdown": markdown,
    }
