"""Run with:  python -m unittest discover -s tests"""
import os
import sys
import tempfile
import unittest

os.environ["VOICEFLOW_DATA"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app          # noqa: E402
from models import db        # noqa: E402
from services import nlu     # noqa: E402

HEADERS = {"X-VoiceFlow": "1"}

# sentence -> where the caller should end up
SENTENCES = {
    "I want to pay my bill": "pay",
    "can i make a payment please": "pay",
    "saya nak bayar bil": "pay",
    "check my balance": "balance",
    "how much do I owe": "balance",
    "nak semak baki akaun saya": "balance",
    "berapa bil saya": "balance",
    "my internet is broken": "tech",
    "the wifi is very slow": "tech",
    "internet saya rosak": "tech",
    "takde internet dari pagi": "tech",
    "my app is not working": "tech",
    "I forgot my password": "account",
    "I lost my card": "account",
    "saya lupa kata laluan": "account",
    "kad saya hilang": "account",
    "book an appointment": "book",
    "I want to book an apointment": "book",
    "saya nak buat janji temu": "book",
    "please cancel my appointment": "manage",
    "nak tukar tarikh temujanji": "manage",
    "appointment": "appointment",
    "billing": "billing",
    "biling": "billing",
    "support": "support",
    "talk to a human": "agent",
    "I want to speak to someone about my bill": "agent",
    "cakap dengan manusia": "agent",
    "agent": "agent",
    "not billing, internet problem": "tech",
    "banana helicopter": None,
    "what a lovely day": None,
}


class UnderstandingTests(unittest.TestCase):
    def test_sentences(self):
        for sentence, expected in SENTENCES.items():
            with self.subTest(sentence=sentence):
                found, _ = nlu.choose_destination(nlu.score_intents(sentence))
                self.assertEqual(found, expected)

    def test_picks_best_speech_alternative(self):
        _, used = nlu.understand(["pay my bell pepper", "pay my bill"])
        self.assertEqual(used, "pay my bill")

    def test_spoken_numbers(self):
        self.assertEqual(nlu.spoken_number("option two"), "2")
        self.assertEqual(nlu.spoken_number("satu"), "1")
        self.assertIsNone(nlu.spoken_number("I have one bill to pay"))


class CallTests(unittest.TestCase):
    def setUp(self):
        db.set_wait_minutes(4)
        self.client = app.test_client()
        self.turn = self.post("/api/call/start", language="en")

    def post(self, url, **data):
        return self.client.post(url, json=data, headers=HEADERS).get_json()

    def key(self, key):
        self.turn = self.post("/api/call/input", key=key)
        return self.turn

    def say(self, text):
        self.turn = self.post("/api/call/input", alternatives=[text])
        return self.turn

    def test_language_is_asked_first(self):
        self.assertEqual(self.turn["node"], "language")
        self.assertEqual(self.say("melayu")["lang"], "ms")

    def test_no_menu_has_more_than_four_choices(self):
        for user_type in "123":
            self.post("/api/call/start")
            self.key("1")
            self.assertLessEqual(len(self.turn["options"]), 4)
            self.key(user_type)
            # "#" is the back key, not another choice
            self.assertLessEqual(len([o for o in self.turn["options"] if o["key"] != "#"]), 4)
            self.assertIn("0", [o["key"] for o in self.turn["options"]])

    def test_customer_can_be_spoken(self):
        self.key("1")
        actions = [o["action"] for o in self.say("customer")["options"]]
        self.assertEqual(actions, ["billing", "support", "agent"])   # Figure 4.6

    def test_agent_offered_at_every_menu(self):
        for step in ("1", "1", "1", "1"):
            self.assertIn("agent", [o["action"] for o in self.turn["options"]])
            self.key(step)

    def test_pay_bill_needs_confirmation(self):
        self.assertEqual(self.say("I want to pay my bill")["node"], "pay_confirm")
        self.assertNotIn("pay", self.turn["completed"])
        self.assertIn("pay", self.say("yes")["completed"])

    def test_no_cancels_payment(self):
        self.say("pay my bill")
        self.assertEqual(self.say("no")["node"], "main")
        self.assertNotIn("pay", self.turn["completed"])

    def test_two_failures_go_to_agent(self):
        self.key("1")
        self.key("1")
        self.assertEqual(self.say("banana")["node"], "main")
        self.assertEqual(self.say("helicopter")["node"], "queue")

    def test_callback_only_when_wait_over_three_minutes(self):
        self.key("0")
        self.assertIn("callback", [o["action"] for o in self.turn["options"]])
        db.set_wait_minutes(2)
        self.post("/api/call/start")
        self.key("0")
        self.assertNotIn("callback", [o["action"] for o in self.turn["options"]])

    def test_callback_with_keypad(self):
        self.key("0")
        self.key("1")
        for digit in "0123456789":
            self.key(digit)
        self.assertIn("callback", self.key("#")["completed"])

    def test_bad_phone_number_is_rejected(self):
        self.key("0")
        self.key("1")
        self.key("5")
        self.assertEqual(self.key("#")["node"], "phone")

    def test_live_agent(self):
        self.key("0")
        admin = app.test_client()
        admin.post("/login", data={"username": "admin", "password": "admin123"})
        waiting = admin.get("/admin/api/desk").get_json()
        self.assertTrue(waiting)
        sid = waiting[-1]["session_id"]
        with self.client.session_transaction() as session:
            sid = session["call_id"]
        for payload in ({"action": "accept"}, {"action": "message", "text": "Hi there"}):
            self.assertEqual(admin.post(f"/admin/api/desk/{sid}", json=payload,
                                        headers=HEADERS).status_code, 200)
        messages = self.client.get("/api/call/poll?after=0").get_json()["messages"]
        self.assertEqual(messages[-1]["message"], "Hi there")

    def test_ended_call_refuses_input(self):
        self.post("/api/call/end")
        response = self.client.post("/api/call/input", json={"key": "1"}, headers=HEADERS)
        self.assertEqual(response.status_code, 409)


class SecurityAndPageTests(unittest.TestCase):
    def test_public_pages(self):
        client = app.test_client()
        for url in ("/ivr", "/ivr?lang=ms", "/traditional", "/evaluate",
                    "/why-voiceflow", "/feedback", "/login"):
            self.assertEqual(client.get(url).status_code, 200, url)
        self.assertEqual(client.get("/nothing").status_code, 404)

    def test_admin_needs_login(self):
        client = app.test_client()
        self.assertEqual(client.get("/admin/dashboard").status_code, 302)
        self.assertEqual(client.get("/admin/api/calls").status_code, 401)
        self.assertEqual(client.get("/admin/export/calls.csv").status_code, 302)

    def test_admin_pages(self):
        client = app.test_client()
        client.post("/login", data={"username": "admin", "password": "admin123"})
        for page in ("dashboard", "calls", "desk", "records", "keywords",
                     "evaluation", "settings"):
            self.assertEqual(client.get(f"/admin/{page}").status_code, 200, page)
        for name in ("calls", "records", "study", "sus"):
            self.assertEqual(client.get(f"/admin/export/{name}.csv").status_code, 200, name)

    def test_forged_post_is_refused(self):
        self.assertEqual(app.test_client().post("/api/call/start", json={}).status_code, 403)

    def test_sus_score(self):
        client = app.test_client()
        response = client.post("/api/study/sus", headers=HEADERS, json={
            "participant": "P1", "system": "voiceflow", "answers": [5, 1] * 5})
        self.assertEqual(response.get_json()["score"], 100)


if __name__ == "__main__":
    unittest.main()
