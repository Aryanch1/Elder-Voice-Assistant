#!/usr/bin/env python3
"""Small web API for the Elder Voice Assistant.

Run:
    python app.py

Then:
    GET  /health          -> {"status": "ok", "questions": 37}
    POST /ask {"question": "what is an otp"}
        -> {"matched": true, "topic": "Pension and bank",
            "answer": "...", "safety_line": "...", "next_step": "...",
            "text": "...", "ssml_text": "..."}

The "text" field is the full shaped answer for reading on screen.
The "ssml_text" field is the same answer as one plain string with no line
breaks and no special characters, safe to wrap in SSML <speak> tags or to
hand to any speech tool.
"""

from flask import Flask, jsonify, request

from elder import answer_question, load_kb

app = Flask(__name__)
KB = load_kb()


@app.get("/health")
def health():
    return jsonify({"status": "ok", "questions": len(KB)})


@app.post("/ask")
def ask():
    data = request.get_json(silent=True) or {}
    question = str(data.get("question", "")).strip()
    if not question:
        return jsonify({"error": "please send a question"}), 400
    result = answer_question(question, KB)
    return jsonify({
        "matched": result["matched"],
        "topic": result["topic"],
        "answer": result["answer"],
        "safety_line": result["safety_line"],
        "next_step": result["next_step"],
        "text": result["text"],
        "ssml_text": result["speak_text"],
    })


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
