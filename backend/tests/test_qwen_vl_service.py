import base64
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
from PIL import Image

from app.core.config import Settings
from app.services.qwen_vl_service import analyze_issue_image, prepare_resized_image_base64


class TestQwenVLService(unittest.IsolatedAsyncioTestCase):
    def _create_temp_image(self, size=(2000, 1200)) -> Path:
        tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
        tmp.close()
        path = Path(tmp.name)
        img = Image.new("RGBA", size, (100, 120, 140, 255))
        img.save(path, format="PNG")
        return path

    def test_pillow_resizes_large_image_without_modifying_original(self):
        img_path = self._create_temp_image(size=(2000, 1200))
        try:
            b64 = prepare_resized_image_base64(img_path, max_dim=768)
            decoded = base64.b64decode(b64)
            with Image.open(io.BytesIO(decoded)) as resized:
                self.assertLessEqual(max(resized.size), 768)
                self.assertEqual(resized.format, "JPEG")

            with Image.open(img_path) as original:
                self.assertEqual(original.size, (2000, 1200))
        finally:
            img_path.unlink(missing_ok=True)

    async def test_analyze_success_parses_json_and_reads_settings(self):
        img_path = self._create_temp_image(size=(1200, 900))
        try:
            fake_ollama_payload = {
                "message": {
                    "content": json.dumps(
                        {
                            "predicted_category": "Roads & Infrastructure",
                            "predicted_severity": "high",
                            "suggested_department_slug": "roads-infrastructure",
                            "visual_summary": "Deep asphalt pothole across one lane.",
                            "is_valid_civic_issue": True,
                            "confidence": 0.91,
                        }
                    )
                }
            }
            mock_response = MagicMock()
            mock_response.raise_for_status = MagicMock()
            mock_response.json.return_value = fake_ollama_payload

            mock_client = AsyncMock()
            mock_client.post.return_value = mock_response
            mock_client.__aenter__.return_value = mock_client
            mock_client.__aexit__.return_value = False

            custom_settings = Settings(
                OLLAMA_BASE_URL="http://127.0.0.1:11434",
                OLLAMA_VL_MODEL="qwen3-vl:2b",
                OLLAMA_TIMEOUT_SECONDS=45.0,
                OLLAMA_IMAGE_MAX_DIM=512,
            )

            with (
                patch("app.services.qwen_vl_service.get_settings", return_value=custom_settings),
                patch("app.services.qwen_vl_service.httpx.AsyncClient", return_value=mock_client),
            ):
                result = await analyze_issue_image(
                    image_path=img_path,
                    title="Pothole",
                    description="Deep pothole on main road",
                    citizen_category="Roads & Infrastructure",
                )

            self.assertEqual(result.status, "completed")
            self.assertEqual(result.model_name, "qwen3-vl:2b")
            self.assertEqual(result.predicted_severity, "high")
            self.assertEqual(result.suggested_department_slug, "roads-infrastructure")
            self.assertAlmostEqual(result.confidence, 0.91)
            called_url = mock_client.post.call_args.args[0]
            self.assertEqual(called_url, "http://127.0.0.1:11434/api/chat")
            self.assertEqual(mock_client.post.call_args.kwargs["json"]["model"], "qwen3-vl:2b")
        finally:
            img_path.unlink(missing_ok=True)

    async def test_ollama_unavailable_returns_failed_gracefully(self):
        img_path = self._create_temp_image(size=(640, 480))
        try:
            mock_client = AsyncMock()
            mock_client.post.side_effect = httpx.ConnectError("Connection refused")
            mock_client.__aenter__.return_value = mock_client
            mock_client.__aexit__.return_value = False

            with patch("app.services.qwen_vl_service.httpx.AsyncClient", return_value=mock_client):
                result = await analyze_issue_image(
                    image_path=img_path,
                    title="Broken lamp",
                    description="Streetlight out",
                    citizen_category="Street Lighting & Electrical",
                )

            self.assertEqual(result.status, "failed")
            self.assertIn("unavailable", (result.error or "").lower())
        finally:
            img_path.unlink(missing_ok=True)

    async def test_ollama_timeout_returns_failed_gracefully(self):
        img_path = self._create_temp_image(size=(640, 480))
        try:
            mock_client = AsyncMock()
            mock_client.post.side_effect = httpx.ReadTimeout("Timed out")
            mock_client.__aenter__.return_value = mock_client
            mock_client.__aexit__.return_value = False

            with patch("app.services.qwen_vl_service.httpx.AsyncClient", return_value=mock_client):
                result = await analyze_issue_image(
                    image_path=img_path,
                    title="Broken lamp",
                    description="Streetlight out",
                    citizen_category="Street Lighting & Electrical",
                )

            self.assertEqual(result.status, "failed")
            self.assertIn("timed out", (result.error or "").lower())
        finally:
            img_path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
