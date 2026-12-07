"""
Comprehensive Automated Test Suite for Group 24: Utility Bill Explainer.

Compatible with both `pytest` (`python -m pytest test_automated.py -v`)
and Python's built-in `unittest` (`python -m unittest test_automated.py -v`).
Runs 100% offline with zero external API calls or API keys required.

Module Owner: Member 4 (Streamlit UI, Automated Tests & Evaluation Harness)
Course: Conversational AI (S1-26_AIMLCZG521) - Group 24
"""

from __future__ import annotations

import os
import types
import unittest
from unittest.mock import patch

from bill_calculator import (
    calculate_bill,
    compare_bills,
    estimate_savings,
    generate_billing_dispute_summary,
    generate_savings_action_plan,
    get_bill_by_month,
    list_customers,
    load_bills,
    validate_dataset,
)
from chatbot import (
    ChatbotAPIError,
    ChatbotConfigurationError,
    chat,
    create_session,
    process_savings_request,
)
from dialogue_manager import detect_savings_request, process_turn
from retriever import TariffRetriever


class _MockGroqCompletions:
    """Deterministic mock for Groq chat.completions.create."""

    def __init__(self, reply_text: str = "Mocked grounded LLM reply [POL-002]", should_fail: bool = False):
        self.reply_text = reply_text
        self.should_fail = should_fail
        self.calls: list[dict] = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if self.should_fail:
            raise RuntimeError("Simulated Groq 429 rate limit")
        msg = types.SimpleNamespace(content=self.reply_text)
        choice = types.SimpleNamespace(message=msg, finish_reason="stop")
        return types.SimpleNamespace(choices=[choice])


class _MockGroqClient:
    def __init__(self, reply_text: str = "Mocked grounded LLM reply [POL-002]", should_fail: bool = False):
        self.chat = types.SimpleNamespace(
            completions=_MockGroqCompletions(reply_text=reply_text, should_fail=should_fail)
        )


class TestBillingEngine(unittest.TestCase):
    """Module 1: Deterministic bill calculations, comparisons, validation, and artifacts."""

    def test_01_bill_calculation_standard(self):
        result = calculate_bill(350)
        self.assertEqual(result["energy_charges"], 2100.0)
        self.assertEqual(result["fixed_charges"], 150.0)
        self.assertEqual(result["taxes"], 168.0)
        self.assertEqual(result["total_amount"], 2418.0)

    def test_02_zero_consumption_edge_case(self):
        result = calculate_bill(0)
        self.assertEqual(result["energy_charges"], 0.0)
        self.assertEqual(result["taxes"], 0.0)
        self.assertEqual(result["total_amount"], 150.0)

    def test_03_negative_consumption_negative_case(self):
        with self.assertRaises(ValueError):
            calculate_bill(-10)

    def test_04_invalid_type_consumption_negative_case(self):
        for bad_input in (True, False, "350", None, float("nan")):
            with self.assertRaises(ValueError):
                calculate_bill(bad_input)  # type: ignore[arg-type]

    def test_05_dataset_mathematical_and_meter_integrity(self):
        errors = validate_dataset()
        self.assertEqual(errors, [], f"Dataset integrity errors found: {errors}")
        customers = list_customers()
        self.assertGreaterEqual(len(customers), 2)

    def test_06_monthly_comparison(self):
        data = load_bills("CUST1001")
        nov = get_bill_by_month(data, "November")
        oct_bill = get_bill_by_month(data, "October")
        self.assertIsNotNone(nov)
        self.assertIsNotNone(oct_bill)

        result = compare_bills(nov, oct_bill)
        self.assertEqual(result["unit_difference"], 70)
        self.assertEqual(result["energy_difference"], 420.0)
        self.assertEqual(result["tax_difference"], 33.6)
        self.assertEqual(result["amount_difference"], 453.6)
        self.assertEqual(result["percentage_change"], 23.09)
        self.assertEqual(result["direction"], "increase")

    def test_07_savings_estimation_itemized(self):
        result = estimate_savings(350, 50)
        self.assertEqual(result["estimated_bill"], 2094.0)
        self.assertEqual(result["energy_savings"], 300.0)
        self.assertEqual(result["tax_savings"], 24.0)
        self.assertEqual(result["savings"], 324.0)

    def test_08_invalid_reduction_negative_case(self):
        with self.assertRaises(ValueError):
            estimate_savings(350, 500)
        with self.assertRaises(ValueError):
            estimate_savings(350, -20)

    def test_09_actionable_savings_plan_and_dispute_summary(self):
        data = load_bills("CUST1001")
        nov = get_bill_by_month(data, "November")
        plan = generate_savings_action_plan(data, nov, target_reduction=50)
        self.assertEqual(plan["artifact_type"], "savings_action_plan")
        self.assertEqual(plan["projected_savings"], 324.0)
        self.assertIn("Electricity Savings Action Plan", plan["markdown"])

        dispute = generate_billing_dispute_summary(data, nov, reason="Closing meter reading looks 40 units too high")
        self.assertEqual(dispute["artifact_type"], "billing_dispute_summary")
        self.assertIn("MOCK-REV-BILL202611", dispute["markdown"])


class TestTariffRetriever(unittest.TestCase):
    """Module 2: BM25 policy knowledge-base retrieval and grounded citations."""

    def setUp(self):
        self.retriever = TariffRetriever()

    def test_10_retrieve_fixed_charges_policy(self):
        results = self.retriever.retrieve("What are fixed charges on my electricity bill?", top_k=2)
        self.assertTrue(results)
        self.assertEqual(results[0]["doc_id"], "POL-002")

    def test_11_retrieve_tax_policy_via_synonym(self):
        results = self.retriever.retrieve("How is electricity duty or GST calculated?", top_k=2)
        self.assertTrue(results)
        self.assertEqual(results[0]["doc_id"], "POL-003")


class TestDialogueManagerAndNLU(unittest.TestCase):
    """Module 3: Multi-turn DST, regex edge cases, slot-filling, and user corrections."""

    def test_12_negative_reduction_parsed_as_invalid_not_positive(self):
        session = create_session()
        result = process_savings_request("What if I reduce consumption by -50 units?", session)
        self.assertIsNotNone(result)
        self.assertIn("error", result)
        self.assertIsNone(session["simulated_units"])

    def test_13_decimal_reduction_parsed_accurately(self):
        session = create_session()
        result = process_savings_request("Reduce consumption by 25.5 units", session)
        self.assertIsNotNone(result)
        self.assertNotIn("error", result)
        self.assertEqual(result["reduction_units"], 25.5)
        self.assertEqual(result["new_units"], 324.5)

    def test_14_no_false_positive_on_past_save_or_target_usage(self):
        past_q = detect_savings_request("Why did I save 70 units in October?")
        self.assertIsNone(past_q)

        target_q = detect_savings_request("How much would I pay if I only use 280 units?")
        self.assertIsNotNone(target_q)
        self.assertEqual(target_q["mode"], "target")
        self.assertEqual(target_q["target_units"], 280.0)

    def test_15_cumulative_memory_across_turns(self):
        session = create_session()
        first = process_savings_request("Reduce consumption by 50 units", session)
        self.assertEqual(first["new_units"], 300)
        self.assertEqual(first["total_savings"], 324.0)

        second = process_savings_request("Reduce another 20 units", session)
        self.assertEqual(second["new_units"], 280)
        self.assertEqual(second["additional_savings"], 129.6)
        self.assertEqual(second["total_savings"], 453.6)

    def test_16_missing_information_slot_filling_across_turns(self):
        session = create_session()
        reply_1, session = chat("I want to reduce my electricity consumption", session, use_llm=False)
        self.assertEqual(session["pending_intent"], "savings_simulation")
        self.assertIn("reduction_units", session["missing_slots"])
        self.assertIn("how many units", reply_1.lower())

        reply_2, session = chat("50 units", session, use_llm=False)
        self.assertIsNone(session["pending_intent"])
        self.assertEqual(session["simulated_units"], 300)
        self.assertIn("2,094.00", reply_2)

    def test_17_user_correction_replaces_prior_simulation(self):
        session = create_session()
        _, session = chat("Reduce consumption by 50 units", session, use_llm=False)
        self.assertEqual(session["simulated_units"], 300)

        reply_corr, session = chat("Actually, make that 30 units instead", session, use_llm=False)
        self.assertEqual(session["simulated_units"], 320)
        self.assertEqual(session["last_simulation"]["total_savings"], 194.4)
        self.assertIn("Updated your simulation", reply_corr)

    def test_18_unavailable_month_rejected_cleanly(self):
        session = create_session()
        reply, session = chat("What is my December electricity bill?", session, use_llm=False)
        self.assertEqual(session["last_intent"], "unavailable_data")
        self.assertIn("December", reply)
        self.assertIn("November 2026", reply)

    def test_19_dispute_slot_filling_produces_actionable_ticket(self):
        session = create_session()
        reply_1, session = chat("I want to file a billing dispute", session, use_llm=False)
        self.assertEqual(session["pending_intent"], "billing_dispute")
        self.assertIn("What specific issue", reply_1)

        reply_2, session = chat("My physical meter shows 12940 instead of 12980", session, use_llm=False)
        self.assertIsNone(session["pending_intent"])
        self.assertEqual(len(session["action_artifacts"]), 1)
        self.assertIn("MOCK-REV-BILL202611", reply_2)


class TestChatbotOrchestrationAndErrorHandling(unittest.TestCase):
    """Module 3 & 4: Atomic state transitions, mocked LLM calls, and API fault handling."""

    def test_20_mocked_llm_chat_preserves_grounding_and_updates_history(self):
        session = create_session()
        mock_client = _MockGroqClient(reply_text="Fixed charges are INR 150.00 [POL-002].")
        reply, updated = chat("What are fixed charges?", session, client=mock_client, use_llm=True)

        self.assertIn("POL-002", reply)
        self.assertEqual(updated["turn_count"], 1)
        self.assertEqual(len(updated["history"]), 2)
        self.assertEqual(len(mock_client.chat.completions.calls), 1)

    def test_21_atomic_state_preserved_when_llm_api_fails(self):
        session = create_session()
        failing_client = _MockGroqClient(should_fail=True)

        with self.assertLogs("chatbot", level="ERROR"), self.assertRaises(ChatbotAPIError):
            chat("Reduce consumption by 50 units", session, client=failing_client, use_llm=True)

        # Critical invariant: failed API call must NOT corrupt session state
        self.assertIsNone(session["simulated_units"])
        self.assertEqual(session["turn_count"], 0)
        self.assertEqual(session["history"], [])

    def test_22_empty_llm_completion_triggers_deterministic_fallback(self):
        session = create_session()
        empty_client = _MockGroqClient(reply_text="")
        with self.assertLogs("chatbot", level="WARNING"):
            reply, updated = chat("What is my November electricity bill?", session, client=empty_client, use_llm=True)

        self.assertIn("2,418.00", reply)
        self.assertEqual(updated["turn_count"], 1)

    def test_23_excessive_reduction_rejected_gracefully(self):
        session = create_session()
        turn_result, _ = process_turn("Reduce consumption by 500 units", session)
        self.assertEqual(turn_result["intent"], "invalid_input")
        self.assertIn("error", turn_result["savings_simulation"])

    def test_24_modal_verb_may_not_treated_as_month(self):
        session = create_session()
        reply_modal, session = chat("My bill may be overcharged", session, use_llm=False)
        self.assertNotEqual(session["last_intent"], "unavailable_data")
        self.assertEqual(session["pending_intent"], "billing_dispute")
        self.assertIn("What specific issue", reply_modal)

        # Actual month reference to May still returns unavailable_data cleanly
        session2 = create_session()
        reply_month, session2 = chat("What is my May electricity bill?", session2, use_llm=False)
        self.assertEqual(session2["last_intent"], "unavailable_data")
        self.assertIn("May", reply_month)

    def test_25_line_item_question_after_simulation_not_hijacked(self):
        session = create_session()
        _, session = chat("Reduce consumption by 50 units", session, use_llm=False)
        self.assertEqual(session["simulated_units"], 300)

        # General policy question about taxes should hit POL-003, not old simulation
        reply_policy, session = chat("What are taxes on my bill?", session, use_llm=False)
        self.assertEqual(session["last_intent"], "line_item_explanation")
        self.assertIn("POL-003", reply_policy)
        self.assertIn("Electricity Duty and Taxes", reply_policy)

        # Explicit follow-up about the simulation's tax savings still works
        reply_sim, session = chat("How much of that savings is tax?", session, use_llm=False)
        self.assertIn("24.00", reply_sim)
        self.assertIn("300.00", reply_sim)

    def test_26_cancel_or_pivot_out_of_pending_billing_dispute(self):
        session = create_session()
        _, session = chat("I want to file a billing dispute", session, use_llm=False)
        self.assertEqual(session["pending_intent"], "billing_dispute")

        reply_cancel, session = chat("Cancel", session, use_llm=False)
        self.assertIsNone(session["pending_intent"])
        self.assertEqual(session["last_intent"], "cancel_pending")
        self.assertEqual(len(session["action_artifacts"]), 0)
        self.assertIn("Cancelled", reply_cancel)

        # Pivoting directly to a policy question clears pending dispute without creating a ticket
        _, session = chat("I want to file a billing dispute", session, use_llm=False)
        reply_pivot, session = chat("What are fixed charges?", session, use_llm=False)
        self.assertIsNone(session["pending_intent"])
        self.assertEqual(session["last_intent"], "line_item_explanation")
        self.assertEqual(len(session["action_artifacts"]), 0)
        self.assertIn("POL-002", reply_pivot)

    def test_27_invalid_env_temperature_raises_configuration_error(self):
        session = create_session()
        mock_client = _MockGroqClient()
        with patch.dict(os.environ, {"GROQ_TEMPERATURE": "not-a-float"}):
            with self.assertRaises(ChatbotConfigurationError):
                chat("What is my November electricity bill?", session, client=mock_client, use_llm=True)


if __name__ == "__main__":
    unittest.main()
