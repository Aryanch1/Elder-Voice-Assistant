# Elder Voice Assistant

A question-and-answer helper made for elderly users. You ask an everyday
question in simple words, and it answers in at most **three short sentences**,
in big plain language that is easy to read and easy to read aloud. It works
fully offline, needs no account, and never invents an answer: if it does not
know something, it says so kindly and lists what it can help with.

## Who it helps

Older people who are not comfortable with fast, crowded apps and small print:
a parent who forgets tablet timings, a grandparent who got a frightening bank
message, anyone who wants one clear answer instead of twenty search results.
Topics covered: medicines, weather words, video calls with family, phone
settings, pension and bank safety, festival dates, and scam safety.

## The design rules (these rules are the product)

1. **At most 3 short sentences per answer.** Long answers get lost. The limit
   is enforced in code, not just in writing style.
2. **No jargon.** Hard words (like "medication" or "approximately") are
   rewritten to plain words by a blocklist in the answer shaper.
3. **Every answer ends with one gentle next step.** One small action the
   person can actually do, like "Set a daily alarm on your phone."
4. **Health and money answers carry a safety line:** "Please confirm this
   with your family, or with your doctor or bank." A simple tool must never
   be the last word on a tablet dose or a bank account.
5. **No invented answers.** Answers come only from a hand-written knowledge
   base. An unknown question gets a kind fallback with the topic list.

## Install

You need Python 3. Nothing else for the command line tool.

```bash
git clone <this-repo> elder-voice-assistant
cd elder-voice-assistant
```

For the web API you also need Flask:

```bash
pip install flask
```

## How to use

### Ask one question

```bash
python elder.py "when should I take my blood pressure tablet"
```

Real output:

```
==============================================================
  Most people take the blood pressure tablet at the same time every morning. Keeping one fixed time helps the medicine work well. Never change the time or dose on your own.
  Please confirm this with your family, or with your doctor or bank.
  One small next step: Set a daily alarm on your phone for your tablet time.
==============================================================
```

```bash
python elder.py "a caller says my bank account will be blocked and asks for my card number"
```

```
==============================================================
  Banks do not block accounts through sudden calls or message links. This is a fear trick to make you act fast and share details. Do not click the link and do not share anything.
  Please confirm this with your family, or with your doctor or bank.
  One small next step: Go to your bank branch or call the number printed on your bank card.
==============================================================
```

An unknown question gets the honest fallback:

```bash
python elder.py "how do I fix the roof tiles before winter"
```

```
==============================================================
  I am sorry, I do not know that one yet. I can help with Medicines, Weather words, Video calls, Phone help, Pension and bank, Scam safety, Festivals, and Everyday help. Please try asking in simple words, one thing at a time.
  One small next step: Pick one topic above and ask a short question about it.
==============================================================
```

### Sit and ask many questions

```bash
python elder.py
```

Type a question, press Enter, read the answer. Type `topics` to see the
topic list, and `quit` to stop.

### Hear the answer read aloud

```bash
python elder.py --speak "how do I turn on the torch"
```

With `--speak`, the answer is read aloud **if your computer has a speech
tool** (`say` on macOS, `espeak` on Linux). If it does not, the answer is
simply printed, and the tool tells you so. It never crashes over speech.

### Web API

```bash
python app.py
```

```bash
curl -s -X POST http://127.0.0.1:5000/ask \
  -H 'Content-Type: application/json' \
  -d '{"question":"what is an otp"}'
```

Real response:

```json
{
  "answer": "An OTP is a secret code the bank sends only to you. It is like the key to your money box. Never tell this code to any person, even if they say they are from the bank.",
  "matched": true,
  "next_step": "If anyone asks for your code, cut the call and tell your family.",
  "safety_line": "Please confirm this with your family, or with your doctor or bank.",
  "ssml_text": "An OTP is a secret code the bank sends only to you. It is like the key to your money box. Never tell this code to any person, even if they say they are from the bank. Please confirm this with your family, or with your doctor or bank. One small next step. If anyone asks for your code, cut the call and tell your family.",
  "text": "An OTP is a secret code the bank sends only to you. It is like the key to your money box. Never tell this code to any person, even if they say they are from the bank.\nPlease confirm this with your family, or with your doctor or bank.\nOne small next step: If anyone asks for your code, cut the call and tell your family.",
  "topic": "Pension and bank"
}
```

`text` is the shaped answer for the screen. `ssml_text` is the same answer
as one plain string with no line breaks and no special characters, safe to
wrap in SSML `<speak>` tags or hand to any speech tool. `GET /health`
returns `{"status": "ok", "questions": 37}`.

## How it works, step by step

1. **Knowledge base.** `knowledge.json` holds 37 hand-written entries (111
   example question phrasings). Each entry has a topic, a health/money/general
   category, keywords, a plain answer, and one gentle next step.
2. **Matching.** Your question is cleaned into words. Each entry scores
   points for every keyword phrase found in your question (longer phrases
   score more), plus a small bonus for words shared with the stored example
   questions. The best entry wins, but only if it clears a minimum score.
3. **Fallback.** Below the minimum score, the assistant does not guess. It
   returns the kind fallback with the full topic list.
4. **Shaping.** The winning answer passes through the shaper in `elder.py`:
   jargon words are rewritten from the blocklist, the body is capped at 3
   sentences, the safety line is added for health and money topics, and the
   next step is attached last.
5. **Speaking.** With `--speak`, the plain speech string is sent to the
   operating system's speech tool when one exists.

Festival dates are handled honestly: dates move every year with the moon
calendar, so the assistant explains why and points to the home calendar or
family instead of stating a date it cannot be sure of.

## Speech support, honestly

- **Reading aloud** works where the OS speech tool exists: `say` ships with
  macOS; `espeak` is a common Linux package (`sudo apt install espeak`). On
  Windows, and on machines without either tool, answers are printed in large
  clear formatting instead. The API's `ssml_text` field lets any external
  speech service do the reading.
- **Voice input** is only available if a local speech recognizer
  (`speech_recognition` with an offline engine) is installed, via
  `python elder.py --listen`. On most machines it is not installed, and then
  the tool says so plainly. **Typed input is the supported path
  everywhere.**

## Tests

```bash
python -m unittest discover -s tests -v
```

14 tests, all passing. They cover: a medicine timing question returning a
shaped answer with the safety line, a missed-dose answer, scam questions
returning safety advice, a video call answer with no safety line, an unknown
question returning the fallback with the topic list, the shaper capping a
six-sentence answer to three, the safety line appearing only for health and
money, and jargon being rewritten to plain words.

## Project structure

```
elder-voice-assistant/
├── elder.py          # core: matching, answer shaper, speech, CLI
├── app.py            # Flask API: GET /health, POST /ask
├── knowledge.json    # 37 hand-written Q&A entries, 111 phrasings
├── tests/
│   └── test_elder.py # 14 tests
├── LICENSE           # MIT
└── README.md
```

## Growing the knowledge base

Add an entry to `knowledge.json` with the same fields: `id`, `topic`,
`category` (`health`, `money`, or `general`), `keywords`, `questions`
(2 or 3 natural phrasings), a plain `answer` of at most 3 short sentences,
and a `next_step`. Run the tests after every change; they check every
stored answer against the design rules.

## License

MIT. Copyright (c) 2026 Aryanmouli Cherupalli.
