import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.agents.evaluation_matrix import evaluate_agents
from app.agents.intent_router import classify_intent
from app.agents.orchestrator import Orchestrator
from app.agents.tools.academic_tools import search_course_catalog
from app.agents.tools.admin_tools import build_application_template, detect_application_type, search_admin_procedures
from app.agents.tools.calendar_tools import generate_ics_calendar
from app.agents.tools.faculty_tools import search_faculty_profiles
from app.agents.tools.grade_tools import calculate_spi_cpi, parse_grade_simulation_query
from app.agents.tools.placement_tools import evaluate_placement_rules
from app.main import app


class TestMultiAgentSystem(unittest.TestCase):
    def test_intent_classification_all_agents(self):
        self.assertEqual(classify_intent("Calculate SPI for 4 credits AA, 3 credits BB"), "grade_simulator")
        self.assertEqual(classify_intent("Which faculty advisor works on computer vision for BTP?"), "faculty_matcher")
        self.assertEqual(classify_intent("I have a 9 LPA offer, am I eligible for a Dream company?"), "placement")
        self.assertEqual(classify_intent("Draft a medical leave application for missing an in-sem exam"), "admin_concierge")
        self.assertEqual(classify_intent("Export upcoming events as an .ics calendar file"), "events_calendar")
        self.assertEqual(classify_intent("What are the prerequisites for CS301?"), "academic_advisor")
        self.assertEqual(classify_intent("Who is the director of DA-IICT?"), "rag")

    def test_academic_advisor_finds_cs301(self):
        hits = search_course_catalog("What are the prerequisites for CS301?")
        self.assertTrue(len(hits) >= 1)
        self.assertEqual(hits[0]["course_code"], "CS301")
        self.assertIn("algorithms", hits[0]["prerequisites"].lower())

    def test_placement_rules_evaluator(self):
        # Category II -> Dream company is eligible
        dream_res = evaluate_placement_rules(
            ctc_lpa=18.0,
            current_offer_ctc_lpa=8.0,
            is_dream_company=True,
            has_active_offer=True,
        )
        self.assertTrue(dream_res["eligible"])
        self.assertEqual(dream_res["target_category"], "Category I (>= 10 LPA)")
        self.assertEqual(dream_res["current_offer_category"], "Category II (< 10 LPA)")

        # Rejecting 2 offers removes student from drive
        rej_res = evaluate_placement_rules(offers_rejected=2)
        self.assertFalse(rej_res["eligible"])

    def test_faculty_matcher_finds_computer_vision_prof(self):
        matches = search_faculty_profiles("computer vision image processing")
        self.assertTrue(len(matches) >= 1)
        names = [m["name"].lower() for m in matches]
        self.assertTrue(any("aditya" in n for n in names))

    def test_admin_concierge_template_and_search(self):
        app_type = detect_application_type("Draft a medical leave application for in-sem exam")
        self.assertEqual(app_type, "exam_or_medical_leave")
        template = build_application_template(app_type)
        self.assertIn("Dean (Academics)", template)
        docs = search_admin_procedures("leave policy insem end sem exam")
        self.assertTrue(len(docs) >= 1)

    def test_grade_simulator_spi_and_cpi(self):
        parsed = parse_grade_simulation_query(
            "Calculate SPI for 4 credits AA, 4 credits AB, 3 credits BB with current CPI 8.1 over 60 credits"
        )
        res = calculate_spi_cpi(**parsed)
        # (4*10 + 4*9 + 3*8) / 11 = 100 / 11 = 9.09
        self.assertEqual(res["spi"], 9.09)
        self.assertEqual(res["semester_credits"], 11.0)
        # (8.1*60 + 100) / 71 = 586 / 71 = 8.25
        self.assertEqual(res["projected_cpi"], 8.25)

    def test_calendar_ics_generation(self):
        ics = generate_ics_calendar(
            events=[{"title": "i.Fest Hackathon", "date": "2026-11-28", "venue": "SAC", "description": "Annual Tech Fest"}]
        )
        self.assertIn("BEGIN:VCALENDAR", ics)
        self.assertIn("SUMMARY:i.Fest Hackathon", ics)
        self.assertIn("END:VCALENDAR", ics)

    def test_orchestrator_routes_and_streams_offline_fallback(self):
        orch = Orchestrator()
        with patch("app.agents.specialized_agents._stream_answer_tokens", side_effect=RuntimeError("offline")):
            events = list(orch.stream("Calculate SPI for 4 credits AA, 4 credits AB"))
            event_types = [e["event"] for e in events]
            self.assertEqual(event_types, ["start", "retrieval", "token", "final"])
            self.assertEqual(events[1]["data"]["agent_id"], "grade_simulator")
            self.assertIn("9.50", events[-1]["data"]["answer"])

    def test_api_agents_and_ics_endpoints(self):
        client = TestClient(app)
        agents_res = client.get("/api/agents")
        self.assertEqual(agents_res.status_code, 200)
        agents = agents_res.json()["agents"]
        self.assertEqual(len(agents), 6)

        ics_res = client.get("/api/events/calendar.ics")
        self.assertEqual(ics_res.status_code, 200)
        self.assertIn("text/calendar", ics_res.headers["content-type"])
        self.assertIn("BEGIN:VCALENDAR", ics_res.text)

    def test_retrieval_evaluation_matrix_selects_best_agent(self):
        # Matrix evaluates all 7 agents and picks the highest scoring one
        ev_grade = evaluate_agents("Calculate SPI for 4 credits AA, 3 credits AB")
        self.assertEqual(ev_grade["selected_agent"], "grade_simulator")
        self.assertEqual(len(ev_grade["matrix"]), 8)
        self.assertGreater(ev_grade["selected_score"], 0.8)

        ev_course = evaluate_agents("What are the prerequisites for CS301?")
        self.assertEqual(ev_course["selected_agent"], "academic_advisor")

        ev_faculty = evaluate_agents("Find faculty professor working on computer vision for BTP")
        self.assertEqual(ev_faculty["selected_agent"], "faculty_matcher")

        ev_place = evaluate_agents("Am I eligible for a 18 LPA Dream company offer if I have an 8 LPA offer?")
        self.assertEqual(ev_place["selected_agent"], "placement")

        ev_admin = evaluate_agents("Draft a medical leave application for missing an in-sem exam")
        self.assertEqual(ev_admin["selected_agent"], "admin_concierge")

        ev_cal = evaluate_agents("Export upcoming registration deadlines to an .ics calendar file")
        self.assertEqual(ev_cal["selected_agent"], "events_calendar")

        ev_rag = evaluate_agents("Who is the director of DA-IICT?")
        self.assertEqual(ev_rag["selected_agent"], "rag")

        # Directory question about clubs MUST route to Vector DB docs ('rag'), NOT SBG live website!
        ev_clubs = evaluate_agents("List all the clubs in the college")
        self.assertEqual(ev_clubs["selected_agent"], "rag")
        rag_row = next(r for r in ev_clubs["matrix"] if r["agent_id"] == "rag")
        sbg_row = next(r for r in ev_clubs["matrix"] if r["agent_id"] == "sbg_events")
        self.assertGreater(rag_row["total_score"], sbg_row["total_score"])
        self.assertGreater(rag_row["matched_docs_count"], 0)

        # Live upcoming event query MUST route to 'sbg_events'
        ev_live = evaluate_agents("What events are happening this week?")
        self.assertEqual(ev_live["selected_agent"], "sbg_events")

        # Verify RagAgent retrieves full 22-club list (not just the 28-char heading chunk)
        from app.services.rag_service import _prepare_state
        st = _prepare_state("List all the clubs in the college", top_k=5)
        joined_text = "\n".join(d.get("text", "") for d in st["retrieved_documents"])
        self.assertIn("AI Club", joined_text)
        self.assertIn("CINS", joined_text)

        # Verify general informational policy queries route to RagAgent (ChromaDB), not hijacked by PlacementAgent
        ev_policy = evaluate_agents("What is the placement policy?")
        self.assertEqual(ev_policy["selected_agent"], "rag")
        from app.agents.rag_agent import retrieve_node
        with patch("app.agents.rag_agent._prepare_state") as mock_prep:
            mock_prep.return_value = {
                "query": "List all the clubs in the college",
                "retrieved_documents": [{"id": "student_services/dean_students_v2.md_16", "metadata": {}, "distance": 0.6}],
                "context": "22 student clubs",
            }
            node_out = retrieve_node({"query": "List all the clubs in the college", "top_k": 5})
            mock_prep.assert_called_once()
            self.assertEqual(node_out["retrieved_documents"][0]["id"], "student_services/dean_students_v2.md_16")

        client = TestClient(app)
        eval_res = client.post("/api/orchestrator/evaluate", json={"query": "What are the prerequisites for CS301?"})
        self.assertEqual(eval_res.status_code, 200)
        self.assertEqual(eval_res.json()["selected_agent"], "academic_advisor")


if __name__ == "__main__":
    unittest.main()
