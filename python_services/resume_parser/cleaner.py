import re
import logging
from typing import List, Dict, Any, Optional
import phonenumbers
from email_validator import validate_email, EmailNotValidError
import spacy

nlp = spacy.load("en_core_web_sm")
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")


# ---------- Email helpers ----------
def normalize_and_filter_emails(emails: List[str]) -> List[str]:
    out = []
    for e in set(emails or []):
        try:
            v = validate_email(e, check_deliverability=False)
            email_norm = v["email"].lower()
            # quick sanity: require at least one dot in domain part after @
            if '.' in email_norm.split('@')[-1]:
                out.append(email_norm)
        except EmailNotValidError:
            # skip invalid-looking emails
            continue
    return sorted(out)


# ---------- Phone helpers ----------
def normalize_and_filter_phones(phones: List[str], default_region: str = "IN") -> List[str]:
    """
    Return phones in E.164 format when possible (e.g. +919876543210).
    Invalid/garbage patterns are dropped.
    """
    out = set()
    for raw in set(phones or []):
        s = re.sub(r'[^\d\+]', '', raw)  # keep digits and leading +
        if not s:
            continue
        # If number is suspiciously short or long, skip
        if len(re.sub(r'\D', '', s)) < 7 or len(re.sub(r'\D', '', s)) > 15:
            continue
        try:
            # try parse (if no +, use default region)
            if s.startswith('+'):
                pn = phonenumbers.parse(s, None)
            else:
                pn = phonenumbers.parse(s, default_region)
            if phonenumbers.is_possible_number(pn) and phonenumbers.is_valid_number(pn):
                out.add(phonenumbers.format_number(pn, phonenumbers.PhoneNumberFormat.E164))
        except Exception:
            continue
    return sorted(out)


# ---------- Name helpers ----------
def clean_name_candidates(names: List[str], text: Optional[str] = None) -> List[str]:
    """
    From list of NER names and/or from text, return cleaned plausible names.
    Uses spaCy PERSON entities and some heuristics to filter non-alphabetic garbage.
    """
    candidates = []
    # first, sanitize direct candidates
    for n in set(names or []):
        s = re.sub(r'[\x00-\x1F\x7F]', ' ', n).strip()
        # reject if mostly non-alpha or contains weird symbols
        alpha_ratio = sum(c.isalpha() for c in s) / max(1, len(s))
        if len(s) >= 2 and alpha_ratio > 0.4 and len(s) < 100:
            # collapse whitespace
            s = re.sub(r'\s+', ' ', s)
            candidates.append(s)

    # if none found, try to extract PERSON entities from whole text
    if not candidates and text:
        doc = nlp(text)
        for ent in doc.ents:
            if ent.label_ == "PERSON":
                s = re.sub(r'[\x00-\x1F\x7F]', ' ', ent.text).strip()
                s = re.sub(r'\s+', ' ', s)
                alpha_ratio = sum(c.isalpha() for c in s) / max(1, len(s))
                if len(s) >= 2 and alpha_ratio > 0.4:
                    candidates.append(s)

    # final dedupe and return best candidates (shorter prioritized)
    final = sorted(set(candidates), key=lambda x: (len(x.split()), len(x)))
    return final[:3]  # return up to 3 plausible names


# ---------- Skills helpers ----------
def normalize_skills(skills: List[str]) -> List[Dict[str, Any]]:
    """
    Accept list of skill strings and return standardized list of dicts:
    [{ "name": "python", "level": None }, ...]
    """
    out = []
    for s in sorted(set(skills or [])):
        name = s.strip().lower()
        if not name:
            continue
        out.append({"name": name, "level": None})
    return out


# ---------- Main cleaning entrypoint ----------
def clean_parsed_result(parsed: Dict[str, Any], raw_text: Optional[str] = None) -> Dict[str, Any]:
    """
    parsed: dict with keys 'emails','phones','names','skills' (like your current result)
    raw_text: optional raw extracted text (useful for name fallback)
    returns: cleaned structured dict
    """
    emails = normalize_and_filter_emails(parsed.get("emails", []))
    phones = normalize_and_filter_phones(parsed.get("phones", []))
    names = clean_name_candidates(parsed.get("names", []), text=raw_text)
    skills = normalize_skills(parsed.get("skills", []))

    # pick single primary items when available
    primary_email = emails[0] if emails else None
    primary_phone = phones[0] if phones else None
    primary_name = names[0] if names else None

    result = {
        "name": primary_name,
        "emails": emails,
        "primary_email": primary_email,
        "phones": phones,
        "primary_phone": primary_phone,
        "names_candidates": names,
        "skills": skills,
        "raw_extracted_snippet": (raw_text[:500] if raw_text else None)
    }
    logging.info(f"Cleaned result: {result}")
    return result
