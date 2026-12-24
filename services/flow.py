"""The call flow (thesis Figure 4.4, 4.6 and 4.7).

One function, handle(), takes what the caller did and returns the next turn.
Voice, typing and the keypad all go through it, so they behave identically.

All account data here is demonstration data.
"""
import json
import re

from models import db
from services import nlu

MAX_FAILS = 2                 # thesis: two failed attempts -> human agent
CALLBACK_AFTER_MINUTES = 3    # FR6
BALANCE = "148.50"
DUE = {"en": "30 December 2026", "ms": "30 Disember 2026"}
SLOTS = [
    ("29 December 2026, 10:30 AM", "29 Disember 2026, 10:30 pagi"),
    ("30 December 2026, 2:00 PM", "30 Disember 2026, 2:00 petang"),
    ("4 January 2027, 9:00 AM", "4 Januari 2027, 9:00 pagi"),
]

# FR3 + FR4: at most three choices plus "agent", different per caller type
MAIN_MENU = {
    "citizen": ["billing", "support", "appointment"],
    "customer": ["billing", "support"],
    "patient": ["appointment", "billing", "support"],
    "business": ["billing", "support", "appointment"],
}
LABELS = {
    "billing": ("Billing", "Bil"),
    "support": ("Support", "Sokongan"),
    "appointment": ("Appointments", "Janji Temu"),
    "pay": ("Pay bill", "Bayar bil"),
    "balance": ("Check balance", "Semak baki"),
    "tech": ("Technical issue", "Masalah teknikal"),
    "account": ("Account issue", "Masalah akaun"),
    "book": ("Book new", "Tempah baharu"),
    "manage": ("Change or cancel", "Ubah atau batal"),
    "agent": ("Speak to an agent", "Cakap dengan petugas"),
    "yes": ("Yes, confirm", "Ya, sahkan"),
    "no": ("No, cancel", "Tidak, batal"),
    "main": ("Main menu", "Menu utama"),
    "end": ("End call", "Tamatkan panggilan"),
    "callback": ("Call me back", "Panggil saya semula"),
    "wait": ("Keep waiting", "Terus menunggu"),
    "english": ("English", "English"),
    "malay": ("Bahasa Melayu", "Bahasa Melayu"),
    "citizen": ("Citizen", "Warganegara"),
    "customer": ("Customer", "Pelanggan"),
    "patient": ("Patient", "Pesakit"),
    "business": ("Business owner", "Peniaga"),
}
TYPE_LABELS = {("patient", "billing"): ("Medical bills", "Bil perubatan"),
               ("business", "billing"): ("Business billing", "Bil perniagaan"),
               ("citizen", "billing"): ("Bills and payments", "Bil dan bayaran")}
SUBMENUS = {"billing": ["pay", "balance"], "support": ["tech", "account"],
            "appointment": ["book", "manage"]}


def pick(lang, english, malay):
    return malay if lang == "ms" else english


def label(call, action):
    if call["node"] == "usertype" and action == "citizen":
        return pick(call["lang"], "Citizen or customer", "Warganegara atau pelanggan")
    pair = TYPE_LABELS.get((call["user_type"], action)) or LABELS[action]
    return pick(call["lang"], *pair)


def options_for(call):
    node, data = call["node"], call["data"]
    if node == "language":
        items = [("1", "english"), ("2", "malay")]
    elif node == "usertype":
        # FR3 keeps this to 4 with the agent. "citizen" is labelled
        # "Citizen or customer"; saying "customer" still selects customer.
        items = [("1", "citizen"), ("2", "patient"), ("3", "business")]
    elif node == "main":
        items = [(str(i), a) for i, a in enumerate(MAIN_MENU[call["user_type"]], 1)]
    elif node in SUBMENUS:
        items = [(str(i), a) for i, a in enumerate(SUBMENUS[node], 1)] + [("#", "main")]
    elif node == "pay_confirm":
        items = [("1", "yes"), ("2", "no")]
    elif node == "balance":
        items = [("1", "pay"), ("#", "main")]
    elif node == "slots":
        items = [(str(i), f"slot{i}") for i in range(1, 4)] + [("#", "main")]
    elif node == "manage":
        items = [("1", "book"), ("2", "no"), ("#", "main")]
    elif node == "done":
        items = [("1", "main"), ("2", "end")]
    elif node == "queue":
        items = [("#", "main")]
        if data.get("offer_callback"):
            items = [("1", "callback"), ("2", "wait")] + items
    else:
        items = []
    if node not in ("queue", "connected", "ended", "phone"):
        items.append(("0", "agent"))
    result = []
    for key, action in items:
        if action.startswith("slot"):
            text = pick(call["lang"], *SLOTS[int(action[4]) - 1])
        elif node == "manage" and action == "book":
            text = pick(call["lang"], "Reschedule", "Tukar tarikh")
        elif node == "manage" and action == "no":
            text = pick(call["lang"], "Cancel appointment", "Batal janji temu")
        else:
            text = label(call, action)
        result.append({"key": key, "action": action, "label": text})
    return result


def menu_sentence(call):
    lang = call["lang"]
    parts = []
    for option in options_for(call):
        if option["key"] in ("#",):
            continue
        parts.append(pick(lang, f"{option['label']}, press {option['key']}.",
                          f"{option['label']}, tekan {option['key']}."))
    return " ".join(parts)


def prompt(call):
    lang, node = call["lang"], call["node"]
    if node == "language":
        return ("Welcome to VoiceFlow. For English, say English or press 1. "
                "Untuk Bahasa Melayu, sebut Melayu atau tekan 2.")
    if node == "usertype":
        return pick(lang, "Who are you calling as? ", "Anda menghubungi sebagai? ") + menu_sentence(call)
    if node == "main":
        return pick(lang, "How can I help? Tell me in your own words. ",
                    "Apa yang boleh saya bantu? Beritahu dengan ayat anda sendiri. ") + menu_sentence(call)
    if node == "billing":
        return pick(lang, "Billing. Do you want to pay, or check your balance? ",
                    "Bil. Anda mahu bayar, atau semak baki? ") + menu_sentence(call)
    if node == "support":
        return pick(lang, "Support. Is it a technical issue or an account issue? ",
                    "Sokongan. Masalah teknikal atau masalah akaun? ") + menu_sentence(call)
    if node == "appointment":
        return pick(lang, "Appointments. ", "Janji temu. ") + menu_sentence(call)
    if node == "pay_confirm":
        return pick(lang, f"Your balance is RM {BALANCE}. Shall I make the payment now? Say yes or no.",
                    f"Baki anda RM {BALANCE}. Buat bayaran sekarang? Sebut ya atau tidak.")
    if node == "balance":
        if call["data"].get("paid"):
            return pick(lang, "Your balance is RM 0.00. Nothing is due. Say main menu to continue.",
                        "Baki anda RM 0.00. Tiada bayaran tertunggak. Sebut menu utama untuk teruskan.")
        return pick(lang, f"Your balance is RM {BALANCE}, due on {DUE['en']}. To pay now, press 1.",
                    f"Baki anda RM {BALANCE}, perlu dibayar pada {DUE['ms']}. Untuk bayar sekarang, tekan 1.")
    if node == "slots":
        return pick(lang, "Choose a time. ", "Pilih masa. ") + menu_sentence(call)
    if node == "manage":
        booked = call["data"].get("slot")
        if booked is None:
            booked = 0
        when = pick(lang, *SLOTS[booked])
        return pick(lang, f"Your appointment is on {when}. To reschedule, press 1. To cancel it, press 2.",
                    f"Janji temu anda pada {when}. Untuk tukar tarikh, tekan 1. Untuk batal, tekan 2.")
    if node == "done":
        return pick(lang, "Anything else? Say main menu, or goodbye.",
                    "Ada lagi? Sebut menu utama, atau selesai.")
    if node == "queue":
        minutes = db.get_wait_minutes()
        text = pick(lang, f"I am transferring you to an agent. The estimated wait is {minutes} minutes.",
                    f"Saya memindahkan anda kepada petugas. Anggaran menunggu {minutes} minit.")
        if call["data"].get("offer_callback"):
            text += pick(lang, " For a callback instead, press 1. To keep waiting, press 2.",
                         " Untuk panggilan balik, tekan 1. Untuk terus menunggu, tekan 2.")
        return text
    if node == "phone":
        return pick(lang, "Enter your phone number on the keypad, then press hash. You may also type it.",
                    "Masukkan nombor telefon anda pada papan kekunci, kemudian tekan pagar. Anda juga boleh menaip.")
    return ""


def card_for(call):
    """Information shown on screen next to the phone."""
    lang, node, data = call["lang"], call["node"], call["data"]

    def card(title, rows):
        return {"title": pick(lang, *title),
                "rows": [[pick(lang, *k), v] for k, v in rows]}

    if node in ("billing", "balance", "pay_confirm"):
        paid = data.get("paid")
        return card(("Billing summary", "Ringkasan bil"), [
            (("Account", "Akaun"), "VF-8841-2290"),
            (("Outstanding", "Tertunggak"), "RM 0.00" if paid else f"RM {BALANCE}"),
            (("Due date", "Tarikh akhir"), pick(lang, DUE["en"], DUE["ms"])),
            (("Status", "Status"), pick(lang, "Paid" if paid else "Unpaid",
                                        "Sudah dibayar" if paid else "Belum dibayar"))])
    if data.get("receipt"):
        title, rows = data["receipt"]
        return card(title, rows)
    if node in ("appointment", "slots", "manage"):
        booked = data.get("slot")
        return card(("Appointment", "Janji temu"), [
            (("Location", "Lokasi"), "Putrajaya Service Centre"),
            (("Current booking", "Tempahan semasa"),
             pick(lang, *SLOTS[booked if booked is not None else 0]))])
    if node in ("queue", "phone", "connected"):
        return card(("Human agent", "Petugas manusia"), [
            (("Status", "Status"), pick(lang, "Connected" if node == "connected" else "Waiting",
                                        "Bersambung" if node == "connected" else "Menunggu")),
            (("Estimated wait", "Anggaran menunggu"),
             pick(lang, f"{db.get_wait_minutes()} min", f"{db.get_wait_minutes()} minit"))])
    return None


def breadcrumb(call):
    lang, node = call["lang"], call["node"]
    main = pick(lang, "Main menu", "Menu utama")
    trail = {"language": [pick(lang, "Language", "Bahasa")],
             "usertype": [pick(lang, "Caller type", "Jenis pemanggil")],
             "main": [main]}
    if node in trail:
        return trail[node]
    for department, leaves in SUBMENUS.items():
        if node == department:
            return [main, label(call, department)]
    extra = {"pay_confirm": ["billing", "pay"], "balance": ["billing", "balance"],
             "slots": ["appointment", "book"], "manage": ["appointment", "manage"]}
    if node in extra:
        return [main] + [label(call, a) for a in extra[node]]
    if node in ("queue", "phone", "connected"):
        return [main, pick(lang, "Agent", "Petugas")]
    return [main, pick(lang, "Done", "Selesai")]


class Call:
    """Loads, changes and saves one call session."""

    def __init__(self, row):
        self.state = dict(row)
        self.state["data"] = json.loads(row["data"] or "{}")
        self.said = []
        self.heard = ""

    def say(self, text):
        self.said.append(text)
        db.add_line(self.state["session_id"], "system", text)

    def go(self, node, intro=""):
        self.state["node"] = node
        self.state["fails"] = 0
        if node == "queue":
            self.state["data"]["offer_callback"] = db.get_wait_minutes() > CALLBACK_AFTER_MINUTES
            self.state["status"] = "waiting"
            self.state["department"] = "Human Agent"
        text = prompt(self.state)
        self.say(f"{intro} {text}".strip())

    def complete(self, goal, resolved=True):
        goals = self.state["data"].setdefault("completed", [])
        goals.append(goal)
        if resolved:
            self.state["resolved"] = 1

    def receipt(self, title, rows):
        self.state["data"]["receipt"] = [title, rows]

    def visit(self, action):
        department = nlu.PARENT.get(action, action)
        names = {"billing": "Billing", "support": "Support",
                 "appointment": "Appointments"}
        if department in names:
            self.state["department"] = names[department]
        path = self.state["data"].setdefault("path", [])
        path.append(action)

    # ---- actions -------------------------------------------------------
    def perform(self, action):
        state, data = self.state, self.state["data"]
        lang, sid = state["lang"], state["session_id"]
        if action != "no":
            data.pop("receipt", None)

        if action in ("english", "malay"):
            state["lang"] = "en" if action == "english" else "ms"
            if state["node"] == "language":
                self.go("usertype")
            else:
                self.go(state["node"])
        elif action in MAIN_MENU:
            state["user_type"] = action
            self.go("main")
        elif action == "agent":
            self.go("queue")
        elif action == "main":
            state["status"] = "active"
            self.go("main")
        elif action == "end":
            self.end()
        elif action in SUBMENUS:
            self.visit(action)
            self.go(action)
        elif action == "pay":
            self.visit(action)
            if data.get("paid"):
                self.go("balance")
            else:
                self.go("pay_confirm")
        elif action == "balance":
            self.visit(action)
            self.complete("balance")
            self.go("balance")
        elif action == "tech":
            self.visit(action)
            ref = db.add_record(sid, "ticket", "VF", "Internet / technical issue")
            self.receipt(("Support ticket", "Tiket sokongan"), [
                (("Ticket", "Tiket"), ref),
                (("Visit window", "Masa lawatan"), pick(lang, "Within 24 hours", "Dalam 24 jam")),
                (("Status", "Status"), pick(lang, "Open", "Dibuka"))])
            self.complete("tech")
            self.go("done", pick(lang, f"I have opened ticket {ref}. A technician will contact you within 24 hours.",
                                 f"Tiket {ref} telah dibuka. Juruteknik akan menghubungi anda dalam 24 jam."))
        elif action == "account":
            self.visit(action)
            ref = db.add_record(sid, "account", "AC", "Account or card help requested")
            self.receipt(("Account help", "Bantuan akaun"), [
                (("Reference", "Rujukan"), ref),
                (("Action", "Tindakan"), pick(lang, "Secure link sent by SMS (demo)",
                                              "Pautan selamat dihantar melalui SMS (demo)"))])
            self.complete("account")
            self.go("done", pick(lang, f"Your account request {ref} is recorded. A secure link has been sent by SMS.",
                                 f"Permintaan akaun {ref} direkodkan. Pautan selamat telah dihantar melalui SMS."))
        elif action == "book":
            self.visit(action)
            self.go("slots")
        elif action == "manage":
            self.visit(action)
            self.go("manage")
        elif action.startswith("slot"):
            index = int(action[4]) - 1
            data["slot"] = index
            ref = db.add_record(sid, "appointment", "APT", SLOTS[index][0])
            self.receipt(("Appointment confirmed", "Janji temu disahkan"), [
                (("Reference", "Rujukan"), ref),
                (("Date and time", "Tarikh dan masa"), pick(lang, *SLOTS[index])),
                (("Location", "Lokasi"), "Putrajaya Service Centre")])
            self.complete("book")
            self.go("done", pick(lang, f"Booked for {SLOTS[index][0]}. Your reference is {ref}.",
                                 f"Ditempah pada {SLOTS[index][1]}. Rujukan anda {ref}."))
        elif action == "yes" and state["node"] == "pay_confirm":
            data["paid"] = True
            ref = db.add_record(sid, "payment", "PAY", f"RM {BALANCE}")
            self.receipt(("Payment receipt (demo)", "Resit bayaran (demo)"), [
                (("Receipt", "Resit"), ref), (("Amount", "Jumlah"), f"RM {BALANCE}")])
            self.complete("pay")
            self.go("done", pick(lang, f"Payment successful. Your receipt is {ref}.",
                                 f"Bayaran berjaya. Resit anda {ref}."))
        elif action == "no" and state["node"] == "manage":
            ref = db.add_record(sid, "appointment", "APT", "Cancelled by caller")
            self.complete("manage")
            self.go("done", pick(lang, f"Your appointment is cancelled. Reference {ref}.",
                                 f"Janji temu anda dibatalkan. Rujukan {ref}."))
        elif action == "no":
            self.go("main", pick(lang, "Cancelled.", "Dibatalkan."))
        elif action == "callback":
            data["digits"] = ""
            self.go("phone")
        elif action == "wait":
            data["offer_callback"] = False
            self.say(pick(lang, "Please stay on the line. An agent will join shortly.",
                          "Sila tunggu di talian. Petugas akan menyertai sebentar lagi."))

    def end(self):
        lang = self.state["lang"]
        self.say(pick(lang, "Thank you for calling VoiceFlow. Goodbye.",
                      "Terima kasih kerana menghubungi VoiceFlow. Selamat tinggal."))
        self.state["node"] = "ended"
        if self.state["status"] != "callback":
            self.state["status"] = "completed"

    def not_understood(self):
        state, lang = self.state, self.state["lang"]
        state["fails"] += 1
        state["errors"] += 1
        state["unrecognised"] += 1
        if state["fails"] >= MAX_FAILS:
            self.go("queue", pick(lang, "Sorry, I still did not get that, so let me get a person to help.",
                                  "Maaf, saya masih tidak faham, jadi saya akan sambungkan anda kepada petugas."))
            return
        hint = " ".join(f"{o['label']}," for o in options_for(state) if o["key"] != "#")
        self.say(pick(lang, f"Sorry, I did not understand. You can say: {hint.rstrip(',')}.",
                      f"Maaf, saya tidak faham. Anda boleh sebut: {hint.rstrip(',')}."))

    def phone_entry(self, key, text):
        state, data, lang = self.state, self.state["data"], self.state["lang"]
        if key == "*":
            data["digits"] = ""
            return
        if key and key.isdigit():
            data["digits"] = (data.get("digits", "") + key)[:13]
            return
        number = re.sub(r"[^\d+]", "", text) if text else data.get("digits", "")
        if not re.fullmatch(r"(\+?60|0)\d{8,10}", number or ""):
            data["digits"] = ""
            state["errors"] += 1
            self.say(pick(lang, "That number is not valid. Please enter a Malaysian number, for example 0123456789, then press hash.",
                          "Nombor itu tidak sah. Masukkan nombor Malaysia, contohnya 0123456789, kemudian tekan pagar."))
            return
        ref = db.add_record(state["session_id"], "callback", "CB", number)
        self.receipt(("Callback registered", "Panggilan balik didaftarkan"), [
            (("Reference", "Rujukan"), ref), (("Phone", "Telefon"), number)])
        state["status"] = "callback"
        data.pop("digits", None)
        self.complete("callback", resolved=False)
        self.go("done", pick(lang, f"An agent will call you back. Your reference is {ref}.",
                             f"Petugas akan menelefon anda semula. Rujukan anda {ref}."))

    def turn(self):
        state = self.state
        db.save_call(state)
        return {
            "say": " ".join(self.said),
            "heard": self.heard,
            "path": state["data"].get("path", []),
            "lang": state["lang"],
            "node": state["node"],
            "breadcrumb": breadcrumb(state),
            "options": options_for(state),
            "card": card_for(state),
            "digits": state["data"].get("digits", "") if state["node"] == "phone" else "",
            "completed": state["data"].get("completed", []),
            "errors": state["errors"],
            "last_line": db.last_line_id(state["session_id"]),
        }


def start(session_id, lang, is_test=False):
    db.create_call(session_id, lang, is_test)
    call = Call(db.get_call(session_id))
    call.go("language")
    return call.turn()


def handle(session_id, key=None, alternatives=None, typed=""):
    row = db.get_call(session_id)
    if not row or row["node"] == "ended":
        return None
    call = Call(row)
    state = call.state
    node = state["node"]
    heard = (alternatives[0] if alternatives else typed).strip()

    # ---- keypad --------------------------------------------------------
    if key:
        db.add_line(session_id, "user", f"[key {key}]")
        if node == "phone":
            call.phone_entry(key, "")
        elif key == "*":
            call.say(prompt(state))
        else:
            chosen = next((o for o in options_for(state) if o["key"] == key), None)
            if chosen:
                call.perform(chosen["action"])
            elif key == "#" and node not in ("language", "usertype"):
                call.perform("main")
            else:
                call.not_understood()
        return call.turn()

    # ---- voice or typed ------------------------------------------------
    alternatives = alternatives or [typed]
    scores, used = nlu.understand(alternatives, db.extra_keywords())
    shown = used if scores else heard
    call.heard = shown
    if node == "phone" and not scores:
        db.add_line(session_id, "user", shown)
        call.phone_entry(None, shown)
        return call.turn()
    db.add_line(session_id, "user", shown)
    if node == "connected" and not (scores.get("end") or scores.get("main")):
        return call.turn()          # goes to the live agent, not the machine

    number = nlu.spoken_number(shown)
    options = {o["key"]: o["action"] for o in options_for(state)}
    actions = set(options.values())
    detected = nlu.detect_language(shown)

    if number is not None and number in options:
        call.perform(options[number])
    elif scores.get("repeat"):
        call.say(prompt(state))
    elif scores.get("end") and node != "language":
        call.end()
    elif node == "language" and scores.get("malay"):
        call.perform("malay")
    elif node == "language" and scores.get("english"):
        call.perform("english")
    elif node != "language" and (scores.get("english") or scores.get("malay")) \
            and len(nlu.normalize(shown).split()) <= 3:
        call.perform("english" if scores.get("english") else "malay")
    elif node == "usertype" and any(scores.get(t) for t in MAIN_MENU):
        call.perform(max(MAIN_MENU, key=lambda t: scores.get(t, 0)))
    elif node in ("pay_confirm", "manage") and scores.get("no") and not scores.get("agent"):
        call.perform("no")
    elif node == "pay_confirm" and (scores.get("yes") or scores.get("pay")):
        call.perform("yes")
    elif node == "queue" and "callback" in actions and scores.get("callback"):
        call.perform("callback")
    elif node == "queue" and scores.get("wait"):
        call.perform("wait")
    elif node == "slots" and scores.get("yes"):
        call.say(prompt(state))
    else:
        destination, tied = nlu.choose_destination(scores)
        if destination:
            # A request in the caller's own words works from anywhere
            if node == "language":
                state["lang"] = detected
            if node == destination:
                call.say(prompt(state))
            else:
                call.perform(destination)
        elif tied:
            names = pick(state["lang"], " or ", " atau ").join(label(state, t) for t in tied)
            call.say(pick(state["lang"], f"Did you mean {names}?", f"Maksud anda {names}?"))
        elif scores.get("main") and node not in ("language", "usertype"):
            call.perform("main")
        else:
            call.not_understood()
    return call.turn()


def hang_up(session_id):
    row = db.get_call(session_id)
    if not row or row["node"] == "ended":
        return
    call = Call(row)
    call.end()
    db.save_call(call.state)
