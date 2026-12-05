import pytesseract
from PIL import Image

pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

image = Image.open("static/samples/sample_bill_1.png")

text = pytesseract.image_to_string(image)

print("===== HOSPITAL BILL OCR OUTPUT =====")
print(text)