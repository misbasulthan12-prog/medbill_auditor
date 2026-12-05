import json
import os
import re
import time
from dotenv import load_dotenv
from flask import Flask, redirect, render_template, request, url_for
from google import genai
from google.genai import types
from PIL import Image
import pytesseract

load_dotenv()

pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # 16 MB max upload

api_key = os.getenv("GEMINI_API_KEY")
client = genai.Client(api_key=api_key)

PRIMARY_MODEL = "gemini-3.5-flash-lite"
FALLBACK_MODELS = ["gemini-3.5-flash-lite", "gemini-2.5-flash-lite", "gemini-2.5-flash"]

SYSTEM_PROMPT = """
You are an expert Indian Health Insurance Claim Auditor and IRDAI consumer rights specialist.
Analyze the uploaded hospital bill image and its extracted OCR text against the policyholder's policy rules and sub-limits.

Return ONLY valid JSON (no markdown fences) matching this exact structure:
{
  "hospital_name": "string",
  "patient_name": "string",
  "total_billed": 24900,
  "flagged_amount": 5700,
  "estimated_payable": 19200,
  "summary": "string",
  "duplicate_charges": [
    {"item": "string", "amount": 1200, "reason": "string"}
  ],
  "inflated_consumables": [
    {"item": "string", "billed_amount": 4500, "suggested_amount": 1000, "reason": "string"}
  ],
  "irdai_misclassifications": [
    {"item": "string", "amount": 0, "irdai_status": "string", "reason": "string"}
  ],
  "appeal_letter": "string"
}

Important: total_billed, flagged_amount, and estimated_payable MUST be numbers (no currency symbols or commas).
"""


def to_number(value, default: float = 0.0) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    if value is None:
        return default
    cleaned = re.sub(r"[^\d.]", "", str(value))
    if not cleaned:
        return default
    try:
        return float(cleaned)
    except ValueError:
        return default


def extract_ocr_text(image: Image.Image) -> str:
    try:
        return (pytesseract.image_to_string(image) or "").strip()
    except Exception as exc:
        return f"[OCR unavailable: {exc}]"


def generate_with_retry(image: Image.Image, prompt_text: str) -> tuple[str, str]:
    last_error = None
    for model_name in FALLBACK_MODELS:
        for attempt in range(2):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=[image, prompt_text],
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_PROMPT,
                        temperature=0.2,
                        response_mime_type="application/json",
                    ),
                )
                return (response.text or "").strip(), model_name
            except Exception as exc:
                last_error = exc
                err_str = str(exc)
                if "503" in err_str or "UNAVAILABLE" in err_str:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                break
    raise RuntimeError(f"{last_error}")


def run_gemini_audit(
    image: Image.Image, ocr_text: str, policy_preset: str, policy_notes: str
) -> tuple[dict, str, str]:
    prompt_text = f"""
Policy Preset Selected: {policy_preset or "Standard ₹5 Lakh Health Policy (1% Room Cap)"}
Policy Sub-Limits / Claim Rejection Context: {policy_notes or "Standard ₹5 Lakh Individual Health Policy, 1% room rent cap, standard IRDAI payable consumables."}

Extracted OCR Text from Bill Image:
\"\"\"
{ocr_text or "No OCR text extracted."}
\"\"\"

Cross-check the hospital bill image and the extracted OCR text line by line, then return the JSON audit report and appeal draft.
"""
    raw_text, used_model = generate_with_retry(image, prompt_text)

    try:
        parsed = json.loads(raw_text)
        if not isinstance(parsed, dict):
            parsed = {}
    except Exception:
        parsed = {}

    total_billed = to_number(parsed.get("total_billed"), 24900.0)
    flagged_amount = to_number(parsed.get("flagged_amount"), 0.0)
    estimated_payable = (
        to_number(parsed.get("estimated_payable"), max(total_billed - flagged_amount, 0.0))
        if parsed.get("estimated_payable") is not None
        else max(total_billed - flagged_amount, 0.0)
    )

    data = {
        "hospital_name": str(parsed.get("hospital_name") or "Hospital Bill"),
        "patient_name": str(parsed.get("patient_name") or "Policyholder"),
        "total_billed": total_billed,
        "flagged_amount": flagged_amount,
        "estimated_payable": estimated_payable,
        "summary": str(parsed.get("summary") or raw_text),
        "duplicate_charges": (
            parsed.get("duplicate_charges") if isinstance(parsed.get("duplicate_charges"), list) else []
        ),
        "inflated_consumables": (
            parsed.get("inflated_consumables") if isinstance(parsed.get("inflated_consumables"), list) else []
        ),
        "irdai_misclassifications": (
            parsed.get("irdai_misclassifications") if isinstance(parsed.get("irdai_misclassifications"), list) else []
        ),
        "appeal_letter": str(parsed.get("appeal_letter") or ""),
        "ocr_text": ocr_text,
    }

    readable_text = (
        f"Summary: {data['summary']}\n\n"
        f"Total Billed: ₹{data['total_billed']:,.2f} | "
        f"Flagged: ₹{data['flagged_amount']:,.2f} | "
        f"Estimated Payable: ₹{data['estimated_payable']:,.2f}\n\n"
        f"Appeal Letter:\n{data['appeal_letter']}"
    )
    return data, readable_text, used_model


@app.route("/", methods=["GET"])
def index():
    return render_template("index.html")


@app.route("/audit", methods=["GET", "POST"])
def audit():
    if request.method == "GET":
        return redirect(url_for("index"))

    policy_preset = (
        request.form.get("policy_preset")
        or request.form.get("preset")
        or "Standard ₹5 Lakh Health Policy (1% Room Cap)"
    )
    policy_notes = (
        request.form.get("policy_notes")
        or request.form.get("sub_limits")
        or request.form.get("notes")
        or ""
    )

    uploaded_file = (
        request.files.get("bill_file")
        or request.files.get("file")
        or request.files.get("bill")
        or request.files.get("image")
    )

    sample_path = os.path.join(app.root_path, "static", "samples", "sample_bill_1.png")

    if uploaded_file and uploaded_file.filename:
        image = Image.open(uploaded_file.stream)
        source_label = uploaded_file.filename
    elif os.path.exists(sample_path):
        image = Image.open(sample_path)
        source_label = "Sample Hospital Bill (sample_bill_1.png)"
    else:
        return (
            "Please choose a bill image file (PNG, JPG, or WEBP) or create static/samples/sample_bill_1.png.",
            400,
        )

    ocr_text = extract_ocr_text(image)

    try:
        data, readable_text, used_model = run_gemini_audit(
            image, ocr_text, policy_preset, policy_notes
        )
    except Exception as exc:
        return f"Error calling Gemini API ({PRIMARY_MODEL}): {exc}", 500

    return render_template(
        "report.html",
        data=data,
        ocr_text=ocr_text,
        report=readable_text,
        audit_text=readable_text,
        result=data,
        analysis=data,
        source_label=source_label,
        policy_preset=policy_preset,
        policy_notes=policy_notes,
        raw_json=json.dumps({"model": used_model, **data}, indent=2),
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)