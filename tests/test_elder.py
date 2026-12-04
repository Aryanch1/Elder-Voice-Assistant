#!/usr/bin/env python3
"""Tests for the Elder Voice Assistant. Run from the project folder:

    python -m unittest discover -s tests -v
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from elder import (SAFETY_LINE, answer_question, load_kb, rewrite_jargon,
                   shape_answer)


def sentence_count(text):
    return len([s for s in text.replace("\n", " ").split(".") if s.strip()])


class TestKnowledgeBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kb = load_kb()

    def test_kb_has_at_least_30_entries(self):
        self.assertGreaterEqual(len(self.kb), 30)

    def test_every_answer_is_plain_and_short(self):
        for entry in self.kb:
            shaped = shape_answer(entry["answer"], entry["category"],
                                  entry.get("next_step", ""))
            self.assertLessEqual(sentence_count(shaped["answer"]), 3, entry["id"])
            self.assertEqual(shaped["answer"], entry["answer"].strip(), entry["id"])


class TestAnswering(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kb = load_kb()

    def test_medicine_timing_has_safety_line(self):
        result = answer_question("when should I take my blood pressure tablet", self.kb)
        self.assertTrue(result["matched"])
        self.assertEqual(result["entry_id"], "bp-tablet-timing")
        self.assertIn(SAFETY_LINE, result["text"])
        self.assertLessEqual(sentence_count(result["answer"]), 3)

    def test_missed_dose(self):
        result = answer_question("I forgot to take my medicine, what should I do?", self.kb)
        self.assertTrue(result["matched"])
        self.assertEqual(result["entry_id"], "missed-dose")
        self.assertIn("Never take two tablets together", result["answer"])

    def test_scam_question_gives_safety_advice(self):
        result = answer_question(
            "a man on the phone says he is from the bank and wants my pin", self.kb)
        self.assertTrue(result["matched"])
        self.assertEqual(result["entry_id"], "bank-pin-phone-scam")
        self.assertIn("never asks for your PIN", result["answer"])
        self.assertIn(SAFETY_LINE, result["text"])

    def test_lottery_scam(self):
        result = answer_question("I got a message that I won a lottery prize", self.kb)
        self.assertTrue(result["matched"])
        self.assertEqual(result["entry_id"], "lottery-scam")

    def test_video_call(self):
        result = answer_question("how do I video call my son on WhatsApp", self.kb)
        self.assertTrue(result["matched"])
        self.assertEqual(result["entry_id"], "whatsapp-video-call")
        self.assertEqual(result["safety_line"], "")

    def test_unknown_question_gets_kind_fallback(self):
        result = answer_question("how do I fix the roof tiles before winter", self.kb)
        self.assertFalse(result["matched"])
        self.assertIn("I do not know that one yet", result["answer"])
        for topic in ("Medicines", "Scam safety", "Video calls"):
            self.assertIn(topic, result["answer"])

    def test_empty_question_gets_fallback(self):
        result = answer_question("   ", self.kb)
        self.assertFalse(result["matched"])


class TestShaper(unittest.TestCase):
    def test_caps_long_answer_to_three_sentences(self):
        long_answer = ("One. Two. Three. Four. Five. Six.")
        shaped = shape_answer(long_answer, "general", "Do one small thing.")
        self.assertEqual(shaped["answer"], "One. Two. Three.")
        self.assertLessEqual(sentence_count(shaped["answer"]), 3)

    def test_safety_line_only_for_health_and_money(self):
        self.assertEqual(shape_answer("Ok.", "health", "")["safety_line"], SAFETY_LINE)
        self.assertEqual(shape_answer("Ok.", "money", "")["safety_line"], SAFETY_LINE)
        self.assertEqual(shape_answer("Ok.", "general", "")["safety_line"], "")

    def test_jargon_is_rewritten(self):
        out = rewrite_jargon("Take your medication at approximately the same time and utilize water.")
        self.assertNotIn("medication", out.lower())
        self.assertIn("medicine", out)
        self.assertIn("about", out)
        self.assertIn("use water", out)

    def test_every_answer_ends_with_next_step(self):
        result = answer_question("what is an OTP", load_kb())
        self.assertTrue(result["matched"])
        self.assertIn("One small next step:", result["text"])

    def test_speak_text_is_plain(self):
        result = answer_question("how do I turn on the torch on my phone", load_kb())
        self.assertTrue(result["matched"])
        self.assertNotIn("\n", result["speak_text"])
        self.assertNotIn("=", result["speak_text"])


if __name__ == "__main__":
    unittest.main()
