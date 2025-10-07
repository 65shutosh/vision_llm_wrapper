# Vision-LLM Wrapper v0.2 (Crack / Water / Tyre)

A thin **LLM wrapper** for vision analysis. Upload an image → get **structured JSON** and an **annotated preview**.

Targets:
- Wall **cracks**
- **Water logging**
- **Damaged tyres**

## Run (Mock provider)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

## Switch to OpenAI Vision-LLM

```bash
export USE_PROVIDER=openai
export OPENAI_API_KEY=...
export OPENAI_VISION_MODEL=gpt-4o-mini
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## Endpoints

- `GET /health` → `{"status":"ok"}`
- `POST /analyze` (multipart form: `image=@file.jpg`)
- `POST /analyze-url` (JSON: `{ "url": "https://..." }`)

## Rate limiting

In-memory token bucket per IP. Defaults:
- `RATE_LIMIT_RPM=10`
- `RATE_LIMIT_BURST=10`

## Deploy to Render

1. Push the project to GitHub/GitLab.
2. Create **Web Service**:
   - Runtime: Docker
   - Start Command: `uvicorn app.main:app --host 0.0.0.0 --port 8000`
   - Env:
     - `USE_PROVIDER=openai` (or `mock`)
     - `OPENAI_API_KEY=...` (if openai)
     - `OPENAI_VISION_MODEL=gpt-4o-mini`
     - `RATE_LIMIT_RPM=10`
3. Expose port 8000.

## Client examples

### curl
```bash
curl -X POST "http://localhost:8000/analyze" -F "image=@/path/to/photo.jpg"
```

### Python
```python
import requests
r = requests.post("http://localhost:8000/analyze", files={"image": open("photo.jpg", "rb")})
print(r.json())
```

### Android (Kotlin, OkHttp)
```kotlin
val client = OkHttpClient()
val file = File("/path/to/photo.jpg")
val reqBody = MultipartBody.Builder().setType(MultipartBody.FORM)
    .addFormDataPart("image", file.name, file.asRequestBody("image/jpeg".toMediaType()))
    .build()
val req = Request.Builder().url("http://10.0.2.2:8000/analyze").post(reqBody).build()
client.newCall(req).execute().use { println(it.body?.string()) }
```
