import base64
from io import BytesIO
from typing import List, Dict, Any
from PIL import Image, ImageDraw

def encode_png_b64(img: Image.Image) -> str:
    buf = BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("utf-8")

def draw_boxes(img: Image.Image, detections: List[Dict[str, Any]]) -> Image.Image:
    out = img.convert("RGB").copy()
    dr = ImageDraw.Draw(out)
    W, H = out.size
    
    colors = {
        "crack_minor": (255, 165, 0),
        "crack_major": (255, 0, 0),
        "water_logging": (0, 191, 255),
        "tyre_damaged": (220, 20, 60),
        "tyre_ok": (50, 205, 50)
    }
    
    for det in detections:
        bbox = det.get("bbox")
        if not bbox: 
            continue
        
        det_type = det.get("type", "unknown")
        color = colors.get(det_type, (255, 255, 255))
        
        x, y, w, h = bbox["x"], bbox["y"], bbox["w"], bbox["h"]
        xyxy = [x*W, y*H, (x+w)*W, (y+h)*H]
        
        dr.rectangle(xyxy, outline=color, width=4)
        
        confidence = det.get('confidence', 0)
        label = f"{det_type.replace('_', ' ').title()} ({confidence:.2f})"
        dr.text((xyxy[0] + 4, xyxy[1] + 4), label, fill=color)
    
    return out
