import streamlit as st
import pandas as pd
import pytesseract
from pdf2image import convert_from_bytes
import re

# For Windows users – uncomment and set path if needed
# pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

st.set_page_config(page_title="Lease Contract Comparison", layout="wide")
st.title("🚗 Car Lease Contract Comparison Dashboard (OCR + Numeric Extraction)")

# =========================
# 1. OCR TEXT EXTRACTION
# =========================
def extract_text_from_pdf_ocr(file):
    try:
        images = convert_from_bytes(file.read())
        full_text = ""
        for img in images:
            text = pytesseract.image_to_string(img)
            full_text += text + "\n"
        return full_text
    except Exception as e:
        st.error(f"OCR Error: {e}")
        return ""

# =========================
# 2. NUMERIC + CLEAN FIELD EXTRACTION
# =========================
def extract_fields(text):
    def find_float(pattern):
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return float(match.group(1).replace(",", ""))
        return "Not Found"

    def find_int(pattern):
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return int(match.group(1).replace(",", ""))
        return "Not Found"

    def find_text(pattern):
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(1).strip()
        return "Not Found"
    
    # --- JUNK FEE DETECTION ---
    junk_keywords = ["Nitrogen", "Vin Etch", "Doc Fee", "Dealer Prep", "Market Adjustment"]
    found_junk_fees = [fee for fee in junk_keywords if re.search(fee, text, re.IGNORECASE)]

    data = {
        "Interest Rate (APR %)": find_float(r"(?:APR|Interest Rate)[^\d]*([\d\.]+)\s*%"),
        "Lease Term (Months)": find_int(r"(\d{2,3})\s*months"),
        "Monthly Payment ($)": find_int(r"\$[\s]*([\d,]+)\s*(?:per month|/month|monthly)"),
        "Down Payment ($)": find_int(r"(?:Down Payment|Due at Signing)[^\$]*\$([\d,]+)"),
        "Residual Value ($)": find_int(r"(?:Residual Value)[^\$]*\$([\d,]+)"),
        "Mileage Allowance (Miles)": find_int(r"(\d{1,2},?\d{3})\s*(?:miles per year|miles/year|miles)"),
        "Overage Charge ($/mile)": find_float(r"\$([\d\.]+)\s*(?:per mile|/mile)"),
        "Early Termination Penalty (Months)": find_int(r"(\d+)\s*months?\s*penalty"),
        "Buyout Price ($)": find_int(r"(?:purchase option|buyout)[^\$]*\$([\d,]+)"),
        "Maintenance Clause": find_text(r"(maintenance.{0,80})"),
        "Warranty / Insurance Clause": find_text(r"(warranty.{0,80}|insurance.{0,80})"),
        "Late Fee ($)": find_int(r"\$([\d,]+)\s*(?:late fee|penalty)"),
        "Junk Fees": found_junk_fees  # Important for Score
    }
    return data

# =========================
# 3. FAIRNESS SCORE LOGIC
# =========================
def calculate_fairness_score(data):
    """
    Calculates a 0-100 score based on extracted fields.
    """
    score = 100
    
    # 1. APR Check
    apr = data.get("Interest Rate (APR %)")
    if apr != "Not Found":
        if apr > 10.0: score -= 25
        elif apr > 7.0: score -= 10
    
    # 2. Monthly Payment Check
    payment = data.get("Monthly Payment ($)")
    if payment != "Not Found" and payment > 800:
        score -= 10
        
    # 3. Mileage Check
    mileage = data.get("Mileage Allowance (Miles)")
    if mileage != "Not Found" and mileage < 12000:
        score -= 5
        
    # 4. Junk Fees Check
    junk_fees = data.get("Junk Fees", [])
    if junk_fees:
        score -= (len(junk_fees) * 15)
        
    # 5. Overage Charge Check
    overage = data.get("Overage Charge ($/mile)")
    if overage != "Not Found" and overage > 0.25:
        score -= 5

    return max(0, min(score, 100))

# =========================
# 4. MAIN APP LOGIC
# =========================
uploaded_files = st.file_uploader(
    "📄 Upload Lease Contract PDFs (2 or more)",
    type=["pdf"],
    accept_multiple_files=True
)

contracts = []

if uploaded_files:
    for file in uploaded_files:
        # 1. OCR & Extract
        text = extract_text_from_pdf_ocr(file)
        fields = extract_fields(text)
        fields["Contract"] = file.name
        
        # 2. CALCULATE SCORE (This is the critical step!)
        fields["Fairness Score"] = calculate_fairness_score(fields)
        
        contracts.append(fields)

# =========================
# 5. DISPLAY DASHBOARD
# =========================
if contracts:
    df = pd.DataFrame(contracts).set_index("Contract").T

    tab1, tab2 = st.tabs(["📊 Comparison Table", "💡 Fairness Insights"])

    # ---------- TAB 1: TABLE ----------
    with tab1:
        st.subheader("Side-by-Side Comparison")
        st.dataframe(df, use_container_width=True)

    # ---------- TAB 2: VISUAL INSIGHTS ----------
    with tab2:
        st.subheader("Fairness Analysis")
        
        for contract in contracts:
            st.markdown(f"## 📄 {contract['Contract']}")
            
            # --- SCORE CARD DISPLAY ---
            score = contract.get("Fairness Score", 100) # Default to 100 if missing
            score_color = "green" if score >= 80 else "orange" if score >= 50 else "red"
            
            # Render HTML Card
            st.markdown(f"""
            <div style="
                border: 2px solid {score_color}; 
                border-radius: 10px; 
                padding: 15px; 
                margin-bottom: 20px; 
                background-color: #f9f9f9; 
                width: 300px;">
                <h4 style="margin:0; color: #555;">Fairness Score</h4>
                <h1 style="margin:0; font-size: 48px; color: {score_color};">{score}/100</h1>
            </div>
            """, unsafe_allow_html=True)
            # ---------------------------

            col1, col2, col3 = st.columns(3)

            with col1:
                st.metric("APR (%)", contract["Interest Rate (APR %)"])
                st.metric("Monthly ($)", contract["Monthly Payment ($)"])

            with col2:
                st.metric("Down ($)", contract["Down Payment ($)"])
                st.metric("Residual ($)", contract["Residual Value ($)"])

            with col3:
                st.metric("Mileage", contract["Mileage Allowance (Miles)"])
                st.metric("Overage ($/mile)", contract["Overage Charge ($/mile)"])

            # Red Flags Logic
            st.markdown("### ⚠️ Risk Factors")
            flags = []

            if contract["Interest Rate (APR %)"] == "Not Found":
                flags.append("APR not detected.")
            if contract["Overage Charge ($/mile)"] != "Not Found" and contract["Overage Charge ($/mile)"] > 0.30:
                flags.append("High overage charge.")
            
            # Show detected junk fees
            if contract.get("Junk Fees"):
                flags.append(f"Hidden Fees Found: {', '.join(contract['Junk Fees'])}")

            if flags:
                for f in flags:
                    st.error(f)
            else:
                st.success("No major red flags detected.")

            st.divider()

else:
    st.info("👆 Upload at least 2 lease contract PDFs to compare.")