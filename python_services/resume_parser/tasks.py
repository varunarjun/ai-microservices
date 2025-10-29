import re
import logging
from typing import List, Dict, Optional
import spacy
import phonenumbers
from email_validator import validate_email, EmailNotValidError
from celery import Celery

# ------------------------------------------------------------
# ⚙️ Celery Setup (NO REDIS)
# ------------------------------------------------------------
# Option 1: In-memory (simplest)
celery_app = Celery(
    "resume_parser",
    broker="memory://",    # In-memory broker
    backend="rpc://"       # RPC backend (keeps results in memory)
)

# Option 2 (uncomment this if you prefer local folder queue)
# celery_app = Celery(
#     "resume_parser",
#     broker="filesystem://",
#     backend="rpc://",
#     broker_transport_options={
#         "data_folder_in": "./celery_in",
#         "data_folder_out": "./celery_out",
#     }
# )

# ------------------------------------------------------------
# Logging setup
# ------------------------------------------------------------
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

# ------------------------------------------------------------
# Load spaCy model
# ------------------------------------------------------------
try:
    nlp = spacy.load("en_core_web_sm")
except OSError:
    import subprocess
    subprocess.run(["python", "-m", "spacy", "download", "en_core_web_sm"])
    nlp = spacy.load("en_core_web_sm")

CANONICAL_SKILLS = [
    "python", "java", "sql", "javascript", "react", "node.js", "excel",
    "machine learning", "data analysis", "docker", "fastapi", "django",
    "aws", "gcp", "azure", "html", "css", "nlp", "kubernetes"
]

# ------------------------------------------------------------
# Helper Functions
# ------------------------------------------------------------

def find_emails(text: str) -> List[str]:
    found = re.findall(r'[\w\.-]+@[\w\.-]+\.\w+', text)
    valid = []
    for e in set(found):
        try:
            v = validate_email(e, check_deliverability=False)
            valid.append(v["email"].lower())
        except EmailNotValidError:
            continue
    return sorted(valid)


def find_phones(text: str, default_region: str = "IN") -> List[str]:
    candidates = set(re.findall(r'(\+?\d[\d\s\-\(\)]{6,}\d)', text))
    normalized = set()
    for c in candidates:
        s = re.sub(r'[^\d\+]', '', c)
        digits_only = re.sub(r'\D', '', s)
        if len(digits_only) < 7 or len(digits_only) > 15:
            continue
        try:
            if s.startswith('+'):
                pn = phonenumbers.parse(s, None)
            else:
                pn = phonenumbers.parse(s, default_region)
            if phonenumbers.is_possible_number(pn) and phonenumbers.is_valid_number(pn):
                normalized.add(phonenumbers.format_number(pn, phonenumbers.PhoneNumberFormat.E164))
        except Exception:
            continue
    return sorted(normalized)


def _clean_name(s: str) -> Optional[str]:
    s2 = re.sub(r'[\x00-\x1F\x7F]', ' ', s)
    s2 = re.sub(r'[^A-Za-z\s\-\.]', ' ', s2)
    s2 = re.sub(r'\s+', ' ', s2).strip()
    alpha_ratio = sum(1 for ch in s2 if ch.isalpha()) / max(1, len(s2))
    if len(s2) >= 2 and alpha_ratio > 0.4 and len(s2) < 100:
        parts = [p for p in s2.split() if len(p) <= 30]
        return " ".join(p.title() for p in parts[:4])
    return None


def extract_names(text: str) -> List[str]:
    doc = nlp(text)
    candidates = []
    for ent in doc.ents:
        if ent.label_ == "PERSON":
            name = _clean_name(ent.text)
            if name:
                candidates.append(name)
    final = sorted(set(candidates), key=lambda s: (len(s.split()), len(s)))
    return final[:5]


def find_skills(text: str) -> List[str]:
    lowered = text.lower()
    found = set()
    for skill in CANONICAL_SKILLS:
        if skill in lowered:
            found.add(skill.title())
    return sorted(found)


# ------------------------------------------------------------
# Core Extraction Logic
# ------------------------------------------------------------

def extract_resume_details(text: str, default_region: str = "IN") -> Dict:
    if not text or not isinstance(text, str):
        return {"error": "No valid text provided."}

    safe_text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]+', ' ', text)

    emails = find_emails(safe_text)
    phones = find_phones(safe_text, default_region)
    names = extract_names(safe_text)
    skills = find_skills(safe_text)

    result = {
        "emails": emails,
        "primary_email": emails[0] if emails else None,
        "phones": phones,
        "primary_phone": phones[0] if phones else None,
        "names": names,
        "primary_name": names[0] if names else None,
        "skills": skills,
    }

    logging.info("✅ Extracted resume data: %s", result)
    return result


# ------------------------------------------------------------
# Celery Task
# ------------------------------------------------------------

@celery_app.task
def process_resume_task(file_path):
    """Async task to process a resume file"""
    logging.info(f"Processing resume file: {file_path}")
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            text = f.read()
        result = extract_resume_details(text)
        return {"status": "success", "data": result}
    except Exception as e:
        logging.error(f"Error processing resume: {e}")
        return {"status": "error", "message": str(e)}
