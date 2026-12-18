import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import jwt

from fastapi.testclient import TestClient

from app.core.database import get_db
from app.core.security import (
    create_access_token,
    decode_access_token,
    get_current_admin_user,
    hash_password,
    verify_password,
)
from app.main import app
from app.models import AdminUser, CitizenUser, Department, DuplicateCandidate, Issue
from app.services import duplicate_service

TEST_JWT_SECRET = "civicshield-test-secret-key-at-least-32-bytes"


class FakeScalarResult:
    """Mimics SQLAlchemy ScalarResult: iterable with .all()."""

    def __init__(self, rows):
        self._rows = list(rows)

    def __iter__(self):
        return iter(self._rows)

    def all(self):
        return list(self._rows)


class FakeSession:
    """Minimal context-manager SessionLocal mock for unit tests."""

    def __init__(self, scalars_result=None, scalar_result=None, execute_result=None):
        self._scalars_result = FakeScalarResult(scalars_result or [])
        self._scalar_result = scalar_result
        self._execute_result = execute_result or []
        self.added = []
        self.deleted = []
        self.committed = False

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def scalar(self, stmt):
        if hasattr(self, "_scalar_results") and self._scalar_results:
            return self._scalar_results.pop(0)
        return self._scalar_result

    def scalars(self, stmt):
        return self._scalars_result

    def execute(self, stmt):
        if hasattr(self, "_execute_result") and self._execute_result:
            rows = self._execute_result.pop(0)
            return FakeScalarResult(rows)
        return FakeScalarResult([])

    def add(self, obj):
        self.added.append(obj)

    def delete(self, obj):
        self.deleted.append(obj)

    def commit(self):
        self.committed = True

    def refresh(self, obj):
        pass

    def get(self, model, ident):
        if self._scalar_result is not None:
            return self._scalar_result
        return None


class TestAdminAuth(unittest.TestCase):
    def setUp(self):
        self.secret_patch = patch(
            "app.core.security.settings.JWT_SECRET_KEY",
            TEST_JWT_SECRET,
        )
        self.secret_patch.start()

    def tearDown(self):
        self.secret_patch.stop()

    def test_password_hash_and_verify(self):
        hashed = hash_password("admin123")
        self.assertTrue(verify_password("admin123", hashed))
        self.assertFalse(verify_password("wrong", hashed))

    def test_access_token_roundtrip(self):
        token = create_access_token(
            subject="admin@civicshield.local", extra_claims={"role": "admin"}
        )
        payload = decode_access_token(token)
        self.assertEqual(payload["sub"], "admin@civicshield.local")
        self.assertEqual(payload["role"], "admin")
        self.assertIn("exp", payload)
        self.assertIn("iat", payload)

    def test_decode_wrong_secret_raises(self):
        token = create_access_token(subject="admin@civicshield.local")
        with patch(
            "app.core.security.settings.JWT_SECRET_KEY",
            "different-civicshield-test-secret-key-32-bytes",
        ):
            with self.assertRaises(Exception):
                decode_access_token(token)


class TestAdminLoginEndpoint(unittest.TestCase):
    def _make_client(self, admin):
        def override_get_db():
            yield FakeSession(scalar_result=admin)

        app.dependency_overrides[get_db] = override_get_db
        return TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()

    def test_login_success_returns_token(self):
        admin = AdminUser(
            id=1,
            email="admin@civicshield.local",
            full_name="Lead Admin",
            password_hash=hash_password("admin123"),
            role="admin",
        )
        client = self._make_client(admin)
        resp = client.post(
            "/api/v1/admin/auth/login",
            json={"email": "admin@civicshield.local", "password": "admin123"},
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertIn("access_token", body)
        self.assertEqual(body["token_type"], "bearer")

    def test_login_wrong_password_returns_401(self):
        admin = AdminUser(
            id=1,
            email="admin@civicshield.local",
            full_name="Lead Admin",
            password_hash=hash_password("admin123"),
            role="admin",
        )
        client = self._make_client(admin)
        resp = client.post(
            "/api/v1/admin/auth/login",
            json={"email": "admin@civicshield.local", "password": "wrong"},
        )
        self.assertEqual(resp.status_code, 401)

    def test_login_unknown_email_returns_401(self):
        def override_get_db():
            yield FakeSession(scalar_result=None)

        app.dependency_overrides[get_db] = override_get_db
        client = TestClient(app)
        resp = client.post(
            "/api/v1/admin/auth/login",
            json={"email": "nope@example.com", "password": "x"},
        )
        self.assertEqual(resp.status_code, 401)
        app.dependency_overrides.clear()


class TestCitizenAuthEndpoints(unittest.TestCase):
    def tearDown(self):
        app.dependency_overrides.clear()

    def test_citizen_register_and_login(self):
        citizen = CitizenUser(
            id=uuid.uuid4(),
            email="citizen@example.test",
            full_name="Citizen User",
            password_hash=hash_password("citizen-password"),
        )

        def override_existing_none():
            yield FakeSession(scalar_result=None)

        app.dependency_overrides[get_db] = override_existing_none
        client = TestClient(app)
        register = client.post(
            "/api/v1/citizens/register",
            json={
                "email": "citizen@example.test",
                "full_name": "Citizen User",
                "password": "citizen-password",
            },
        )
        self.assertEqual(register.status_code, 201)

        def override_citizen():
            yield FakeSession(scalar_result=citizen)

        app.dependency_overrides[get_db] = override_citizen
        login = client.post(
            "/api/v1/citizens/login",
            json={
                "email": "citizen@example.test",
                "password": "citizen-password",
            },
        )
        self.assertEqual(login.status_code, 200)
        self.assertIn("access_token", login.json())


class TestAdminAuthorization(unittest.TestCase):
    def setUp(self):
        self.secret_patch = patch(
            "app.core.security.settings.JWT_SECRET_KEY",
            TEST_JWT_SECRET,
        )
        self.secret_patch.start()

    def tearDown(self):
        self.secret_patch.stop()
        app.dependency_overrides.clear()

    def _override_db(self, admin):
        def override_get_db():
            yield FakeSession(scalar_result=admin)

        app.dependency_overrides[get_db] = override_get_db

    def test_unauthenticated_access_returns_401(self):
        self._override_db(None)
        client = TestClient(app)

        resp = client.get("/api/v1/admin/auth/me")

        self.assertEqual(resp.status_code, 401)
        self.assertEqual(resp.headers["x-content-type-options"], "nosniff")
        self.assertEqual(resp.headers["x-frame-options"], "DENY")

    def test_valid_admin_access_returns_200(self):
        admin = AdminUser(
            id=1,
            email="admin@civicshield.local",
            full_name="Lead Admin",
            password_hash="unused",
            role="admin",
        )
        self._override_db(admin)
        client = TestClient(app)
        token = create_access_token(admin.email, extra_claims={"role": admin.role})

        resp = client.get(
            "/api/v1/admin/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["email"], admin.email)

    def test_invalid_jwt_returns_401(self):
        self._override_db(None)
        client = TestClient(app)

        resp = client.get(
            "/api/v1/admin/auth/me",
            headers={"Authorization": "Bearer invalid-token"},
        )

        self.assertEqual(resp.status_code, 401)

    def test_expired_jwt_returns_401(self):
        self._override_db(None)
        client = TestClient(app)
        expired = datetime.now(timezone.utc) - timedelta(minutes=1)
        token = jwt.encode(
            {
                "sub": "admin@civicshield.local",
                "role": "admin",
                "exp": expired,
            },
            TEST_JWT_SECRET,
            algorithm="HS256",
        )

        resp = client.get(
            "/api/v1/admin/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )

        self.assertEqual(resp.status_code, 401)

    def test_non_admin_role_cannot_access_admin_me(self):
        reviewer = AdminUser(
            id=2,
            email="reviewer@example.test",
            full_name="Reviewer",
            password_hash="unused",
            role="reviewer",
        )

        self._override_db(reviewer)
        client = TestClient(app)
        token = create_access_token(reviewer.email, extra_claims={"role": reviewer.role})

        resp = client.get(
            "/api/v1/admin/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )

        self.assertEqual(resp.status_code, 403)


class TestDuplicateService(unittest.TestCase):
    def test_haversine_same_point_is_zero(self):
        dist = duplicate_service._haversine_meters(17.385, 78.4867, 17.385, 78.4867)
        self.assertEqual(dist, 0.0)

    def test_haversine_known_distance(self):
        dist = duplicate_service._haversine_meters(0.0, 0.0, 1.0, 0.0)
        self.assertGreater(dist, 100_000)
        self.assertLess(dist, 120_000)

    def test_cosine_similarity_identical(self):
        vec = [1.0, 0.0, 0.0]
        self.assertAlmostEqual(duplicate_service._cosine_similarity(vec, vec), 1.0)

    def test_cosine_similarity_orthogonal(self):
        self.assertAlmostEqual(
            duplicate_service._cosine_similarity([1.0, 0.0], [0.0, 1.0]), 0.0
        )

    def test_find_potential_duplicates_no_embedding_returns_empty(self):
        issue = SimpleNamespace(
            id=uuid.uuid4(),
            embedding=None,
            latitude=17.385,
            longitude=78.4867,
        )
        self.assertEqual(duplicate_service.find_potential_duplicates(issue), [])

    def test_find_potential_duplicates_filters_by_threshold_and_radius(self):
        issue = SimpleNamespace(
            id=uuid.uuid4(),
            embedding=[1.0, 0.0, 0.0],
            latitude=17.385,
            longitude=78.4867,
        )
        far_issue = SimpleNamespace(
            id=uuid.uuid4(),
            embedding=[1.0, 0.0, 0.0],
            latitude=17.385 + 1.0,
            longitude=78.4867,
        )
        near_dissimilar = SimpleNamespace(
            id=uuid.uuid4(),
            embedding=[0.0, 1.0, 0.0],
            latitude=17.385,
            longitude=78.4867,
        )
        near_similar = SimpleNamespace(
            id=uuid.uuid4(),
            embedding=[0.9, 0.1, 0.0],
            latitude=17.385,
            longitude=78.4867,
        )

        with patch.object(duplicate_service, "SessionLocal") as mock_sl:
            fake_db = FakeSession(
                scalars_result=[far_issue, near_dissimilar, near_similar]
            )
            mock_sl.return_value.__enter__.return_value = fake_db
            results = duplicate_service.find_potential_duplicates(issue)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["candidate_issue"], near_similar)
        self.assertGreaterEqual(results[0]["similarity_score"], 0.80)

    def test_explicit_similarity_threshold_loads_candidates(self):
        issue = SimpleNamespace(
            id=uuid.uuid4(),
            embedding=[1.0, 0.0, 0.0],
            latitude=17.385,
            longitude=78.4867,
        )
        near_similar = SimpleNamespace(
            id=uuid.uuid4(),
            embedding=[0.9, 0.1, 0.0],
            latitude=17.385,
            longitude=78.4867,
        )

        with patch.object(duplicate_service, "SessionLocal") as mock_sl:
            mock_sl.return_value.__enter__.return_value = FakeSession(
                scalars_result=[near_similar]
            )
            results = duplicate_service.find_potential_duplicates(
                issue,
                radius_meters=300,
                similarity_threshold=0.80,
            )

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["candidate_issue"], near_similar)


def _override_admin(admin):
    app.dependency_overrides[get_current_admin_user] = lambda: admin


class TestAdminIssueUpdate(unittest.TestCase):
    def test_update_issue_status_and_department(self):
        issue = Issue(
            id=uuid.uuid4(),
            tracking_code="CS-TEST1",
            title="Pothole",
            description="Deep pothole",
            category="Roads & Infrastructure",
            status="open",
            ai_status="pending",
            latitude=17.385,
            longitude=78.4867,
            department_id=None,
        )
        admin = AdminUser(
            id=1, email="a@b.c", full_name="Admin", password_hash="x", role="admin"
        )

        def override_get_db():
            yield FakeSession(scalar_result=issue)

        app.dependency_overrides[get_db] = override_get_db
        _override_admin(admin)
        try:
            client = TestClient(app)
            resp = client.patch(
                f"/api/v1/admin/issues/{issue.id}",
                json={
                    "status": "in_progress",
                    "department_id": 2,
                    "note": "Assigned to crew",
                },
            )
        finally:
            app.dependency_overrides.clear()

        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["status"], "in_progress")
        self.assertEqual(body["department_id"], 2)

    def test_update_issue_can_clear_department(self):
        issue = Issue(
            id=uuid.uuid4(),
            tracking_code="CS-CLEAR1",
            title="Damaged sign",
            description="Sign needs repair",
            category="Other",
            status="open",
            ai_status="pending",
            latitude=17.385,
            longitude=78.4867,
            department_id=4,
        )
        admin = AdminUser(
            id=1, email="a@b.c", full_name="Admin", password_hash="x", role="admin"
        )

        def override_get_db():
            yield FakeSession(scalar_result=issue)

        app.dependency_overrides[get_db] = override_get_db
        _override_admin(admin)
        try:
            client = TestClient(app)
            resp = client.patch(
                f"/api/v1/admin/issues/{issue.id}",
                json={"department_id": None},
            )
        finally:
            app.dependency_overrides.clear()

        self.assertEqual(resp.status_code, 200)
        self.assertIsNone(resp.json()["department_id"])


class TestAdminIssueSearch(unittest.TestCase):
    def test_search_is_applied_before_pagination(self):
        class CapturingSession(FakeSession):
            def scalars(self, stmt):
                self.issues_stmt = stmt
                return super().scalars(stmt)

        session = CapturingSession(scalar_result=0)
        admin = AdminUser(
            id=1, email="a@b.c", full_name="Admin", password_hash="x", role="admin"
        )

        def override_get_db():
            yield session

        app.dependency_overrides[get_db] = override_get_db
        _override_admin(admin)
        try:
            client = TestClient(app)
            resp = client.get(
                "/api/v1/admin/issues",
                params={"search": "CS-FIND", "limit": 20, "offset": 0},
            )
        finally:
            app.dependency_overrides.clear()

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["total"], 0)
        params = session.issues_stmt.compile().params
        self.assertIn("%CS-FIND%", params.values())


class TestDuplicateList(unittest.TestCase):
    def test_duplicate_list_includes_both_issue_labels(self):
        source_id = uuid.uuid4()
        candidate_id = uuid.uuid4()
        now = datetime.now(timezone.utc)
        duplicate = DuplicateCandidate(
            id=3,
            issue_id=source_id,
            candidate_issue_id=candidate_id,
            similarity_score=0.93,
            distance_meters=18.0,
            review_status="pending",
            created_at=now,
        )
        source = Issue(
            id=source_id,
            tracking_code="CS-SOURCE",
            title="Broken streetlight",
            description="Light is out",
            category="Street Lighting & Electrical",
            status="open",
            ai_status="pending",
            latitude=17.385,
            longitude=78.4867,
        )
        candidate = Issue(
            id=candidate_id,
            tracking_code="CS-MATCH",
            title="Streetlight not working",
            description="No light at night",
            category="Street Lighting & Electrical",
            status="open",
            ai_status="pending",
            latitude=17.385,
            longitude=78.4867,
        )
        admin = AdminUser(
            id=1, email="a@b.c", full_name="Admin", password_hash="x", role="admin"
        )

        def override_get_db():
            yield FakeSession(execute_result=[[(duplicate, source, candidate)]])

        app.dependency_overrides[get_db] = override_get_db
        _override_admin(admin)
        try:
            client = TestClient(app)
            resp = client.get("/api/v1/admin/duplicates")
        finally:
            app.dependency_overrides.clear()

        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()[0]["issue_tracking_code"], "CS-SOURCE")
        self.assertEqual(resp.json()[0]["candidate_tracking_code"], "CS-MATCH")
        self.assertEqual(resp.json()[0]["candidate_title"], "Streetlight not working")

    def test_update_nonexistent_issue_returns_404(self):
        admin = AdminUser(
            id=1, email="a@b.c", full_name="Admin", password_hash="x", role="admin"
        )

        def override_get_db():
            yield FakeSession(scalar_result=None)

        app.dependency_overrides[get_db] = override_get_db
        _override_admin(admin)
        try:
            client = TestClient(app)
            resp = client.patch(
                f"/api/v1/admin/issues/{uuid.uuid4()}",
                json={"status": "resolved"},
            )
        finally:
            app.dependency_overrides.clear()

        self.assertEqual(resp.status_code, 404)


class TestDuplicateReview(unittest.TestCase):
    def test_approve_duplicate_links_issues(self):
        candidate = DuplicateCandidate(
            id=1,
            issue_id=uuid.uuid4(),
            candidate_issue_id=uuid.uuid4(),
            similarity_score=0.9,
            distance_meters=10.0,
            review_status="pending",
            reviewed_by=None,
        )
        issue = Issue(
            id=candidate.issue_id,
            tracking_code="CS-ORIG",
            title="Original",
            description="desc",
            category="Roads & Infrastructure",
            status="open",
            ai_status="pending",
            latitude=17.385,
            longitude=78.4867,
        )
        admin = AdminUser(
            id=1, email="a@b.c", full_name="Admin", password_hash="x", role="admin"
        )

        def fake_get(self, model, ident):
            if model is DuplicateCandidate:
                return candidate
            if model is Issue:
                return issue
            return None

        def override_get_db():
            yield FakeSession(scalar_result=None)

        app.dependency_overrides[get_db] = override_get_db
        _override_admin(admin)
        try:
            with patch.object(FakeSession, "get", fake_get):
                client = TestClient(app)
                resp = client.post(
                    "/api/v1/admin/duplicates/1/review",
                    json={"review_status": "approved", "note": "Same location"},
                )
        finally:
            app.dependency_overrides.clear()

        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["review_status"], "approved")
        self.assertEqual(issue.status, "duplicate")
        self.assertEqual(issue.duplicate_of_id, candidate.candidate_issue_id)


class TestAdminStats(unittest.TestCase):
    def test_stats_returns_aggregates(self):
        admin = AdminUser(
            id=1, email="a@b.c", full_name="Admin", password_hash="x", role="admin"
        )

        class ExecuteResult:
            def __init__(self, rows):
                self.rows = rows

            def all(self):
                return self.rows

        def override_get_db():
            db = FakeSession()
            db._execute_result = [
                [("open", 3), ("resolved", 1)],
                [("Roads & Infrastructure", 2), ("Sanitation & Waste", 2)],
                [("medium", 3), ("high", 1)],
            ]
            # Scalar results consumed in order: total_issues=4, pending_duplicates=0
            db._scalar_results = [4, 0]
            return db

        app.dependency_overrides[get_db] = override_get_db
        _override_admin(admin)
        try:
            client = TestClient(app)
            resp = client.get("/api/v1/admin/stats")
        finally:
            app.dependency_overrides.clear()

        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["total_issues"], 4)
        self.assertEqual(body["issues_by_status"], {"open": 3, "resolved": 1})
        self.assertEqual(body["pending_duplicates"], 0)


if __name__ == "__main__":
    unittest.main()
