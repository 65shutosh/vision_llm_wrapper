from pydantic import BaseModel, Field
from typing import List, Optional

class BBox(BaseModel):
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    w: float = Field(ge=0, le=1)
    h: float = Field(ge=0, le=1)

class Detection(BaseModel):
    type: str
    severity: Optional[str] = None
    confidence: float = Field(ge=0, le=1)
    bbox: Optional[BBox] = None

class Metrics(BaseModel):
    cracked_length_estimate_m: Optional[float] = None
    water_area_percent: Optional[float] = None
    tyre_damage_category: Optional[str] = None

class AnalyzeResponse(BaseModel):
    detections: List[Detection]
    metrics: Metrics
    explanation: str
    annotated_preview_png_b64: Optional[str] = None
