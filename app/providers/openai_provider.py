import base64, os
from io import BytesIO
from typing import Any, Dict
import httpx
from PIL import Image
from .base import Provider
from app.prompt import build_system_prompt, build_user_prompt

class OpenAIProvider(Provider):
    def __init__(self):
        self.api_key = os.environ.get("OPENAI_API_KEY")
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY not set")
        self.model = os.environ.get("OPENAI_VISION_MODEL", "gpt-4o-mini")
        self.url = "https://api.openai.com/v1/chat/completions"

    def _img_b64(self, img: Image.Image) -> str:
        buf = BytesIO(); img.save(buf, format="PNG")
        return base64.b64encode(buf.getvalue()).decode("utf-8")

    def analyze(self, image: Image.Image) -> Dict[str, Any]:
        sys = build_system_prompt()
        usr = build_user_prompt()
        b64 = self._img_b64(image)
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": sys},
                {"role": "user", "content": [
                    {"type": "text", "text": usr},
                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}}
                ]}
            ],
            "response_format": {"type": "json_object"}
        }
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        with httpx.Client(timeout=60) as client:
            r = client.post(self.url, headers=headers, json=payload)
            r.raise_for_status()
            data = r.json()
        text = data["choices"][0]["message"]["content"]
        import json as _json
        return _json.loads(text)
