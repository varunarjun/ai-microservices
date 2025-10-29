from ocr_service import parse_pdf_bytes

# Load a sample image (must be in same folder)
with open("sample_resume.png", "rb") as f:
    file_bytes = f.read()

# Run OCR
text = parse_pdf_bytes(file_bytes)

print("\n===== Extracted Text =====\n")
print(text)
