import streamlit as st
import pdfplumber
import os
import re
import uuid
from datetime import datetime
from dotenv import load_dotenv
from google import genai
from fpdf import FPDF

# =========================
# ENV + CONFIG
# =========================
load_dotenv()

st.set_page_config(
    page_title="AI Lease Negotiation Assistant",
    page_icon="🤝",
    layout="wide"
)

st.title("🤖 AI Lease Negotiation Assistant")
st.caption("• Contract Aware • Rule-Based")

# =========================
# GEMINI
# =========================
API_KEY = os.getenv("GEMINI_API_KEY")
if not API_KEY:
    st.error("❌ GEMINI_API_KEY missing")
    st.stop()

client = genai.Client(api_key=API_KEY)

# =========================
# SESSION STATE INIT
# =========================
if "all_sessions" not in st.session_state:
    st.session_state.all_sessions = {}   # ✅ DICT (FIX)

if "current_session" not in st.session_state:
    st.session_state.current_session = None

if "contract_text" not in st.session_state:
    st.session_state.contract_text = ""

if "chat_count" not in st.session_state:
    st.session_state.chat_count = 0

# =========================
# PDF TEXT EXTRACTION
# =========================
def extract_text(file):
    text = ""
    with pdfplumber.open(file) as pdf:
        for page in pdf.pages:
            if page.extract_text():
                text += page.extract_text() + "\n"
    return text

# =========================
# FAIRNESS SCORE
# =========================
def calculate_fairness_score(text):
    score = 100
    apr = re.search(r"(\d+\.?\d*)\s*%", text)
    if apr and float(apr.group(1)) > 5:
        score -= 15
    if "overage" in text.lower():
        score -= 10
    if "early termination" in text.lower():
        score -= 5
    if "documentation fee" in text.lower():
        score -= 10
    return max(score, 0)

# =========================
# PDF EXPORT
# =========================
def export_chat_pdf(messages):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(True, 15)
    pdf.set_font("Arial", size=11)

    for m in messages:
        role = "USER" if m["role"] == "user" else "ASSISTANT"
        pdf.multi_cell(0, 8, f"{role}:\n{m['content']}\n")

    filename = f"chat_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    pdf.output(filename)
    return filename

# =========================
# SIDEBAR
# =========================
with st.sidebar:
    st.header("📄 Upload Contract")
    uploaded_pdf = st.file_uploader("Upload Lease / Loan PDF", type=["pdf"])

    if uploaded_pdf:
        st.session_state.contract_text = extract_text(uploaded_pdf)
        st.success("✅ Contract Loaded")

    st.divider()
    st.header("💬 Chat History")

    if st.button("➕ New Chat"):
        sid = str(uuid.uuid4())
        st.session_state.all_sessions[sid] = {
            "name": f"Chat {len(st.session_state.all_sessions)+1}",
            "messages": [],
            "created": datetime.now()
        }
        st.session_state.current_session = sid
        st.rerun()

    for sid, data in st.session_state.all_sessions.items():
        col1, col2 = st.columns([4, 1])
        if col1.button(data["name"], key=sid):
            st.session_state.current_session = sid
            st.rerun()
        if col2.button("🗑", key=f"del_{sid}"):
            del st.session_state.all_sessions[sid]
            if st.session_state.current_session == sid:
                st.session_state.current_session = None
            st.rerun()

# =========================
# METRICS
# =========================
if st.session_state.contract_text:
    score = calculate_fairness_score(st.session_state.contract_text)
    c1, c2, c3 = st.columns(3)
    c1.metric("📊 Fairness Score", f"{score}/100")
    c2.metric("💬 Chat Usage Count", st.session_state.chat_count)
    c3.metric("🕒 Time", datetime.now().strftime("%H:%M:%S"))
    st.divider()

# =========================
# CHAT DISPLAY
# =========================
if st.session_state.current_session:
    messages = st.session_state.all_sessions[st.session_state.current_session]["messages"]

    for msg in messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

# =========================
# CHAT INPUT
# =========================
if st.session_state.current_session and st.session_state.contract_text:
    user_input = st.chat_input("Ask to analyze or negotiate the contract...")

    if user_input:
        st.session_state.chat_count += 1
        messages.append({"role": "user", "content": user_input})

        prompt = f"""
You are an expert car lease and loan negotiation assistant.

Rules:
- Follow real-world lease rules
- Suggest realistic counter offers
- Identify junk fees
- Generate professional negotiation emails
- Never hallucinate numbers

Contract Text:
{st.session_state.contract_text}

Conversation:
{messages}

User Question:
{user_input}
"""

        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt
        )

        reply = response.text
        messages.append({"role": "assistant", "content": reply})
        st.rerun()

# =========================
# PDF DOWNLOAD
# =========================
if st.session_state.current_session:
    messages = st.session_state.all_sessions[st.session_state.current_session]["messages"]
    if messages and st.button("📄 Download Chat as PDF"):
        file = export_chat_pdf(messages)
        with open(file, "rb") as f:
            st.download_button("⬇️ Download", f, file_name=file)