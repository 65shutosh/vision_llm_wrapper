from typing import Any, Dict
from PIL import Image, ImageStat
from .base import Provider

class MockProvider(Provider):
    def analyze(self, image: Image.Image) -> Dict[str, Any]:
        mean = ImageStat.Stat(image.convert("L")).mean[0]
        detections = []
        metrics = {"cracked_length_estimate_m": None, "water_area_percent": None, "tyre_damage_category": None}

        if mean < 90:
            detections.append({
                "type": "water_logging",
                "severity": "moderate",
                "confidence": 0.62,
                "bbox": {"x": 0.1, "y": 0.6, "w": 0.5, "h": 0.3}
            })
            metrics["water_area_percent"] = 15.0

        if mean > 180:
            detections.append({
                "type": "crack_minor",
                "severity": "minor",
                "confidence": 0.58,
                "bbox": {"x": 0.3, "y": 0.2, "w": 0.4, "h": 0.05}
            })
            metrics["cracked_length_estimate_m"] = 1.2

        detections.append({"type": "tyre_ok", "severity": None, "confidence": 0.55, "bbox": None})
        metrics["tyre_damage_category"] = "none"

        explanation = "Mock based on brightness; replace with a real Vision-LLM provider."
        return {"detections": detections, "metrics": metrics, "explanation": explanation}
