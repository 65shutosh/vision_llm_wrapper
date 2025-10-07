import base64
from io import BytesIO
from typing import List, Dict, Any
from PIL import Image, ImageDraw

def encode_png_b64(img: Image.Image) -> str:
    buf = BytesIO(); img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("utf-8")

def draw_boxes(img: Image.Image, detections: List[Dict[str, Any]]) -> Image.Image:
    out = img.convert("RGB").copy()
    dr = ImageDraw.Draw(out)
    W, H = out.size
    for det in detections:
        bbox = det.get("bbox")
        if not bbox: continue
        x, y, w, h = bbox["x"], bbox["y"], bbox["w"], bbox["h"]
        xyxy = [x*W, y*H, (x+w)*W, (y+h)*H]
        dr.rectangle(xyxy, outline=255, width=3)
        label = f"{det.get('type')} ({det.get('confidence', 0):.2f})"
        dr.text((xyxy[0] + 4, xyxy[1] + 4), label, fill=255)
    return out
