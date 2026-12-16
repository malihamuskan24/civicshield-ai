import unittest

from app.services.severity_service import ADVISORY_NOTE, score_issue_severity


class TestSeverityService(unittest.TestCase):
    def test_low_severity_sanitation_issue(self):
        result = score_issue_severity(
            title="Leaves piled near park bench",
            description="Dry leaves need sweeping near the walking path.",
            category="Sanitation & Waste",
        )
        self.assertEqual(result.level, "low")
        self.assertGreaterEqual(result.score, 0)
        self.assertLess(result.score, 30)
        self.assertFalse(result.is_official_determination)
        self.assertEqual(result.advisory_note, ADVISORY_NOTE)
        self.assertGreaterEqual(len(result.reasons), 2)

    def test_medium_severity_standard_pothole(self):
        result = score_issue_severity(
            title="Pothole on lane",
            description="Moderate pothole causing bumpy rides for two-wheelers.",
            category="Roads & Infrastructure",
        )
        self.assertEqual(result.level, "medium")
        self.assertGreaterEqual(result.score, 30)
        self.assertLess(result.score, 55)

    def test_high_severity_with_context_amplifier(self):
        result = score_issue_severity(
            title="Blocked drain near school gate",
            description="Stormwater blocked on the sidewalk.",
            category="Water & Drainage",
            address_text="Near Government School, Abids",
        )
        self.assertEqual(result.level, "high")
        self.assertGreaterEqual(result.score, 55)
        self.assertLess(result.score, 80)
        self.assertTrue(any("blocked drain" in r for r in result.reasons))
        self.assertTrue(any("school" in r for r in result.reasons))

    def test_open_manhole_no_double_counting(self):
        result = score_issue_severity(
            title="Open manhole on street",
            description="Uncovered manhole needs immediate barricade.",
            category="Roads & Infrastructure",
        )
        manhole_reasons = [r for r in result.reasons if "manhole" in r]
        self.assertEqual(len(manhole_reasons), 1)
        self.assertEqual(result.score, 65)
        self.assertEqual(result.level, "high")

    def test_critical_severity_clamped_to_100(self):
        result = score_issue_severity(
            title="Sparking live wire near hospital main road",
            description="Exposed wire sparking after rain causing electrocution danger.",
            category="Street Lighting & Electrical",
            address_text="Main Road Hospital Junction",
            vision_severity="critical",
            vision_confidence=0.95,
        )
        self.assertEqual(result.level, "critical")
        self.assertLessEqual(result.score, 100)
        self.assertGreaterEqual(result.score, 80)
        self.assertFalse(result.is_official_determination)

    def test_vision_severity_contribution(self):
        base = score_issue_severity(
            title="Road issue",
            description="Damaged pavement reported.",
            category="Roads & Infrastructure",
        )
        with_vision = score_issue_severity(
            title="Road issue",
            description="Damaged pavement reported.",
            category="Roads & Infrastructure",
            vision_severity="high",
            vision_confidence=1.0,
        )
        self.assertGreater(with_vision.score, base.score)
        self.assertTrue(any("Qwen3-VL" in r for r in with_vision.reasons))


if __name__ == "__main__":
    unittest.main()
