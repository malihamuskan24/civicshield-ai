import math
import unittest
from unittest.mock import MagicMock, patch

import numpy as np

from app.services import embedding_service


class TestEmbeddingService(unittest.TestCase):
    def setUp(self):
        embedding_service.reset_model_cache()

    def tearDown(self):
        embedding_service.reset_model_cache()

    def test_lazy_loading_not_loaded_at_import(self):
        self.assertFalse(embedding_service.is_model_loaded())

    def test_passage_prefix_formatting(self):
        text = embedding_service.build_issue_passage(
            title="Broken streetlight",
            category="Street Lighting & Electrical",
            description="Pole #12 has been dark for 3 nights.",
            visual_summary="Unlit streetlamp at road corner",
        )
        self.assertTrue(text.startswith("passage: "))
        self.assertIn("Broken streetlight", text)
        self.assertIn("Unlit streetlamp", text)

    def test_singleton_normalized_384d_output(self):
        fake_vec = np.full(384, 2.0, dtype=np.float32)  # Unnormalized on purpose
        mock_model = MagicMock()
        mock_model.encode.return_value = fake_vec

        with patch("sentence_transformers.SentenceTransformer", return_value=mock_model) as mock_cls:
            res1 = embedding_service.generate_issue_embedding(
                title="Pothole",
                description="Large pothole on main road",
            )
            res2 = embedding_service.generate_issue_embedding(
                title="Water leak",
                description="Pipe leaking near corner",
            )

        self.assertEqual(mock_cls.call_count, 1)
        self.assertTrue(embedding_service.is_model_loaded())
        self.assertEqual(res1.status, "completed")
        self.assertEqual(res1.dimensions, 384)
        self.assertIsNotNone(res1.vector)
        self.assertEqual(len(res1.vector), 384)
        l2_norm = math.sqrt(sum(v * v for v in res1.vector))
        self.assertAlmostEqual(l2_norm, 1.0, places=4)
        self.assertEqual(res2.status, "completed")

        # Verify 'passage: ' prefix and normalize_embeddings=True were passed
        first_call_args, first_call_kwargs = mock_model.encode.call_args_list[0]
        self.assertTrue(first_call_args[0].startswith("passage: "))
        self.assertTrue(first_call_kwargs.get("normalize_embeddings"))

    def test_dimension_mismatch_fails_gracefully(self):
        mock_model = MagicMock()
        mock_model.encode.return_value = np.ones(768, dtype=np.float32)

        with patch("sentence_transformers.SentenceTransformer", return_value=mock_model):
            res = embedding_service.generate_issue_embedding(
                title="Test",
                description="Wrong embedding dimension",
            )

        self.assertEqual(res.status, "failed")
        self.assertIsNone(res.vector)
        self.assertIn("384", res.error or "")

    def test_model_load_failure_handled_gracefully(self):
        with patch("sentence_transformers.SentenceTransformer", side_effect=OSError("Offline cache missing")):
            res = embedding_service.generate_issue_embedding(
                title="Test",
                description="Model download failure",
            )

        self.assertEqual(res.status, "failed")
        self.assertIsNone(res.vector)
        self.assertFalse(embedding_service.is_model_loaded())
        self.assertIn("Offline cache missing", res.error or "")


if __name__ == "__main__":
    unittest.main()
