from fastapi import FastAPI, UploadFile, File, HTTPException, Request
from fastapi.responses import JSONResponse, HTMLResponse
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

@app.post("/test-upload")
async def test_upload(image: UploadFile = File(...)):
    """Test endpoint to diagnose image upload issues"""
    try:
        content = await image.read()
        
        # Basic file info
        info = {
            "filename": image.filename,
            "content_type": image.content_type,
            "size": len(content),
            "first_20_bytes": content[:20].hex() if len(content) >= 20 else content.hex()
        }
        
        # Try to detect format
        file_signatures = {
            b'\xff\xd8\xff': 'JPEG',
            b'\x89PNG\r\n\x1a\n': 'PNG',
            b'GIF87a': 'GIF87a',
            b'GIF89a': 'GIF89a',
            b'BM': 'BMP',
        }
        
        detected_format = "Unknown"
        for signature, format_name in file_signatures.items():
            if content.startswith(signature):
                detected_format = format_name
                break
        
        info["detected_format"] = detected_format
        
        # Try PIL
        try:
            pil = Image.open(BytesIO(content))
            info["pil_success"] = True
            info["pil_format"] = pil.format
            info["pil_mode"] = pil.mode
            info["pil_size"] = pil.size
        except Exception as e:
            info["pil_success"] = False
            info["pil_error"] = str(e)
        
        return info
        
    except Exception as e:
        return {"error": str(e)}

@app.post("/analyze", response_model=AnalyzeResponse)
async def analyze(image: UploadFile = File(...)):
    try:
        # Validate file info
        if not image.filename:
            raise HTTPException(status_code=400, detail="No filename provided")
        
        # Check file extension
        allowed_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.tiff', '.tif'}
        file_ext = '.' + image.filename.lower().split('.')[-1] if '.' in image.filename else ''
        
        print(f"Received file: {image.filename}, Content-Type: {image.content_type}, Size: {image.size if hasattr(image, 'size') else 'unknown'}")
        print(f"File extension: {file_ext}")
        
        if file_ext not in allowed_extensions:
            raise HTTPException(
                status_code=400, 
                detail=f"Unsupported file format. File extension '{file_ext}' not in allowed formats: {allowed_extensions}"
            )
        
        # Read and validate content
        content = await image.read()
        if not content:
            raise HTTPException(status_code=400, detail="Empty file received")
        
        print(f"File content size: {len(content)} bytes")
        print(f"First few bytes: {content[:20].hex() if len(content) >= 20 else content.hex()}")
        
        # Check file signature/magic bytes
        file_signatures = {
            b'\xff\xd8\xff': 'JPEG',
            b'\x89PNG\r\n\x1a\n': 'PNG',
            b'GIF87a': 'GIF87a',
            b'GIF89a': 'GIF89a',
            b'BM': 'BMP',
            b'RIFF': 'WEBP (if followed by WEBP)',
            b'II*\x00': 'TIFF (little endian)',
            b'MM\x00*': 'TIFF (big endian)'
        }
        
        detected_format = "Unknown"
        for signature, format_name in file_signatures.items():
            if content.startswith(signature):
                detected_format = format_name
                break
        
        print(f"Detected file format from header: {detected_format}")
        
        # Try to open and validate the image with multiple approaches
        pil = None
        last_error = None
        
        try:
            # Method 1: Direct PIL opening
            pil = Image.open(BytesIO(content))
            print(f"Image format detected: {pil.format}, Mode: {pil.mode}, Size: {pil.size}")
            
        except Exception as e1:
            print(f"Method 1 failed: {e1}")
            last_error = e1
            
            try:
                # Method 2: Try with verify first
                test_image = Image.open(BytesIO(content))
                test_image.verify()  # Verify it's a valid image
                # Reopen after verify (verify closes the file)
                pil = Image.open(BytesIO(content))
                print(f"Method 2 success - Image format: {pil.format}, Mode: {pil.mode}, Size: {pil.size}")
                
            except Exception as e2:
                print(f"Method 2 failed: {e2}")
                last_error = e2
                
                try:
                    # Method 3: Try to force format detection
                    from PIL import ImageFile
                    ImageFile.LOAD_TRUNCATED_IMAGES = True
                    pil = Image.open(BytesIO(content))
                    print(f"Method 3 success - Image format: {pil.format}, Mode: {pil.mode}, Size: {pil.size}")
                    
                except Exception as e3:
                    print(f"Method 3 failed: {e3}")
                    last_error = e3
        
        if pil is None:
            print(f"All image opening methods failed. Last error: {last_error}")
            raise HTTPException(
                status_code=400, 
                detail=f"Cannot process image file '{image.filename}'. "
                       f"Detected format from header: {detected_format}. "
                       f"PIL Error: {str(last_error)}. "
                       f"File size: {len(content)} bytes. "
                       f"Please ensure the file is a valid, non-corrupted image."
            )
        
        try:
            # Convert to RGB
            pil = pil.convert("RGB")
            print(f"Successfully converted to RGB mode")
            
        except Exception as rgb_error:
            print(f"RGB conversion failed: {rgb_error}")
            raise HTTPException(
                status_code=400,
                detail=f"Cannot convert image to RGB format. Error: {str(rgb_error)}"
            )
            
    except HTTPException:
        raise  # Re-raise HTTP exceptions as-is
    except Exception as e:
        print(f"Unexpected error in analyze endpoint: {e}")
        raise HTTPException(status_code=500, detail=f"Server error processing image: {e}")
    
    try:
        result = provider.analyze(pil)
        preview = draw_boxes(pil, result.get("detections", []))
        result["annotated_preview_png_b64"] = encode_png_b64(preview)
        return JSONResponse(content=result)
    except Exception as e:
        print(f"Error during analysis: {e}")
        raise HTTPException(status_code=500, detail=f"Analysis failed: {e}")

import httpx
@app.post("/analyze-url", response_model=AnalyzeResponse)
async def analyze_url(payload: URLIn):
    try:
        print(f"Fetching image from URL: {payload.url}")
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.get(payload.url)
            r.raise_for_status()
            content = r.content
        
        print(f"Downloaded {len(content)} bytes from URL")
        
        if not content:
            raise HTTPException(status_code=400, detail="Empty response from URL")
        
        try:
            pil = Image.open(BytesIO(content))
            print(f"URL Image format: {pil.format}, Size: {pil.size}")
            pil = pil.convert("RGB")
        except Exception as img_error:
            raise HTTPException(
                status_code=400, 
                detail=f"Cannot process image from URL. Error: {str(img_error)}"
            )
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to fetch/parse image: {e}")
    
    try:
        result = provider.analyze(pil)
        preview = draw_boxes(pil, result.get("detections", []))
        result["annotated_preview_png_b64"] = encode_png_b64(preview)
        return JSONResponse(content=result)
    except Exception as e:
        print(f"Error during URL analysis: {e}")
        raise HTTPException(status_code=500, detail=f"Analysis failed: {e}")

@app.get("/visualize", response_class=HTMLResponse)
async def visualize_page():
    """HTML page for testing image analysis with visualization"""
    html_content = """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Vision LLM Wrapper - Image Analysis Visualizer</title>
        <style>
            body { font-family: Arial, sans-serif; max-width: 1200px; margin: 0 auto; padding: 20px; }
            .container { display: flex; gap: 20px; }
            .upload-section { flex: 1; }
            .results-section { flex: 1; }
            .file-input { margin: 10px 0; }
            .analyze-btn { background: #007bff; color: white; padding: 10px 20px; border: none; cursor: pointer; border-radius: 4px; }
            .analyze-btn:hover { background: #0056b3; }
            .analyze-btn:disabled { background: #ccc; cursor: not-allowed; }
            .results { margin-top: 20px; }
            .image-container { margin: 10px 0; }
            .image-container img { max-width: 100%; border: 1px solid #ddd; border-radius: 4px; }
            .detections { background: #f8f9fa; padding: 15px; border-radius: 4px; margin: 10px 0; }
            .detection-item { background: white; margin: 5px 0; padding: 10px; border-radius: 4px; border-left: 4px solid #007bff; }
            .metrics { background: #e9ecef; padding: 15px; border-radius: 4px; margin: 10px 0; }
            .explanation { background: #fff3cd; padding: 15px; border-radius: 4px; margin: 10px 0; border-left: 4px solid #ffc107; }
            .loading { color: #007bff; font-style: italic; }
            .error { color: #dc3545; background: #f8d7da; padding: 10px; border-radius: 4px; }
        </style>
    </head>
    <body>
        <h1>🔍 Vision LLM Wrapper - Image Analysis</h1>
        <p>Upload an image to analyze for wall cracks, water logging, and tire damage.</p>
        
        <div class="container">
            <div class="upload-section">
                <h3>📤 Upload Image</h3>
                <input type="file" id="imageFile" accept="image/*" class="file-input">
                <button onclick="analyzeImage()" class="analyze-btn" id="analyzeBtn">Analyze Image</button>
                
                <div class="image-container">
                    <h4>Original Image:</h4>
                    <img id="originalImage" style="display: none;" alt="Original image will appear here">
                </div>
            </div>
            
            <div class="results-section">
                <h3>📊 Analysis Results</h3>
                <div id="loadingDiv" style="display: none;" class="loading">🔄 Analyzing image with AI...</div>
                <div id="errorDiv" style="display: none;" class="error"></div>
                
                <div id="resultsDiv" style="display: none;">
                    <div class="image-container">
                        <h4>🎯 Annotated Result:</h4>
                        <img id="annotatedImage" alt="Annotated image will appear here">
                    </div>
                    
                    <div class="detections">
                        <h4>🔍 Detections:</h4>
                        <div id="detectionsContent"></div>
                    </div>
                    
                    <div class="metrics">
                        <h4>📏 Metrics:</h4>
                        <div id="metricsContent"></div>
                    </div>
                    
                    <div class="explanation">
                        <h4>💡 AI Explanation:</h4>
                        <div id="explanationContent"></div>
                    </div>
                </div>
            </div>
        </div>

        <script>
            function analyzeImage() {
                const fileInput = document.getElementById('imageFile');
                const file = fileInput.files[0];
                
                if (!file) {
                    alert('Please select an image file first!');
                    return;
                }
                
                // Show original image
                const originalImg = document.getElementById('originalImage');
                originalImg.src = URL.createObjectURL(file);
                originalImg.style.display = 'block';
                
                // Show loading, hide results and errors
                document.getElementById('loadingDiv').style.display = 'block';
                document.getElementById('resultsDiv').style.display = 'none';
                document.getElementById('errorDiv').style.display = 'none';
                document.getElementById('analyzeBtn').disabled = true;
                
                // Create form data
                const formData = new FormData();
                formData.append('image', file);
                
                // Send request
                fetch('/analyze', {
                    method: 'POST',
                    body: formData
                })
                .then(response => {
                    if (!response.ok) {
                        throw new Error(`HTTP error! status: ${response.status}`);
                    }
                    return response.json();
                })
                .then(data => {
                    console.log('Received data:', data);
                    console.log('Detections:', data.detections);
                    console.log('Detections length:', data.detections ? data.detections.length : 'undefined');
                    displayResults(data);
                })
                .catch(error => {
                    displayError('Analysis failed: ' + error.message);
                })
                .finally(() => {
                    document.getElementById('loadingDiv').style.display = 'none';
                    document.getElementById('analyzeBtn').disabled = false;
                });
            }
            
            function displayResults(data) {
                console.log('displayResults called with:', data);
                
                // Show annotated image
                if (data.annotated_preview_png_b64) {
                    document.getElementById('annotatedImage').src = 'data:image/png;base64,' + data.annotated_preview_png_b64;
                }
                
                // Display detections
                const detectionsContent = document.getElementById('detectionsContent');
                detectionsContent.innerHTML = '';
                console.log('Checking detections:', data.detections);
                console.log('Detections exists?', !!data.detections);
                console.log('Detections length:', data.detections ? data.detections.length : 'no detections property');
                
                if (data.detections && Array.isArray(data.detections) && data.detections.length > 0) {
                    console.log('Processing detections...');
                    data.detections.forEach((detection, index) => {
                        console.log(`Detection ${index}:`, detection);
                        if (!detection.type) {
                            console.warn('Detection missing type:', detection);
                            return;
                        }
                        const div = document.createElement('div');
                        div.className = 'detection-item';
                        // Handle confidence as either string or number
                        let confidenceDisplay;
                        if (typeof detection.confidence === 'string') {
                            confidenceDisplay = detection.confidence;
                        } else if (typeof detection.confidence === 'number') {
                            confidenceDisplay = (detection.confidence * 100).toFixed(1) + '%';
                        } else {
                            confidenceDisplay = 'Unknown';
                        }
                        
                        div.innerHTML = `
                            <strong>${detection.type.replace('_', ' ').toUpperCase()}</strong><br>
                            Confidence: ${confidenceDisplay}<br>
                            ${detection.severity ? `Severity: ${detection.severity}<br>` : ''}
                            ${detection.bbox ? `Location: (${(detection.bbox.x * 100).toFixed(1)}%, ${(detection.bbox.y * 100).toFixed(1)}%)` : 'No specific location'}
                        `;
                        detectionsContent.appendChild(div);
                    });
                } else {
                    console.log('No detections found or empty array');
                    detectionsContent.innerHTML = '<em>No detections found</em>';
                }
                
                // Display metrics
                const metricsContent = document.getElementById('metricsContent');
                const metrics = data.metrics || {};
                metricsContent.innerHTML = `
                    <div>Crack Length: ${metrics.cracked_length_estimate_m ? metrics.cracked_length_estimate_m + 'm' : 'N/A'}</div>
                    <div>Water Area: ${metrics.water_area_percent ? metrics.water_area_percent + '%' : 'N/A'}</div>
                    <div>Tire Damage: ${metrics.tyre_damage_category || 'N/A'}</div>
                `;
                
                // Display explanation
                document.getElementById('explanationContent').textContent = data.explanation || 'No explanation provided';
                
                // Show results
                document.getElementById('resultsDiv').style.display = 'block';
            }
            
            function displayError(message) {
                document.getElementById('errorDiv').textContent = message;
                document.getElementById('errorDiv').style.display = 'block';
            }
        </script>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content)
