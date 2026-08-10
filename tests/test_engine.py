"""Behavioral tests for the A2PEC temporal semantics."""

import json
import tempfile
import unittest
from pathlib import Path

from a2pec.diffing import compare_cases
from a2pec.engine import ACTIVE, CLIPPED, UNDECIDED, evaluate_case
from a2pec.health import assess_case_health
from a2pec.integrations import normalize_webhook
from a2pec.oscal import case_from_oscal, oscal_assessment_results
from a2pec.repository import CaseRepository
from a2pec.reports import ReportOptions, events_csv, html_report, integrity_manifest, pdf_report, sacm_exchange_xml
from a2pec.sample_case import example_case_names, load_example_case, load_uav_case, starter_case_from_template, template_case_names
from a2pec.schema import AssuranceCase, ProofEvent


class TemporalEngineTests(unittest.TestCase):
    def test_uav_timeline_matches_paper_story(self) -> None:
        case = load_uav_case()
        result = evaluate_case(case)

        self.assertEqual([stage.time for stage in result.stages], ["t1", "t2", "t3", "t4", "t5"])
        self.assertEqual(result.top_snapshots[0]["status"], ACTIVE)
        self.assertEqual(result.claim_snapshots[1]["C1"]["status"], CLIPPED)
        self.assertEqual(result.top_snapshots[1]["status"], CLIPPED)
        self.assertEqual(result.claim_snapshots[2]["C4"]["status"], UNDECIDED)
        self.assertEqual(result.claim_snapshots[2]["C4"]["predicate"], "Terminates")
        self.assertEqual(result.claim_snapshots[2]["C5"]["status"], CLIPPED)
        self.assertEqual(result.top_snapshots[3]["status"], ACTIVE)
        self.assertEqual(result.top_snapshots[3]["predicate"], "ReValidated")

    def test_attack_on_event_resolves_to_its_claim(self) -> None:
        result = evaluate_case(load_uav_case())

        self.assertEqual(result.resolved_targets["e7*"], "C1")
        self.assertEqual(result.resolved_targets["e9*"], "C5")

    def test_mitigation_revalidates_fluent(self) -> None:
        result = evaluate_case(load_uav_case())

        c1_sequence = result.sequences["C1"]
        self.assertEqual(
            [item["predicate"] for item in c1_sequence],
            ["Initiates", "Clipped", "ReValidated", "ActiveAt"],
        )

    def test_case_json_round_trip(self) -> None:
        original = load_uav_case()
        encoded = json.dumps(original.to_dict())
        restored = AssuranceCase.from_dict(json.loads(encoded))

        self.assertEqual(restored.to_dict(), original.to_dict())

    def test_support_does_not_silently_erase_defeater(self) -> None:
        case = load_uav_case()
        case.events.insert(
            7,
            ProofEvent(
                id="e7-support",
                time="t2",
                stage="Cyber-AI anomaly",
                kind="Support",
                target_id="C1",
                actor="Model owner",
                premise="Nominal validation is still available.",
                local_claim="The original support remains.",
                warrant="Existing evidence remains relevant.",
            ),
        )
        result = evaluate_case(case)

        self.assertEqual(result.claim_snapshots[1]["C1"]["status"], CLIPPED)
        self.assertIn("e7*", result.claim_snapshots[1]["C1"]["active_attacks"])

    def test_mitigation_explicitly_resolves_defeaters(self) -> None:
        result = evaluate_case(load_uav_case())

        self.assertEqual(result.claim_snapshots[2]["C1"]["status"], CLIPPED)
        self.assertEqual(result.claim_snapshots[3]["C1"]["status"], ACTIVE)
        self.assertIn("e7*", result.claim_snapshots[3]["C1"]["resolved_attacks"])
        self.assertEqual(result.unresolved_attacks, {})

    def test_sample_case_health_and_exports(self) -> None:
        case = load_uav_case()
        result = evaluate_case(case)
        health = assess_case_health(case, result)

        self.assertEqual(health.score, 100)
        self.assertIn("AssuranceCasePackage", sacm_exchange_xml(case, result))
        self.assertIn("A<sup>2</sup>PEC", html_report(case, result, health))
        self.assertIn("e7*", events_csv(case, result))
        self.assertIn("SHA-256", integrity_manifest(case))

    def test_repository_keeps_immutable_versions(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repository = CaseRepository(Path(directory) / "cases.db")
            case = load_uav_case()
            first = repository.save_version(case, "Reviewer A", "Baseline")
            case.title = "Revised title"
            second = repository.save_version(case, "Reviewer B", "Revision")

            self.assertEqual((first, second), (1, 2))
            self.assertEqual(repository.load_version(case.case_id, 1).title, "AI-enabled UAV detect-and-avoid assurance")
            self.assertEqual(repository.load_version(case.case_id, 2).title, "Revised title")

    def test_unapproved_case_is_flagged(self) -> None:
        case = load_uav_case()
        case.reviews = []
        health = assess_case_health(case, evaluate_case(case))

        self.assertTrue(any(issue.code == "TOP_CLAIM_UNAPPROVED" for issue in health.issues))

    def test_case_diff_reports_structural_and_state_changes(self) -> None:
        before = load_uav_case()
        after = load_uav_case()
        after.claims[0].title = "Revised perception validity"
        after.events = [event for event in after.events if event.id != "e11"]
        diff = compare_cases(before, after)

        self.assertIn("C1", diff.modified_claims)
        self.assertIn("e11", diff.removed_events)
        self.assertTrue(diff.state_changes)

    def test_oscal_export_and_import(self) -> None:
        case = load_uav_case()
        exported = oscal_assessment_results(case, evaluate_case(case))
        imported = case_from_oscal(exported)

        self.assertIn("assessment-results", exported)
        self.assertEqual(len(imported.claims), len(case.events))
        self.assertEqual(len(imported.evidence), len(case.evidence))

    def test_webhook_normalization(self) -> None:
        event = normalize_webhook(
            "github",
            {"workflow_run": {"name": "Security tests", "conclusion": "failure"}},
            event_id="e99",
            target_claim="C1",
            time="t9",
        )

        self.assertEqual(event.kind, "Rebut")
        self.assertEqual(event.target_id, "C1")

    def test_custom_pdf_report(self) -> None:
        case = load_uav_case()
        evaluation = evaluate_case(case)
        health = assess_case_health(case, evaluation)
        data = pdf_report(
            case,
            evaluation,
            health,
            ReportOptions(
                cover_title="University Assurance Review",
                author="Assurance Team",
                organization="Research Lab",
                include_events=False,
            ),
        )

        self.assertTrue(data.startswith(b"%PDF"))
        self.assertGreater(len(data), 3000)

    def test_example_library_and_domain_templates_evaluate(self) -> None:
        self.assertIn("Cloud platform security", example_case_names())
        self.assertEqual(template_case_names(), example_case_names())
        for name in example_case_names():
            case = load_example_case(name)
            evaluation = evaluate_case(case)
            health = assess_case_health(case, evaluation)

            self.assertGreater(len(case.claims), 0, name)
            self.assertGreater(len(case.events), 0, name)
            self.assertTrue(evaluation.top_snapshots, name)
            self.assertIn("A<sup>2</sup>PEC", html_report(case, evaluation, health))
        for name in template_case_names():
            case = starter_case_from_template(name)

            self.assertGreater(len(case.claims), 0, name)
            self.assertTrue(all(event.kind == "Support" for event in case.events), name)


if __name__ == "__main__":
    unittest.main()
