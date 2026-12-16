import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, MagicMock, patch
import uuid

from fastapi.testclient import TestClient

from app.core.database import get_db
from app.main import app
from app.services import pipeline_service
from app.services.embedding_service import EmbeddingResult
from app.services.qwen_vl_service import VisionAnalysisResult


def _make_fake_session_factory(issue_obj, dept_id=1):
    """Create a minimal context-manager SessionLocal mock for unit tests."""
    added = []

    class FakeSession:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def scalar(self, stmt):
            text_sql = str(stmt)
            if "FROM departments" in text_sql:
                return dept_id
            if "FROM ai_analyses" in text_sql:
                return None
            return issue_obj

        def add(self, obj):
            added.append(obj)

        def commit(self):
            return None

    return (lambda: FakeSession()), added


class TestPipelineService(unittest.IsolatedAsyncioTestCase):
    async def test_pipeline_saves_completed_results_without_private_info(self):
        issue = SimpleNamespace(
            id=uuid.uuid4(),
            title="Live wire near school",
            description="Exposed wire sparking near school gate.",
            category="Street Lighting & Electrical",
            address_text="Abids School Road",
            image_url="/uploads/test.png",
            reporter_name="Secret Name",
            reporter_contact="9999999999",
            severity="medium",
            ai_status="pending",
            embedding=None,
        )
        session_factory, added = _make_fake_session_factory(issue, dept_id=4)

        vision_ok = VisionAnalysisResult(
            status="completed",
            model_name="qwen3-vl:2b",
            predicted_category="Street Lighting & Electrical",
            predicted_severity="critical",
            suggested_department_slug="street-lighting",
            visual_summary="Hanging electrical wire near pedestrian gate.",
            is_valid_civic_issue=True,
            confidence=0.92,
            raw_response={"predicted_severity": "critical"},
        )
        emb_ok = EmbeddingResult(
            vector=[0.1] * 384,
            dimensions=384,
            status="completed",
        )

        with (
            patch("app.services.pipeline_service.analyze_issue_image", return_value=vision_ok) as mock_vision,
            patch("app.services.pipeline_service.generate_issue_embedding", return_value=emb_ok) as mock_emb,
        ):
            await pipeline_service.run_issue_ai_pipeline(issue.id, session_factory=session_factory)

        self.assertEqual(issue.ai_status, "completed")
        self.assertEqual(issue.severity, "critical")
        self.assertEqual(len(issue.embedding), 384)
        self.assertEqual(len(added), 1)
        ai_row = added[0]
        self.assertEqual(ai_row.suggested_department_id, 4)
        self.assertFalse(ai_row.raw_response["severity_recommendation"]["is_official_determination"])

        # Ensure private reporter info was never passed to AI services or stored in AI payload
        self.assertNotIn("Secret Name", str(mock_vision.call_args))
        self.assertNotIn("9999999999", str(mock_vision.call_args))
        self.assertNotIn("Secret Name", str(mock_emb.call_args))
        self.assertNotIn("9999999999", str(ai_row.raw_response))

    async def test_pipeline_handles_ollama_offline_gracefully(self):
        issue = SimpleNamespace(
            id=uuid.uuid4(),
            title="Pothole on street",
            description="Moderate pothole.",
            category="Roads & Infrastructure",
            address_text="Hyderabad",
            image_url="/uploads/test.png",
            severity="medium",
            ai_status="pending",
            embedding=None,
        )
        session_factory, added = _make_fake_session_factory(issue, dept_id=None)

        vision_fail = VisionAnalysisResult(
            status="failed",
            model_name="qwen3-vl",
            error="Ollama service is unavailable at 'http://localhost:11434'.",
        )
        emb_fail = EmbeddingResult(
            vector=None,
            dimensions=0,
            status="failed",
            error="Offline test",
        )

        with (
            patch("app.services.pipeline_service.analyze_issue_image", return_value=vision_fail),
            patch("app.services.pipeline_service.generate_issue_embedding", return_value=emb_fail),
        ):
            await pipeline_service.run_issue_ai_pipeline(issue.id, session_factory=session_factory)

        self.assertEqual(issue.ai_status, "failed")
        self.assertEqual(len(added), 1)
        self.assertIn("unavailable", added[0].visual_summary.lower())
        self.assertEqual(added[0].raw_response["vision_status"], "failed")

    async def test_ollama_calls_are_serialized_by_semaphore(self):
        active_count = 0
        max_concurrent = 0

        async def slow_vision(**_):
            nonlocal active_count, max_concurrent
            active_count += 1
            max_concurrent = max(max_concurrent, active_count)
            await asyncio.sleep(0.05)
            active_count -= 1
            return VisionAnalysisResult(
                status="failed",
                model_name="qwen3-vl",
                error="Simulated offline",
            )

        issue1 = SimpleNamespace(
            id=uuid.uuid4(),
            title="Issue 1",
            description="Desc 1",
            category="Roads & Infrastructure",
            address_text=None,
            image_url="/uploads/a.png",
            severity="medium",
            ai_status="pending",
            embedding=None,
        )
        issue2 = SimpleNamespace(
            id=uuid.uuid4(),
            title="Issue 2",
            description="Desc 2",
            category="Roads & Infrastructure",
            address_text=None,
            image_url="/uploads/b.png",
            severity="medium",
            ai_status="pending",
            embedding=None,
        )
        sf1, _ = _make_fake_session_factory(issue1)
        sf2, _ = _make_fake_session_factory(issue2)
        emb_fail = EmbeddingResult(vector=None, dimensions=0, status="failed", error="skip")

        with (
            patch("app.services.pipeline_service.analyze_issue_image", side_effect=slow_vision),
            patch("app.services.pipeline_service.generate_issue_embedding", return_value=emb_fail),
        ):
            await asyncio.gather(
                pipeline_service.run_issue_ai_pipeline(issue1.id, session_factory=sf1),
                pipeline_service.run_issue_ai_pipeline(issue2.id, session_factory=sf2),
            )

        self.assertEqual(max_concurrent, 1)


class TestSubmissionBackgroundTaskWiring(unittest.TestCase):
    def test_submit_issue_returns_immediately_and_schedules_background_task(self):
        created_issue = SimpleNamespace(
            id=uuid.uuid4(),
            tracking_code="CS-TEST99",
            title="Broken streetlight",
            category="Street Lighting & Electrical",
            status="open",
            ai_status="pending",
            image_url="/uploads/fake.png",
            latitude=17.385,
            longitude=78.4867,
            created_at=datetime.now(timezone.utc),
        )

        app.dependency_overrides[get_db] = lambda: MagicMock()
        try:
            with (
                patch("app.api.v1.public_issues.save_issue_photo", new=AsyncMock(return_value="/uploads/fake.png")),
                patch("app.api.v1.public_issues.create_public_issue", return_value=created_issue),
                patch("app.api.v1.public_issues.run_issue_ai_pipeline", new=AsyncMock()) as mock_bg,
            ):
                client = TestClient(app)
                resp = client.post(
                    "/api/v1/issues",
                    data={
                        "title": "Broken streetlight",
                        "description": "Lamp pole dark near corner.",
                        "category": "Street Lighting & Electrical",
                        "latitude": "17.385",
                        "longitude": "78.4867",
                    },
                    files={"photo": ("test.png", b"fake-png-bytes", "image/png")},
                )
        finally:
            app.dependency_overrides.clear()

        self.assertEqual(resp.status_code, 201)
        body = resp.json()
        self.assertEqual(body["tracking_code"], "CS-TEST99")
        self.assertEqual(body["ai_status"], "pending")
        mock_bg.assert_awaited_once_with(created_issue.id)


if __name__ == "__main__":
    unittest.main()
