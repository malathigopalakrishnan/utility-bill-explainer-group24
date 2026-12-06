"""
Reproducible Evaluation & Transcript Generation Harness for
Group 24: Utility Bill Explainer.

Runs a standardized multi-turn workload covering all 5 core Phase I use cases
plus missing-information clarification, user correction, and negative/edge cases.
Outputs reproducible metrics, environment metadata, and full conversation transcripts.

Usage:
    python evaluate.py               # Offline deterministic evaluation (default)
    python evaluate.py --live        # Live Groq API evaluation (requires GROQ_API_KEY)
    python evaluate.py --output eval_report.json

Module Owner: Member 4 (Streamlit UI, Automated Tests & Evaluation Harness)
Course: Conversational AI (S1-26_AIMLCZG521) - Group 24
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import platform
import statistics
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from bill_calculator import validate_dataset
from chatbot import chat, create_session, get_model_name


@dataclass
class EvalScenario:
    scenario_id: str
    category: str
    description: str
    turns: list[str]
    expected_substrings: list[str]
    expected_final_intent: str
    expect_policy_citation: bool = False
    expected_simulated_units: float | None = None
    expected_artifact_type: str | None = None


WORKLOAD: list[EvalScenario] = [
    EvalScenario(
        scenario_id="UC1_BILL_EXPLANATION",
        category="use_case",
        description="Explain November 2026 electricity bill breakdown",
        turns=["What is my November electricity bill?"],
        expected_substrings=["2,418.00", "350", "2,100.00", "150.00", "168.00"],
        expected_final_intent="bill_explanation",
        expect_policy_citation=True,
    ),
    EvalScenario(
        scenario_id="UC2_MONTHLY_COMPARISON",
        category="use_case",
        description="Compare November 2026 against October 2026 and explain increase",
        turns=[
            "What is my November electricity bill?",
            "Why is it higher than October?",
        ],
        expected_substrings=["453.60", "70", "23.09"],
        expected_final_intent="bill_comparison",
        expect_policy_citation=True,
    ),
    EvalScenario(
        scenario_id="UC3_LINE_ITEM_RAG",
        category="use_case",
        description="Explain fixed charges grounded in retrieved synthetic tariff policy",
        turns=["What are fixed charges?"],
        expected_substrings=["150", "POL-002"],
        expected_final_intent="line_item_explanation",
        expect_policy_citation=True,
    ),
    EvalScenario(
        scenario_id="UC4_CUMULATIVE_SAVINGS",
        category="use_case",
        description="Multi-turn cumulative savings simulation with follow-up breakdown",
        turns=[
            "What if I reduce consumption by 50 units?",
            "What if I reduce another 20 units?",
        ],
        expected_substrings=["129.60", "453.60", "280"],
        expected_final_intent="savings_simulation",
        expected_simulated_units=280,
        expect_policy_citation=True,
    ),
    EvalScenario(
        scenario_id="UC5_ACTIONABLE_PLAN",
        category="use_case",
        description="Generate a downloadable household savings action plan",
        turns=["Create a savings action plan to cut 50 units"],
        expected_substrings=["Savings Action Plan", "324.00"],
        expected_final_intent="action_plan",
        expected_artifact_type="savings_action_plan",
    ),
    EvalScenario(
        scenario_id="SLOT_FILLING_CLARIFICATION",
        category="dialogue_management",
        description="Ask for missing reduction units and resolve on the follow-up turn",
        turns=[
            "I want to reduce my electricity consumption",
            "50 units",
        ],
        expected_substrings=["2,094.00", "324.00"],
        expected_final_intent="savings_simulation",
        expected_simulated_units=300,
    ),
    EvalScenario(
        scenario_id="USER_CORRECTION",
        category="dialogue_management",
        description="Revise a prior savings simulation after a user correction",
        turns=[
            "Reduce consumption by 50 units",
            "Actually, make that 30 units instead",
        ],
        expected_substrings=["320", "194.40"],
        expected_final_intent="savings_correction",
        expected_simulated_units=320,
    ),
    EvalScenario(
        scenario_id="NEG1_EXCESSIVE_REDUCTION",
        category="negative_edge",
        description="Reject a consumption reduction exceeding available kWh",
        turns=["What if I reduce consumption by 500 units?"],
        expected_substrings=["Invalid reduction", "350"],
        expected_final_intent="invalid_input",
    ),
    EvalScenario(
        scenario_id="NEG2_NEGATIVE_REDUCTION",
        category="negative_edge",
        description="Reject a negative consumption reduction cleanly",
        turns=["What if I reduce consumption by -50 units?"],
        expected_substrings=["Invalid reduction", "negative"],
        expected_final_intent="invalid_input",
    ),
    EvalScenario(
        scenario_id="NEG3_UNAVAILABLE_MONTH",
        category="negative_edge",
        description="Handle missing billing month without hallucinating data",
        turns=["What is my December electricity bill?"],
        expected_substrings=["December", "not available", "November 2026"],
        expected_final_intent="unavailable_data",
    ),
]


def _installed_version(package_name: str) -> str:
    try:
        return importlib.metadata.version(package_name)
    except importlib.metadata.PackageNotFoundError:
        return "not-installed"


def run_evaluation(use_llm: bool = False) -> dict[str, Any]:
    """Execute the full benchmark suite and return metrics + transcripts."""
    dataset_errors = validate_dataset()
    results: list[dict[str, Any]] = []
    latencies_ms: list[float] = []

    passed_count = 0
    intent_matches = 0
    grounding_checks = 0
    grounding_hits = 0

    for scenario in WORKLOAD:
        session = create_session("CUST1001")
        transcript: list[dict[str, str]] = []
        scenario_latency_ms = 0.0

        for user_msg in scenario.turns:
            start = time.perf_counter()
            reply, session = chat(user_msg, session, use_llm=use_llm)
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            latencies_ms.append(elapsed_ms)
            scenario_latency_ms += elapsed_ms
            transcript.append({"user": user_msg, "assistant": reply})

        final_reply = transcript[-1]["assistant"]
        missing_substrings = [
            sub for sub in scenario.expected_substrings
            if sub.lower() not in final_reply.lower()
        ]
        intent_ok = session.get("last_intent") == scenario.expected_final_intent
        if intent_ok:
            intent_matches += 1

        units_ok = (
            scenario.expected_simulated_units is None
            or session.get("simulated_units") == scenario.expected_simulated_units
        )
        artifact_ok = scenario.expected_artifact_type is None or any(
            a["artifact_type"] == scenario.expected_artifact_type
            for a in session.get("action_artifacts", [])
        )

        citation_ok = True
        if scenario.expect_policy_citation:
            grounding_checks += 1
            citation_ok = "[POL-" in final_reply
            if citation_ok:
                grounding_hits += 1

        passed = not missing_substrings and intent_ok and units_ok and artifact_ok and citation_ok
        if passed:
            passed_count += 1

        results.append(
            {
                "scenario_id": scenario.scenario_id,
                "category": scenario.category,
                "description": scenario.description,
                "passed": passed,
                "intent_expected": scenario.expected_final_intent,
                "intent_actual": session.get("last_intent"),
                "missing_substrings": missing_substrings,
                "latency_ms": round(scenario_latency_ms, 2),
                "transcript": transcript,
            }
        )

    sorted_lat = sorted(latencies_ms)
    p95_idx = min(len(sorted_lat) - 1, int(0.95 * len(sorted_lat)))

    summary = {
        "mode": "live_groq_llm" if use_llm else "offline_deterministic",
        "environment": {
            "python_version": sys.version.split()[0],
            "os": f"{platform.system()} {platform.release()}",
            "model_name": get_model_name(),
            "packages": {
                "groq": _installed_version("groq"),
                "streamlit": _installed_version("streamlit"),
                "python-dotenv": _installed_version("python-dotenv"),
                "pytest": _installed_version("pytest"),
                "truststore": _installed_version("truststore"),
            },
        },
        "dataset_valid": len(dataset_errors) == 0,
        "dataset_errors": dataset_errors,
        "metrics": {
            "total_scenarios": len(WORKLOAD),
            "passed_scenarios": passed_count,
            "scenario_pass_rate_pct": round((passed_count / len(WORKLOAD)) * 100, 2),
            "intent_accuracy_pct": round((intent_matches / len(WORKLOAD)) * 100, 2),
            "policy_grounding_rate_pct": (
                round((grounding_hits / grounding_checks) * 100, 2)
                if grounding_checks
                else 100.0
            ),
            "mean_turn_latency_ms": round(statistics.mean(latencies_ms), 2),
            "p95_turn_latency_ms": round(sorted_lat[p95_idx], 2),
        },
        "results": results,
    }
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run reproducible evaluation workload for Utility Bill Explainer."
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Run against live Groq API (requires GROQ_API_KEY in .env).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional path to save full JSON metrics and transcripts.",
    )
    args = parser.parse_args()

    report = run_evaluation(use_llm=args.live)
    metrics = report["metrics"]

    print("=" * 72)
    print(f"Utility Bill Explainer — Evaluation Report ({report['mode']})")
    print("=" * 72)
    print(f"Python: {report['environment']['python_version']} | OS: {report['environment']['os']} | Model: {report['environment']['model_name']}")
    print(f"Dataset Valid: {report['dataset_valid']}")
    print("-" * 72)
    for row in report["results"]:
        status = "PASS" if row["passed"] else "FAIL"
        print(
            f"[{status}] {row['scenario_id']:<28} | "
            f"intent={row['intent_actual']:<21} | {row['latency_ms']:>6.2f} ms"
        )
        if not row["passed"] and row["missing_substrings"]:
            print(f"       Missing expected content: {row['missing_substrings']}")
    print("-" * 72)
    print(
        f"Pass Rate: {metrics['passed_scenarios']}/{metrics['total_scenarios']} "
        f"({metrics['scenario_pass_rate_pct']}%) | "
        f"Intent Acc: {metrics['intent_accuracy_pct']}% | "
        f"Policy Grounding: {metrics['policy_grounding_rate_pct']}% | "
        f"Mean Latency: {metrics['mean_turn_latency_ms']} ms"
    )
    print("=" * 72)

    if args.output:
        args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"Saved detailed JSON report and transcripts to: {args.output}")


if __name__ == "__main__":
    main()
