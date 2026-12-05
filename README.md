# MedBill Auditor — AI Medical Bill & Insurance Claim Audit Engine

An AI-powered medical bill auditing and insurance claim verification system built for **GMIT Hack Day** (Problem Statement 1.1).

## Problem Statement
Hospital bills frequently contain duplicate line items, inflated consumable charges, policy sub-limit violations, and non-payable items misclassified under IRDAI guidelines—leading to claim rejections or out-of-pocket overpayments for patients.

## Key Features
* **Automated OCR Extraction:** Extracts itemized charges, quantities, and billing categories from uploaded medical bills and invoices using Tesseract OCR (`pytesseract`) and Pillow.
* **AI Anomaly & Policy Audit:** Uses Google Gemini (`google-genai`) to detect duplicate charges, inflated consumables, sub-limit breaches, and IRDAI non-payable misclassifications.
* **Interactive Audit Dashboard:** Displays total billed amount, flagged overcharges, itemized error breakdowns, and audit metrics in a clean web interface.
* **One-Click Appeal Packet Generator:** Generates a structured, print-ready insurance appeal letter citing flagged discrepancies for faster claim dispute resolution.

## Tech Stack
* **Backend:** Python, Flask
* **OCR & Image Processing:** Tesseract OCR, `pytesseract`, Pillow (PIL)
* **AI Engine:** Google Gemini API (`google-genai`)
* **Frontend:** HTML5, CSS3, JavaScript

## How to Run Locally
1. Clone the repository:
   ```bash
   git clone [https://github.com/misbasulthan12-prog/medbill_auditor.git](https://github.com/misbasulthan12-prog/medbill_auditor.git)
   cd medbill_auditor
