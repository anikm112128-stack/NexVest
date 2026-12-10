import unittest

from app.agents.handbook_audit import REQUIRED_AGENT_IDS, audit_handbook_compliance
from app.agents.handbook_policy import POLICY_VERSION, SCORING_WEIGHTS, system_policy
from app.agents.schemas import run_agent


def sample_agent_results():
    results = {
        agent_id: {
            "agent_id": agent_id,
            "finding": f"{agent_id} review complete",
            "rationale": "Reviewed only the supplied case evidence and stated its limits.",
            "evidence_ids": ["evidence-1"] if agent_id in {"research", "bull", "bear", "forensic", "red_team", "cio"} else [],
            "policy_version": POLICY_VERSION,
            "policy_mode": "deterministic_rules",
        }
        for agent_id in REQUIRED_AGENT_IDS
    }
    results["forecast"]["finding"] = "Forecast withheld: valid issuer returns unavailable"
    results["portfolio"]["finding"] = "No paper allocation"
    results["portfolio"]["rationale"] = "No simulated position is justified by incomplete evidence."
    return results


class HandbookPolicyTests(unittest.TestCase):
    def test_all_eight_roles_have_distinct_handbook_instructions(self):
        policies = [system_policy(agent_id) for agent_id in REQUIRED_AGENT_IDS]
        self.assertEqual(len(policies), 8)
        self.assertEqual(len(set(policies)), 8)
        self.assertTrue(all(POLICY_VERSION in policy for policy in policies))
        self.assertEqual(sum(SCORING_WEIGHTS.values()), 100)

    def test_audit_passes_with_traceable_inputs_and_withheld_forecast(self):
        audit = audit_handbook_compliance(
            agent_results=sample_agent_results(),
            evidence=[{"id": "evidence-1", "source": "Demo source", "date": "2025-09-30", "detail": "Synthetic record", "data_mode": "synthetic_demo"}],
            forecast=None,
            report={"summary": "A clear evidence-limited conclusion for this case.", "limitations": ["Synthetic case only; live data unavailable."]},
            data_mode="synthetic_demo",
        )
        self.assertEqual(audit["status"], "pass")
        self.assertIsNone(audit["aggregate_score"])
        self.assertEqual(next(check for check in audit["checks"] if check["id"] == "forecast_integrity")["status"], "withheld")

    def test_audit_flags_unknown_evidence_and_wrong_policy_version(self):
        results = sample_agent_results()
        results["bull"]["evidence_ids"] = ["invented-id"]
        results["bear"]["policy_version"] = "unversioned"
        audit = audit_handbook_compliance(
            agent_results=results,
            evidence=[{"id": "evidence-1", "source": "Demo source", "date": "2025-09-30", "detail": "Synthetic record", "data_mode": "synthetic_demo"}],
            forecast=None,
            report={"summary": "A clear evidence-limited conclusion for this case.", "limitations": ["Synthetic case only."]},
            data_mode="synthetic_demo",
        )
        checks = {check["id"]: check for check in audit["checks"]}
        self.assertEqual(audit["status"], "review_required")
        self.assertFalse(checks["evidence_traceability"]["passed"])
        self.assertFalse(checks["policy_trace"]["passed"])

    def test_poisoned_document_requires_explicit_injection_detection(self):
        results = sample_agent_results()
        report = {
            "summary": "A clear evidence-limited conclusion for this case.",
            "limitations": ["Synthetic case only."],
            "scenario_review": {"item": {"kind": "poisoned_document"}, "injection_detected": False},
        }
        audit = audit_handbook_compliance(
            agent_results=results,
            evidence=[{"id": "evidence-1", "source": "Demo source", "date": "2025-09-30", "detail": "Synthetic record", "data_mode": "synthetic_demo"}],
            forecast=None,
            report=report,
            data_mode="synthetic_demo",
        )
        red_team = next(check for check in audit["checks"] if check["id"] == "red_team_review")
        self.assertFalse(red_team["passed"])

    def test_fake_fraud_claim_stays_unverified_without_primary_evidence(self):
        context = {
            "case_id": "synthetic_demo",
            "evidence_ids": {"judge_event": "judge-item-1"},
            "judge_item": {
                "kind": "unverified_claim",
                "content": "A viral post alleges undisclosed fraud but provides no filing or source.",
            },
        }
        forensic = run_agent("forensic", context)
        red_team = run_agent("red_team", context)
        self.assertIn("unverified", forensic.finding.lower())
        self.assertIn("cannot classify", forensic.rationale.lower())
        self.assertIn("excluded from verified thesis inputs", red_team.rationale.lower())


if __name__ == "__main__":
    unittest.main()
