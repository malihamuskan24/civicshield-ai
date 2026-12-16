"""Smoke test for Qwen3-VL via local Ollama /api/chat.

Usage:
    python backend/scripts/test_ollama.py <path-to-image>
"""

import base64
import json
import sys
from pathlib import Path

import httpx

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "qwen3-vl"

SYSTEM_PROMPT = (
    "You are a civic infrastructure triage assistant. "
    "Analyze the photo and citizen description, then respond ONLY with valid JSON containing: "
    "predicted_category, predicted_severity (low|medium|high|critical), "
    "suggested_department_slug (roads-infrastructure|sanitation-waste|water-drainage|street-lighting|parks-public-safety), "
    "visual_summary, is_valid_civic_issue (boolean), confidence (0.0-1.0)."
)


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python backend/scripts/test_ollama.py <path-to-image>")
        sys.exit(1)

    image_path = Path(sys.argv[1])
    if not image_path.is_file():
        print(f"Image not found: {image_path}")
        sys.exit(1)

    image_b64 = base64.b64encode(image_path.read_bytes()).decode("utf-8")

    payload = {
        "model": MODEL_NAME,
        "stream": False,
        "format": "json",
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": "Citizen report: Large road damage near main intersection.",
                "images": [image_b64],
            },
        ],
    }

    with httpx.Client(timeout=120.0) as client:
        response = client.post(OLLAMA_URL, json=payload)
        response.raise_for_status()
        data = response.json()

    content = data.get("message", {}).get("content", "")
    print("Raw Ollama content:")
    print(content)
    try:
        parsed = json.loads(content)
        print("\nParsed JSON:")
        print(json.dumps(parsed, indent=2))
    except json.JSONDecodeError:
        print("\nWarning: response was not strict JSON.")


if __name__ == "__main__":
    main()
