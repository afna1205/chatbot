import json
import os
import io
import httpx
from bs4 import BeautifulSoup
from flask import Flask, request, jsonify, render_template
from mcp_engine import StrategyMCP
from strategy_builder import generate_strategy
from llm import call_model
from prompt import SYSTEM_PROMPT

try:
    from PyPDF2 import PdfReader
    PDF_SUPPORT = True
except ImportError:
    PDF_SUPPORT = False
    print("WARNING: PyPDF2 not installed.")

app = Flask(__name__)
mcp = StrategyMCP()


# ─────────────────────────────────────────────
# FILE EXTRACTION
# ─────────────────────────────────────────────

def extract_pdf_content(file_bytes: bytes, filename: str) -> str:
    if not PDF_SUPPORT:
        return f"[FILE: {filename}]\nERROR: PDF support not available."
    try:
        reader = PdfReader(io.BytesIO(file_bytes))
        text_parts = []
        for i, page in enumerate(reader.pages):
            page_text = page.extract_text()
            if page_text and page_text.strip():
                text_parts.append(f"--- Page {i+1} ---\n{page_text.strip()}")
        if not text_parts:
            return f"[FILE: {filename}]\nWARNING: No readable text found in PDF."
        full_text = "\n\n".join(text_parts)
        return f"[FILE: {filename}]\nEXTRACTED CONTENT:\n{full_text[:5000]}{'...(truncated)' if len(full_text) > 5000 else ''}"
    except Exception as e:
        return f"[FILE: {filename}]\nERROR reading PDF: {str(e)}"


def extract_file_content(file, filename: str) -> str:
    file_bytes = file.read()
    if filename.lower().endswith(".pdf"):
        return extract_pdf_content(file_bytes, filename)
    try:
        text = file_bytes.decode("utf-8", errors="ignore")
        return f"[FILE: {filename}]\nCONTENT:\n{text[:5000]}{'...(truncated)' if len(text) > 5000 else ''}"
    except Exception as e:
        return f"[FILE: {filename}]\nERROR reading file: {str(e)}"


# ─────────────────────────────────────────────
# LINK EXTRACTION
# ─────────────────────────────────────────────

def fetch_url_content(url: str) -> str:
    try:
        with httpx.Client(timeout=10.0, follow_redirects=True) as client:
            headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/91.0.4472.124 Safari/537.36"}
            response = client.get(url, headers=headers)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, "html.parser")
            for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
                tag.decompose()
            text = soup.get_text()
            lines = (line.strip() for line in text.splitlines())
            chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
            clean_text = "\n".join(chunk for chunk in chunks if chunk)
            return f"[URL: {url}]\nEXTRACTED CONTENT:\n{clean_text[:5000]}{'...(truncated)' if len(clean_text) > 5000 else ''}"
    except Exception as e:
        return f"[URL: {url}]\nERROR fetching content: {str(e)}"


def build_analysis_context(attachments: list) -> str:
    if not attachments:
        return ""
    combined = "\n\n".join(attachments)
    return f"""The user has shared the following material. Before asking your next question:
1. In 1-2 sentences, acknowledge what you found (show you actually read it).
2. Ask ONE smart question that bridges from the content to their deeper strategy.

MATERIAL:
{combined}
"""


# ─────────────────────────────────────────────
# ROUTES
# ─────────────────────────────────────────────

@app.route("/")
def home():
    mcp.reset()
    return render_template("index.html")


@app.route("/chat", methods=["POST"])
def chat():
    user_input = request.form.get("message", "").strip()
    link = request.form.get("link", "").strip()
    file = request.files.get("file")

    # ── Correctly detect if a real file was uploaded ──
    has_file = file is not None and file.filename != ""

    attachments = []
    if link:
        print(f"[INFO] Fetching link: {link}")
        attachments.append(fetch_url_content(link))
    if has_file:
        print(f"[INFO] Reading file: {file.filename}")
        attachments.append(extract_file_content(file, file.filename))

    analysis_context = build_analysis_context(attachments)
    full_user_input = user_input
    if analysis_context:
        full_user_input = f"{user_input}\n\n{analysis_context}" if user_input else analysis_context

    # ─────────────────────────────────────────
    # STEP 0: INITIAL GREETING
    # ─────────────────────────────────────────
    if mcp.get_step() == 0 and not user_input and not link and not has_file:
        print("[INFO] Triggering initial greeting...")
        first_q = call_model(
            "You are a video content consultant. A new client just sat down. "
            "Give a one line warm welcome, then ask one sharp opening question. "
            "No introduction of yourself. No explaining what you do. Max 25 words total.",
            "You are a consultant. Output only what is asked. Nothing more."
        )
        print(f"[INFO] Opening: {first_q}")
        mcp.start_session(first_q)
        return jsonify({"type": "question", "message": first_q})

    # ─────────────────────────────────────────
    # REFLECTION PHASE
    # ─────────────────────────────────────────
    if mcp.is_reflecting:
        confirmation_prompt = (
            f"Did the user confirm/agree with the summary in this message: '{full_user_input}'? "
            "Reply ONLY with 'YES' or 'NO'."
        )
        is_confirmed = call_model(
            confirmation_prompt,
            "You are a simple confirmation analyzer. Output ONLY 'YES' or 'NO'."
        ).strip().upper()

        if "YES" in is_confirmed:
            mcp.add_user_message(full_user_input)
            mcp.mark_confirmed()
            result = generate_strategy({"full_session_log": mcp.get_context()})
            output_file = "strategy_analysis.json"
            try:
                with open(output_file, "w", encoding="utf-8") as f:
                    json.dump(result, f, indent=4)
            except Exception as e:
                print(f"[ERROR] File save failed: {e}")
            return jsonify({
                "type": "result",
                "strategy": result,
                "file_saved": output_file
            })
        else:
            mcp.is_reflecting = False

    # ─────────────────────────────────────────
    # ADD USER MESSAGE
    # ─────────────────────────────────────────
    mcp.add_user_message(full_user_input)

    # ─────────────────────────────────────────
    # REFLECTION TRIGGER
    # ─────────────────────────────────────────
    if mcp.should_reflect():
        mcp.mark_reflecting()
        reflection_prompt = f"""
Consultation History:
{mcp.get_context()}

INSTRUCTION: Summarize everything in ONE human sentence.
Start with: "Okay so here's what I'm picking up — "
End with: "Does that land?"
"""
        reflection = call_model(reflection_prompt, SYSTEM_PROMPT)
        mcp.add_consultant_message(reflection)
        return jsonify({"type": "question", "message": reflection})

    # ─────────────────────────────────────────
    # NORMAL CONSULTANT TURN
    # ─────────────────────────────────────────
    generation_prompt = f"""
Conversation so far:
{mcp.get_context()}

INSTRUCTION:
You are a sharp video content consultant in a real conversation.
Do three things in order — 40 to 60 words total:

1. REACT — Give a real insight or reframe about what they just said.
2. CONNECT — Show them something deeper about their idea they may not have seen.
3. ASK — One question that unlocks the next most important thing.

No markdown. No jargon. No options. Sound like a real person.
"""
    next_question = call_model(generation_prompt, SYSTEM_PROMPT)
    mcp.add_consultant_message(next_question)
    return jsonify({"type": "question", "message": next_question})


if __name__ == "__main__":
    app.run(debug=True, port=5000)