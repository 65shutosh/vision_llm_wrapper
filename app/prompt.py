SCHEMA_JSON = {
    "type": "object",
    "properties": {
        "detections": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "type": {"type": "string", "enum": [
                        "crack_minor", "crack_major", "water_logging", "tyre_damaged", "tyre_ok"
                    ]},
                    "severity": {"type": ["string", "null"]},
                    "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                    "bbox": {
                        "type": ["object", "null"],
                        "properties": {
                            "x": {"type": "number", "minimum": 0, "maximum": 1},
                            "y": {"type": "number", "minimum": 0, "maximum": 1},
                            "w": {"type": "number", "minimum": 0, "maximum": 1},
                            "h": {"type": "number", "minimum": 0, "maximum": 1}
                        },
                        "required": ["x", "y", "w", "h"]
                    }
                },
                "required": ["type", "confidence"]
            }
        },
        "metrics": {
            "type": "object",
            "properties": {
                "cracked_length_estimate_m": {"type": ["number", "null"]},
                "water_area_percent": {"type": ["number", "null"]},
                "tyre_damage_category": {"type": ["string", "null"]}
            },
            "required": ["cracked_length_estimate_m", "water_area_percent", "tyre_damage_category"]
        },
        "explanation": {"type": "string"}
    },
    "required": ["detections", "metrics", "explanation"]
}

def build_system_prompt() -> str:
    return (
        "You are a vision inspector. Analyze the image for wall cracks, water logging, and tyre damage. "
        "Return ONLY a single JSON object with this EXACT structure:\n"
        "{\n"
        '  "detections": [\n'
        '    {"type": "crack_minor|crack_major|water_logging|tyre_damaged|tyre_ok", "confidence": 0.0-1.0, "severity": "string|null", "bbox": {"x": 0.0-1.0, "y": 0.0-1.0, "w": 0.0-1.0, "h": 0.0-1.0}}\n'
        "  ],\n"
        '  "metrics": {"cracked_length_estimate_m": null|number, "water_area_percent": null|number, "tyre_damage_category": null|string},\n'
        '  "explanation": "string"\n'
        "}\n"
        "Use confidence as decimal 0.0-1.0. Include bbox coordinates (x,y,w,h) as ratios 0-1 when possible."
    )

def build_user_prompt() -> str:
    return "Analyze this image and return JSON in the exact format specified. No extra text."
