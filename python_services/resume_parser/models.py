from pydantic import BaseModel, EmailStr, Field
from typing import List, Optional

# ---------- Input Models ----------
class ResumeTextInput(BaseModel):
    """Model for text-based resume parsing requests"""
    resume_text: str = Field(..., description="Raw resume content as plain text")

# ---------- Extracted Resume Fields ----------
class EducationEntry(BaseModel):
    degree: Optional[str] = None
    institution: Optional[str] = None
    year: Optional[str] = None

class ExperienceEntry(BaseModel):
    company: Optional[str] = None
    position: Optional[str] = None
    duration: Optional[str] = None
    description: Optional[str] = None

class SkillEntry(BaseModel):
    name: str
    level: Optional[str] = None

# ---------- Parsed Output Model ----------
class ParsedResume(BaseModel):
    name: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    education: Optional[List[EducationEntry]] = []
    experience: Optional[List[ExperienceEntry]] = []
    skills: Optional[List[SkillEntry]] = []
    summary: Optional[str] = None
    extracted_text: Optional[str] = None

# ---------- Response Models ----------
class ParseResponse(BaseModel):
    status: str
    parsed_data: ParsedResume

class ErrorResponse(BaseModel):
    status: str = "error"
    message: str
