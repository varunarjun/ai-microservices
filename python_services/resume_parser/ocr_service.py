import pytesseract
from PIL import Image
import io

# -----------------------------------------------------
# Windows path for Tesseract OCR
# (if you installed in default location)
# -----------------------------------------------------
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

# -----------------------------------------------------
# Function to extract text from image bytes
# -----------------------------------------------------
def parse_pdf_bytes(file_bytes: bytes):
    """
    Extracts text from an image (or scanned PDF converted to image)
    using Tesseract OCR.
    """
    try:
        image = Image.open(io.BytesIO(file_bytes))
        text = pytesseract.image_to_string(image)
        return text.strip()
    except Exception as e:
        return f"❌ Error during OCR: {e}"
