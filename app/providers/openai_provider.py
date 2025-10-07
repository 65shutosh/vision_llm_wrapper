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
        result = _json.loads(text)
        
        # Transform response to ensure it matches our expected format
        return self._transform_response(result)
    
    def _transform_response(self, raw_response: Dict[str, Any]) -> Dict[str, Any]:
        """Transform the raw OpenAI response to match our expected schema"""
        
        # If it already has the correct format, return as-is
        if "detections" in raw_response and isinstance(raw_response["detections"], list):
            return raw_response
        
        # Otherwise, try to transform the response
        detections = []
        metrics = {
            "cracked_length_estimate_m": None,
            "water_area_percent": None,
            "tyre_damage_category": None
        }
        explanation = raw_response.get("explanation", "Analysis completed")
        
        # Handle different response formats that GPT might return
        for key, value in raw_response.items():
            if key in ["tyre_damage", "tyre_damaged"] and isinstance(value, dict):
                if value.get("exists", True) and value.get("type"):
                    detection = {
                        "type": value.get("type", "tyre_damaged"),
                        "confidence": self._normalize_confidence(value.get("confidence", 0.5)),
                        "severity": value.get("severity"),
                        "bbox": value.get("bbox")
                    }
                    detections.append(detection)
                    metrics["tyre_damage_category"] = value.get("severity", "detected")
            
            elif key in ["water_logging", "water"] and isinstance(value, dict):
                if value.get("exists", True) and value.get("type"):
                    detection = {
                        "type": "water_logging",
                        "confidence": self._normalize_confidence(value.get("confidence", 0.5)),
                        "severity": value.get("severity"),
                        "bbox": value.get("bbox")
                    }
                    detections.append(detection)
                    metrics["water_area_percent"] = value.get("area_percent")
            
            elif key in ["wall_cracks", "cracks"] and isinstance(value, dict):
                if value.get("exists", True) and value.get("type"):
                    detection = {
                        "type": value.get("type", "crack_minor"),
                        "confidence": self._normalize_confidence(value.get("confidence", 0.5)),
                        "severity": value.get("severity"),
                        "bbox": value.get("bbox")
                    }
                    detections.append(detection)
                    metrics["cracked_length_estimate_m"] = value.get("length_m")
        
        return {
            "detections": detections,
            "metrics": metrics,
            "explanation": explanation
        }
    
    def _normalize_confidence(self, confidence) -> float:
        """Convert confidence to a float between 0 and 1"""
        if isinstance(confidence, str):
            confidence_map = {
                "very_low": 0.1, "low": 0.3, "medium": 0.5, 
                "high": 0.8, "very_high": 0.95
            }
            return confidence_map.get(confidence.lower(), 0.5)
        elif isinstance(confidence, (int, float)):
            return max(0.0, min(1.0, float(confidence)))
        else:
            return 0.5
