from fastapi import FastAPI, UploadFile, File, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from io import BytesIO
from PIL import Image
import os, time
from collections import defaultdict
from pydantic import BaseModel
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

from app.schemas import AnalyzeResponse
from app.utils import encode_png_b64, draw_boxes
from app.providers.openai_provider import OpenAIProvider

class URLIn(BaseModel):
    url: str

app = FastAPI(title="Vision-LLM Wrapper", version="0.2.0")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize OpenAI provider
provider = OpenAIProvider()

# Rate limiting
RPM = int(os.environ.get("RATE_LIMIT_RPM", "10"))
BURST = int(os.environ.get("RATE_LIMIT_BURST", str(RPM)))
tokens = defaultdict(lambda: BURST)
timestamps = defaultdict(lambda: time.time())

@app.middleware("http")
async def rate_limit(request: Request, call_next):
    ip = request.client.host if request.client else "unknown"
    now = time.time()
    last = timestamps[ip]
    refill = (now - last) * (RPM / 60.0)
    tokens[ip] = min(BURST, tokens[ip] + refill)
    timestamps[ip] = now
    if tokens[ip] < 1.0:
        return JSONResponse({"detail": "Rate limit exceeded"}, status_code=429)
    tokens[ip] -= 1.0
    return await call_next(request)

@app.get("/health")
async def health():
    return {"status": "ok"}

@app.post("/analyze", response_model=AnalyzeResponse)
async def analyze(image: UploadFile = File(...)):
    try:
        content = await image.read()
        pil = Image.open(BytesIO(content)).convert("RGB")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid image: {e}")
    result = provider.analyze(pil)
    preview = draw_boxes(pil, result.get("detections", []))
    result["annotated_preview_png_b64"] = encode_png_b64(preview)
    return JSONResponse(content=result)

import httpx
@app.post("/analyze-url", response_model=AnalyzeResponse)
async def analyze_url(payload: URLIn):
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.get(payload.url)
            r.raise_for_status()
            content = r.content
        pil = Image.open(BytesIO(content)).convert("RGB")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to fetch/parse image: {e}")
    result = provider.analyze(pil)
    preview = draw_boxes(pil, result.get("detections", []))
    result["annotated_preview_png_b64"] = encode_png_b64(preview)
    return JSONResponse(content=result)
