#!/usr/bin/env python3
"""Elder Voice Assistant.

A simple question-and-answer helper for elderly users. The user types (or, when
a local speech tool exists, speaks) an everyday question and gets back a short,
plain answer of at most three sentences, written in big simple words so it is
easy to read and easy to read aloud.

The assistant works fully offline. Answers come from a small, hand-written
knowledge base (knowledge.json). Nothing is invented: a question with no good
match gets a kind fallback that lists the topics the assistant can help with.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
KB_PATH = os.path.join(HERE, "knowledge.json")

MAX_SENTENCES = 3

SAFETY_LINE = "Please confirm this with your family, or with your doctor or bank."

# Words that are too hard for the audience. If a stored answer contains one of
# these, the shaper rewrites it using the plain word from JARGON_PLAIN before
# the answer is shown. The knowledge base is written plainly, so this is a
# safety net, and it is covered by the tests.
JARGON_PLAIN = {
    "medication": "medicine",
    "medications": "medicines",
    "approximately": "about",
    "utilize": "use",
    "utilise": "use",
    "purchase": "buy",
    "assistance": "help",
    "immediately": "right away",
    "frequently": "often",
    "additional": "more",
    "sufficient": "enough",
    "device": "phone",
    "devices": "phones",
    "consume": "take",
    "dosage": "dose",
    "hypertension": "high blood pressure",
    "individual": "person",
    "commence": "start",
}
JARGON_BLOCKLIST = set(JARGON_PLAIN)

STOPWORDS = {
    "a", "an", "the", "is", "it", "i", "my", "me", "do", "does", "did",
    "can", "could", "should", "would", "what", "why", "how", "when", "where",
    "to", "of", "on", "in", "for", "and", "or", "if", "this", "that", "am",
    "are", "was", "will", "be", "with", "from", "by", "at", "so", "get",
}


def _tokens(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def _sentences(text):
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p.strip() for p in parts if p.strip()]


def load_kb(path=KB_PATH):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def rewrite_jargon(text):
    """Replace blocklisted jargon words with plain words, keeping case."""

    def repl(match):
        word = match.group(0)
        plain = JARGON_PLAIN.get(word.lower())
        if plain is None:
            return word
        if word[0].isupper():
            return plain[0].upper() + plain[1:]
        return plain

    pattern = r"\b(" + "|".join(sorted(JARGON_BLOCKLIST)) + r")\b"
    return re.sub(pattern, repl, text, flags=re.IGNORECASE)


def shape_answer(answer_text, category, next_step):
    """Shape a stored answer to the design rules.

    Returns a dict with the shaped body (at most MAX_SENTENCES sentences,
    jargon rewritten), the gentle next step, the safety line (health and
    money topics only), and ready-to-use text forms.
    """
    body = rewrite_jargon(answer_text.strip())
    sents = _sentences(body)
    if len(sents) > MAX_SENTENCES:
        sents = sents[:MAX_SENTENCES]
    body = " ".join(sents)

    safety = SAFETY_LINE if category in ("health", "money") else ""

    lines = [body]
    if safety:
        lines.append(safety)
    if next_step:
        lines.append("One small next step: " + next_step.strip())
    text = "\n".join(lines)

    # Plain string for speech tools: no line breaks, no special characters,
    # and the next step introduced with a full stop so it reads naturally.
    speak_lines = [body]
    if safety:
        speak_lines.append(safety)
    if next_step:
        speak_lines.append("One small next step. " + next_step.strip())
    speak_text = " ".join(speak_lines)
    speak_text = re.sub(r"[^A-Za-z0-9 .,?!']", " ", speak_text)
    speak_text = re.sub(r"\s+", " ", speak_text).strip()

    return {
        "answer": body,
        "next_step": next_step or "",
        "safety_line": safety,
        "text": text,
        "speak_text": speak_text,
    }


def score_entry(question, entry):
    """Keyword score of one entry against a question.

    Each keyword phrase found in the question adds points (longer phrases
    count more). Words shared with the stored example questions add a small
    bonus, so natural phrasings match even without exact keywords.
    """
    q = " " + " ".join(_tokens(question)) + " "
    score = 0
    for kw in entry.get("keywords", []):
        kw_tokens = _tokens(kw)
        if not kw_tokens:
            continue
        phrase = " " + " ".join(kw_tokens) + " "
        if phrase in q:
            score += 3 + len(kw_tokens)
    q_words = set(_tokens(question)) - STOPWORDS
    for variant in entry.get("questions", []):
        overlap = len(q_words & (set(_tokens(variant)) - STOPWORDS))
        score += overlap // 2
    return score


MIN_SCORE = 4


def topic_list(kb):
    seen = []
    for entry in kb:
        if entry["topic"] not in seen:
            seen.append(entry["topic"])
    return seen


def fallback_result(kb):
    topics = topic_list(kb)
    text_topics = ", ".join(topics[:-1]) + ", and " + topics[-1]
    answer = (
        "I am sorry, I do not know that one yet. "
        "I can help with " + text_topics + ". "
        "Please try asking in simple words, one thing at a time."
    )
    return {
        "matched": False,
        "entry_id": None,
        "topic": None,
        "answer": answer,
        "next_step": "Pick one topic above and ask a short question about it.",
        "safety_line": "",
        "text": answer + "\nOne small next step: Pick one topic above and ask a short question about it.",
        "speak_text": answer + " One small next step: Pick one topic above and ask a short question about it.",
    }


def answer_question(question, kb=None):
    """Answer one question from the knowledge base. Never invents."""
    if kb is None:
        kb = load_kb()
    question = (question or "").strip()
    if not question:
        return fallback_result(kb)
    best, best_score = None, 0
    for entry in kb:
        s = score_entry(question, entry)
        if s > best_score:
            best, best_score = entry, s
    if best is None or best_score < MIN_SCORE:
        return fallback_result(kb)
    shaped = shape_answer(best["answer"], best["category"], best.get("next_step", ""))
    shaped["matched"] = True
    shaped["entry_id"] = best["id"]
    shaped["topic"] = best["topic"]
    return shaped


def find_speaker():
    """Return the OS speech command if one exists, else None."""
    if shutil.which("say"):
        return ["say"]
    if shutil.which("espeak"):
        return ["espeak", "-s", "130"]
    return None


def speak(text):
    """Read text aloud with the OS speech tool. Never raises."""
    cmd = find_speaker()
    if not cmd:
        return False
    try:
        subprocess.run(cmd + [text], check=False,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       timeout=120)
        return True
    except Exception:
        return False


def listen_once():
    """Try one voice question with a local recognizer, if installed.

    Returns the heard text, or None when voice input is not available on
    this machine. Typed input is the supported path; this is a bonus.
    """
    try:
        import speech_recognition as sr  # type: ignore
    except Exception:
        return None
    try:
        recognizer = sr.Recognizer()
        with sr.Microphone() as source:
            print("Listening... please speak now.")
            audio = recognizer.listen(source, timeout=8, phrase_time_limit=15)
        return recognizer.recognize_sphinx(audio)
    except Exception:
        return None


def print_big(result):
    print()
    print("=" * 62)
    for line in result["text"].split("\n"):
        print("  " + line)
    print("=" * 62)
    print()


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Elder Voice Assistant: simple spoken answers to everyday questions.")
    parser.add_argument("question", nargs="*", help="ask one question and exit")
    parser.add_argument("--speak", action="store_true",
                        help="read the answer aloud if an OS speech tool exists")
    parser.add_argument("--listen", action="store_true",
                        help="take one question by voice if a local recognizer is installed")
    args = parser.parse_args(argv)

    kb = load_kb()

    if args.listen:
        heard = listen_once()
        if heard:
            print("You asked: " + heard)
            result = answer_question(heard, kb)
            print_big(result)
            if args.speak:
                speak(result["speak_text"])
            return 0
        print("Voice input is not available on this machine.")
        print("Please type your question instead, like this:")
        print('  python elder.py "when should I take my blood pressure tablet"')
        return 0

    if args.question:
        result = answer_question(" ".join(args.question), kb)
        print_big(result)
        if args.speak and not speak(result["speak_text"]):
            print("(No speech tool found on this machine, so I printed the answer.)")
        return 0

    print("Elder Voice Assistant")
    print("Ask me an everyday question. Type 'topics' to see what I know,")
    print("or type 'quit' to stop.")
    while True:
        try:
            line = input("\nYour question: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye. Take care.")
            return 0
        if not line:
            continue
        if line.lower() in ("quit", "exit", "bye"):
            print("Goodbye. Take care.")
            return 0
        if line.lower() == "topics":
            print("I can help with: " + ", ".join(topic_list(kb)) + ".")
            continue
        result = answer_question(line, kb)
        print_big(result)
        if args.speak:
            speak(result["speak_text"])


if __name__ == "__main__":
    sys.exit(main())
