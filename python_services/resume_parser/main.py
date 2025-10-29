import re
import os
import base64
import logging
from io import BytesIO
from fastapi import FastAPI, File, UploadFile
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel
from prometheus_client import Counter, generate_latest, CONTENT_TYPE_LATEST
from PIL import Image
import pytesseract
import spacy

# ---------------------------------------------------
# 🧾 Logging Configuration
# ---------------------------------------------------
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

# ---------------------------------------------------
# ⚙️ Tesseract Configuration (Windows default path)
# ---------------------------------------------------
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

# ---------------------------------------------------
# 🧠 Load spaCy Model (auto-download if missing)
# ---------------------------------------------------
try:
    nlp = spacy.load("en_core_web_sm")
except:
    os.system("python -m spacy download en_core_web_sm")
    nlp = spacy.load("en_core_web_sm")

# ---------------------------------------------------
# 🧩 Try Importing Celery Tasks (Safe Import)
# ---------------------------------------------------
try:
    from tasks import process_resume_task as parse_resume_task, extract_resume_details
except ImportError:
    logging.warning("⚠️ Celery not found. Async parsing will be disabled.")
    parse_resume_task = None
    extract_resume_details = None


# ---------------------------------------------------
# 🧹 Clean Parsed Data Helper
# ---------------------------------------------------
def clean_parsed_data(data: dict):
    """Cleans and standardizes extracted resume data."""
    cleaned = {}

    # --- Clean Name ---
    name = data.get("name") or data.get("names")
    if name:
        if isinstance(name, list):
            name = name[0]
        name = re.sub(r"[^a-zA-Z\s]", "", name).strip()
        name = " ".join(word.capitalize() for word in name.split()[:3])
        cleaned["name"] = name

    # --- Clean Email ---
    email = data.get("email") or data.get("emails")
    if email:
        if isinstance(email, list):
            email = email[0]
        match = re.findall(r"[\w\.-]+@[\w\.-]+\.\w+", email)
        cleaned["email"] = match[0] if match else None

    # --- Clean Phone ---
    phone = data.get("phone") or data.get("phones")
    if phone:
        if isinstance(phone, list):
            phone = phone[0]
        match = re.findall(r"\+?\d[\d\s-]{7,15}", phone)
        cleaned["phone"] = match[0].replace(" ", "").replace("-", "") if match else None

    # --- Clean Skills ---
    skills = data.get("skills")
    if skills:
        if isinstance(skills, str):
            skills = re.split(r"[,/;|]", skills)
        cleaned["skills"] = sorted(set([s.strip().title() for s in skills if s.strip()]))

    return cleaned


# ---------------------------------------------------
# 🧠 Text Cleaning Utility
# ---------------------------------------------------
def clean_text(text: str):
    """Normalize whitespaces and remove unwanted characters."""
    text = re.sub(r"\s+", " ", text)
    return text.strip()


# ---------------------------------------------------
# 🔍 Hybrid AI + Regex Resume Extraction
# ---------------------------------------------------
def extract_resume_data(text: str):
    text = clean_text(text)
    logging.info(f"🧾 Incoming text preview: {text[:150]}")

    # --- Email ---
    emails = re.findall(r'[\w\.-]+@[\w\.-]+', text)
    primary_email = emails[0] if emails else None

    # --- Phone ---
    phones = re.findall(r'\+?\d{1,3}[\s-]?\d{9,12}', text)
    primary_phone = phones[0] if phones else None

    # --- 🧠 Name Detection (Hybrid) ---
    lines = text.split('\n')
    possible_name = None

    # 1️⃣ Rule-based: first line with 2 capitalized words
    for line in lines:
        clean_line = line.strip()
        if re.match(r'^[A-Z][a-z]+ [A-Z][a-z]+$', clean_line):  # e.g. Gingiri Varun
            possible_name = clean_line
            break
        if re.match(r'^[A-Z\s]{5,}$', clean_line) and len(clean_line.split()) <= 3:  # e.g. GINGIRI VARUN
            possible_name = clean_line.title()
            break

    # 2️⃣ AI fallback (spaCy)
    if not possible_name:
        doc = nlp(text)
        names = [ent.text.strip() for ent in doc.ents if ent.label_ == "PERSON"]
        possible_name = names[0] if names else None

    # --- Skills Extraction ---
    skills_pattern = (
        r'\b(Python|Java|C\+\+|C#|React|Angular|Javascript|HTML|CSS|SQL|AWS|'
        r'Machine Learning|Deep Learning|NLP|Data Science|Django|Flask|Node\.js|Excel)\b'
    )
    skills = re.findall(skills_pattern, text, re.IGNORECASE)
    skills = list(set([s.title() for s in skills]))

    result = {
        "name": possible_name,
        "email": primary_email,
        "phone": primary_phone,
        "skills": skills,
        "emails": emails,
        "phones": phones,
    }

    logging.info(f"✅ Extracted resume data: {result}")
    return result


# ---------------------------------------------------
# 🚀 FastAPI App Setup
# ---------------------------------------------------
app = FastAPI(
    title="AI Resume Parser API 🚀",
    version="3.0.0",
    description="OCR + Regex + spaCy hybrid AI resume parser (sync + async)."
)

# ---------------------------------------------------
# 📊 Prometheus Metrics
# ---------------------------------------------------
REQS = Counter("resume_service_requests_total", "Total resume parser requests received")
TASKS = Counter("resume_parser_tasks_enqueued_total", "Total async resume parse tasks queued")


# ---------------------------------------------------
# ❤️ Health Check
# ---------------------------------------------------
@app.get("/health")
async def health():
    return {"status": "ok", "message": "AI Resume Parser is healthy 🚀"}


# ---------------------------------------------------
# 🧾 Parse Resume File (OCR + Text)
# ---------------------------------------------------
@app.post("/parse/resume")
async def parse_resume(file: UploadFile = File(...)):
    """
    Upload and parse resume (.txt, .jpg, .png, .jpeg).
    OCR for images + AI+Regex for text.
    """
    REQS.inc()
    try:
        content = await file.read()
        filename = file.filename.lower()

        # OCR for images
        if filename.endswith((".png", ".jpg", ".jpeg")):
            text = pytesseract.image_to_string(Image.open(BytesIO(content)))
        else:
            text = content.decode("utf-8", errors="ignore")

        result = extract_resume_data(text)
        cleaned = clean_parsed_data(result)
        return JSONResponse(content={"status": "success", "result": cleaned})

    except Exception as e:
        logging.error(f"❌ Resume parse failed: {e}")
        return JSONResponse(status_code=500, content={"status": "error", "message": str(e)})


# ---------------------------------------------------
# 🧠 Parse Raw Text Directly
# ---------------------------------------------------
class ResumeText(BaseModel):
    text: str


@app.post("/parse/text")
async def parse_text(body: ResumeText):
    """Parse raw resume text directly."""
    REQS.inc()
    try:
        result = extract_resume_data(body.text)
        cleaned = clean_parsed_data(result)
        return JSONResponse(content={"status": "success", "result": cleaned})
    except Exception as e:
        logging.error(f"❌ Text parse failed: {e}")
        return JSONResponse(status_code=500, content={"status": "error", "message": str(e)})


# ---------------------------------------------------
# 🌀 Async Parsing via Celery (Optional)
# ---------------------------------------------------
@app.post("/parse/async")
async def parse_resume_async(file: UploadFile = File(...)):
    """Asynchronous resume parsing using Celery."""
    if not parse_resume_task:
        return JSONResponse(
            status_code=503,
            content={"status": "error", "message": "Celery not configured on this instance."}
        )

    REQS.inc()
    try:
        content = await file.read()
        text_b64 = base64.b64encode(content).decode("utf-8")
        task = parse_resume_task.delay(text_b64)
        TASKS.inc()
        return {"status": "queued", "task_id": task.id}
    except Exception as e:
        logging.error(f"❌ Async parse failed: {e}")
        return JSONResponse(status_code=500, content={"status": "error", "message": str(e)})


# ---------------------------------------------------
# 📊 Prometheus Metrics Endpoint
# ---------------------------------------------------
@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


# ---------------------------------------------------
# 🏠 Root Endpoint
# ---------------------------------------------------
@app.get("/")
async def root():
    return {"message": "Welcome to AI Resume Parser API 🚀", "docs": "/docs"}


# ---------------------------------------------------
# 🧪 Local Test
# ---------------------------------------------------
if __name__ == "__main__":
    import uvicorn

    sample_text = """
    Name: GINGIRI VARUN
    Email: varun.gingiri@gmail.com
    Phone: +91 9876543210
    Skills: Python, FastAPI, Django, SQL, AWS, Machine Learning
    """

    result = extract_resume_data(sample_text)
    print("\n✅ Final Extracted Info:\n", result)
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
