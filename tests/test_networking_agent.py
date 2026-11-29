"""
Tests for networking_assistant
- Zero API cost: all OpenAI and Chroma calls are mocked
- streamlit is stubbed in conftest.py before this module is imported
- Run: pytest tests/ -v
"""

import json
import pytest
import streamlit as st
from unittest.mock import MagicMock, patch

from apps.networking_assistant.tools import simulate_subnet_calculation, create_networking_workbook
from apps.networking_assistant.evaluator import (
    evaluate_networking_answer,
    track_learning_progress,
)
from apps.networking_assistant.routing import is_workbook_answer, is_hint_request


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def sample_net_workbook():
    return {
        "topic": "subnetting",
        "steps": [
            {
                "step": 1,
                "type": "analysis",
                "problem": "Explain what a subnet mask does in IP networking.",
                "expected_answer": "A subnet mask divides an IP address into network and host portions.",
                "key_points": [
                    "divides IP into network and host parts",
                    "determines which hosts are on the same network",
                    "written in dotted decimal or CIDR notation",
                ],
                "hints": ["Think about IP address structure", "Consider /24 notation", "Network vs host bits"],
            },
            {
                "step": 2,
                "type": "calculation",
                "problem": "How many usable hosts does a /26 subnet provide?",
                "expected_answer": "A /26 has 64 addresses, 62 usable (subtract network and broadcast).",
                "key_points": [
                    "2^6 = 64 total addresses",
                    "subtract 2 for network and broadcast",
                    "62 usable hosts",
                ],
                "hints": ["Count host bits", "2^n formula", "Subtract 2"],
            },
        ],
    }


# ── 1. simulate_subnet_calculation ────────────────────────────────────────────

class TestSimulateSubnetCalculation:

    def test_basic_cidr_output(self):
        result = simulate_subnet_calculation.invoke({"cidr": "192.168.1.0/24"})
        assert "192.168.1.0" in result
        assert "192.168.1.255" in result
        assert "255.255.255.0" in result
        assert "254" in result

    def test_shows_usable_range(self):
        result = simulate_subnet_calculation.invoke({"cidr": "10.0.0.0/30"})
        assert "Usable Range" in result
        assert "10.0.0.1" in result
        assert "10.0.0.2" in result

    def test_binary_mask_shown(self):
        result = simulate_subnet_calculation.invoke({"cidr": "192.168.0.0/24"})
        assert "11111111" in result

    def test_split_into_subnets(self):
        result = simulate_subnet_calculation.invoke({"cidr": "192.168.1.0/24 split into /26"})
        assert "Subnet 1" in result
        assert "Subnet 4" in result
        assert "4 subnets" in result

    def test_invalid_cidr_returns_error(self):
        result = simulate_subnet_calculation.invoke({"cidr": "999.999.0.0/24"})
        assert "Invalid" in result

    def test_split_prefix_smaller_than_base_returns_error(self):
        result = simulate_subnet_calculation.invoke({"cidr": "10.0.0.0/24 split into /16"})
        assert "Cannot split" in result

    def test_slash_32_no_usable_range(self):
        result = simulate_subnet_calculation.invoke({"cidr": "10.0.0.1/32"})
        assert "Usable Range" not in result


# ── 2. create_networking_workbook ─────────────────────────────────────────────

class TestCreateNetworkingWorkbook:

    def test_returns_visible_steps_without_expected_answer(self, sample_net_workbook):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content=json.dumps(sample_net_workbook))
        with patch("apps.networking_assistant.tools.ChatOpenAI", return_value=mock_llm):
            result = create_networking_workbook.invoke({"topic": "subnetting"})
        parsed = json.loads(result)
        assert "steps" in parsed
        for step in parsed["steps"]:
            assert "expected_answer" not in step
            assert "hints" not in step
            assert "key_points" not in step

    def test_stores_full_workbook_in_session_state(self, sample_net_workbook):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content=json.dumps(sample_net_workbook))
        with patch("apps.networking_assistant.tools.ChatOpenAI", return_value=mock_llm):
            create_networking_workbook.invoke({"topic": "subnetting"})
        stored = st.session_state["net_active_workbook"]
        assert stored["steps"][0]["expected_answer"] == sample_net_workbook["steps"][0]["expected_answer"]
        assert stored["steps"][0]["hints"] == sample_net_workbook["steps"][0]["hints"]

    def test_resets_step_tracking_in_session(self, sample_net_workbook):
        st.session_state["net_current_step"] = 2
        st.session_state["net_hint_level"] = 3
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content=json.dumps(sample_net_workbook))
        with patch("apps.networking_assistant.tools.ChatOpenAI", return_value=mock_llm):
            create_networking_workbook.invoke({"topic": "subnetting"})
        assert st.session_state["net_current_step"] == 0
        assert st.session_state["net_hint_level"] == 0
        assert st.session_state["net_attempts"] == 0
        assert st.session_state["net_step_results"] == []

    def test_strips_markdown_code_fences(self, sample_net_workbook):
        mock_llm = MagicMock()
        fenced = f"```json\n{json.dumps(sample_net_workbook)}\n```"
        mock_llm.invoke.return_value = MagicMock(content=fenced)
        with patch("apps.networking_assistant.tools.ChatOpenAI", return_value=mock_llm):
            result = create_networking_workbook.invoke({"topic": "subnetting"})
        assert "steps" in json.loads(result)

    def test_returns_error_on_invalid_json(self):
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content="not valid json")
        with patch("apps.networking_assistant.tools.ChatOpenAI", return_value=mock_llm):
            result = create_networking_workbook.invoke({"topic": "routing"})
        assert "Failed to generate workbook" in result


# ── 3. evaluate_networking_answer ─────────────────────────────────────────────

class TestEvaluateNetworkingAnswer:

    def test_returns_error_when_no_active_workbook(self):
        result = evaluate_networking_answer("subnet mask divides network and host")
        assert result["status"] == "error"
        assert "No active workbook" in result["error"]

    def test_returns_error_when_all_steps_completed(self, sample_net_workbook):
        st.session_state["net_active_workbook"] = sample_net_workbook
        st.session_state["net_current_step"] = 99
        result = evaluate_networking_answer("some answer")
        assert result["status"] == "error"
        assert "completed" in result["error"]

    def test_correct_answer_score_above_80(self, sample_net_workbook):
        st.session_state["net_active_workbook"] = sample_net_workbook
        st.session_state["net_current_step"] = 0
        llm_response = json.dumps({
            "score": 90,
            "key_points_hit": ["divides IP into network and host parts"],
            "key_points_missed": [],
            "feedback": "Great answer.",
        })
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content=llm_response)
        with patch("apps.networking_assistant.evaluator.ChatOpenAI", return_value=mock_llm):
            result = evaluate_networking_answer("A subnet mask divides IP into network and host parts.")
        assert result["status"] == "correct"
        assert result["score"] == 90
        assert result["expected_answer"] is not None

    def test_incorrect_answer_score_below_80(self, sample_net_workbook):
        st.session_state["net_active_workbook"] = sample_net_workbook
        st.session_state["net_current_step"] = 0
        llm_response = json.dumps({
            "score": 40,
            "key_points_hit": [],
            "key_points_missed": ["divides IP into network and host parts"],
            "feedback": "Missing key concepts.",
        })
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content=llm_response)
        with patch("apps.networking_assistant.evaluator.ChatOpenAI", return_value=mock_llm):
            result = evaluate_networking_answer("It is a number used in networking.")
        assert result["status"] == "incorrect"
        assert result["score"] == 40
        assert result["expected_answer"] is None

    def test_returns_error_on_invalid_llm_json(self, sample_net_workbook):
        st.session_state["net_active_workbook"] = sample_net_workbook
        st.session_state["net_current_step"] = 0
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content="not json at all")
        with patch("apps.networking_assistant.evaluator.ChatOpenAI", return_value=mock_llm):
            result = evaluate_networking_answer("some answer")
        assert result["status"] == "error"
        assert "parse" in result["error"]

    def test_strips_markdown_fences_from_llm_response(self, sample_net_workbook):
        st.session_state["net_active_workbook"] = sample_net_workbook
        st.session_state["net_current_step"] = 0
        payload = {"score": 85, "key_points_hit": [], "key_points_missed": [], "feedback": "Good."}
        fenced = f"```json\n{json.dumps(payload)}\n```"
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content=fenced)
        with patch("apps.networking_assistant.evaluator.ChatOpenAI", return_value=mock_llm):
            result = evaluate_networking_answer("good answer")
        assert result["status"] == "correct"

    def test_key_points_hit_and_missed_returned(self, sample_net_workbook):
        st.session_state["net_active_workbook"] = sample_net_workbook
        st.session_state["net_current_step"] = 0
        llm_response = json.dumps({
            "score": 60,
            "key_points_hit": ["divides IP into network and host parts"],
            "key_points_missed": ["written in dotted decimal or CIDR notation"],
            "feedback": "Partial answer.",
        })
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content=llm_response)
        with patch("apps.networking_assistant.evaluator.ChatOpenAI", return_value=mock_llm):
            result = evaluate_networking_answer("partial answer")
        assert len(result["key_points_hit"]) == 1
        assert len(result["key_points_missed"]) == 1


# ── 4. track_learning_progress ────────────────────────────────────────────────

class TestNetTrackLearningProgress:

    def test_returns_error_without_workbook(self):
        result = track_learning_progress()
        assert result["status"] == "error"

    def test_returns_error_without_step_results(self, sample_net_workbook):
        st.session_state["net_active_workbook"] = sample_net_workbook
        st.session_state["net_step_results"] = []
        result = track_learning_progress()
        assert result["status"] == "error"

    def test_returns_summary_on_completion(self, sample_net_workbook):
        st.session_state["net_active_workbook"] = sample_net_workbook
        st.session_state["net_step_results"] = [
            {"correct": True, "score": 90, "attempts": 1, "hints_used": 0},
            {"correct": False, "score": 50, "attempts": 3, "hints_used": 2},
        ]
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content="You did well on analysis but struggled with calculation.")
        with patch("apps.networking_assistant.evaluator.ChatOpenAI", return_value=mock_llm):
            result = track_learning_progress()
        assert result["status"] == "ok"
        assert result["passed"] == 1
        assert result["total"] == 2
        assert "summary" in result

    def test_avg_score_calculated_correctly(self, sample_net_workbook):
        st.session_state["net_active_workbook"] = sample_net_workbook
        st.session_state["net_step_results"] = [
            {"correct": True, "score": 80, "attempts": 1, "hints_used": 0},
            {"correct": True, "score": 100, "attempts": 1, "hints_used": 0},
        ]
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content="Excellent work.")
        with patch("apps.networking_assistant.evaluator.ChatOpenAI", return_value=mock_llm):
            result = track_learning_progress()
        assert result["avg_score"] == 90


# ── 5. is_workbook_answer ─────────────────────────────────────────────────────

class TestIsWorkbookAnswer:

    def test_returns_false_without_active_workbook(self):
        assert is_workbook_answer("The subnet mask divides the IP address into parts.") is False

    def test_returns_false_when_all_steps_done(self, sample_net_workbook):
        st.session_state["net_active_workbook"] = sample_net_workbook
        st.session_state["net_current_step"] = 99
        assert is_workbook_answer("The subnet mask divides the IP address into parts.") is False

    def test_returns_false_for_short_input(self, sample_net_workbook):
        st.session_state["net_active_workbook"] = sample_net_workbook
        st.session_state["net_current_step"] = 0
        assert is_workbook_answer("yes") is False

    @pytest.mark.parametrize("question", [
        "What is a subnet mask?",
        "How does routing work?",
        "Explain the OSI model",
        "Can you give me a hint?",
    ])
    def test_returns_false_for_questions(self, question, sample_net_workbook):
        st.session_state["net_active_workbook"] = sample_net_workbook
        st.session_state["net_current_step"] = 0
        assert is_workbook_answer(question) is False

    def test_returns_true_for_substantive_answer(self, sample_net_workbook):
        st.session_state["net_active_workbook"] = sample_net_workbook
        st.session_state["net_current_step"] = 0
        assert is_workbook_answer("A subnet mask divides an IP address into the network and host portions.") is True


# ── 6. is_hint_request ────────────────────────────────────────────────────────

class TestNetIsHintRequest:

    def test_returns_false_without_active_workbook(self):
        assert is_hint_request("give me a hint") is False

    def test_returns_false_when_all_steps_done(self, sample_net_workbook):
        st.session_state["net_active_workbook"] = sample_net_workbook
        st.session_state["net_current_step"] = 99
        assert is_hint_request("give me a hint") is False

    @pytest.mark.parametrize("text", [
        "give me a hint",
        "I need a clue",
        "I'm stuck",
        "help me",
        "I don't know",
        "no idea",
        "show hint",
    ])
    def test_detects_hint_phrases(self, text, sample_net_workbook):
        st.session_state["net_active_workbook"] = sample_net_workbook
        st.session_state["net_current_step"] = 0
        assert is_hint_request(text) is True

    @pytest.mark.parametrize("text", [
        "A subnet mask divides the IP address into network and host parts.",
        "What is CIDR notation?",
        "Create a workbook on routing",
    ])
    def test_rejects_non_hint_text(self, text, sample_net_workbook):
        st.session_state["net_active_workbook"] = sample_net_workbook
        st.session_state["net_current_step"] = 0
        assert is_hint_request(text) is False
