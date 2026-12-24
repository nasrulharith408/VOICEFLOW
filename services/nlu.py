"""Bilingual (English / Bahasa Melayu) intent recognition for VoiceFlow.

Rule based on purpose: it runs offline, answers in milliseconds (NFR2) and
every decision can be explained during evaluation.

Matching is on whole words only, so "app" never matches inside "appointment".
"""
import re
from difflib import SequenceMatcher

PHRASES = {
    "agent": """agent, human, operator, representative, real person, live person,
        staff, officer, customer service, talk to someone, talk to a person,
        speak to someone, speak to a person, ejen, petugas, pegawai, manusia,
        orang sebenar, wakil, khidmat pelanggan, cakap dengan orang""",
    "billing": """billing, bill, bills, payment, payments, invoice, charge, charges,
        refund, receipt, money, bil, bayaran, invois, caj, resit, wang""",
    "pay": """pay, pay bill, pay my bill, make payment, make a payment, settle,
        bayar, nak bayar, bayar bil, buat bayaran, jelaskan bayaran""",
    "balance": """balance, check balance, outstanding, how much, amount due,
        due date, owe, baki, semak baki, tunggakan, tertunggak, berapa bil,
        berapa hutang, berapa perlu bayar""",
    "support": """support, technical support, technical, tech support, help desk,
        sokongan, sokongan teknikal, bantuan teknikal, teknikal""",
    "tech": """internet, wifi, wi fi, router, modem, network, line, broken,
        not working, no connection, cannot connect, slow, down, error, crash,
        rosak, lembap, perlahan, terputus, tiada talian, takde internet,
        tak ada internet, tidak boleh sambung, tak boleh connect, talian""",
    "account": """account, password, login, log in, sign in, username, profile,
        locked, reset password, forgot password, lost card, card lost,
        stolen card, block card, block my card, lost my card, card is lost,
        my card is missing, card was stolen, kad saya hilang, kad saya dicuri, akaun, kata laluan,
        lupa kata laluan, log masuk, profil, kad hilang, hilang kad,
        kad dicuri, sekat kad""",
    "appointment": """appointment, appointments, janji temu, temu janji,
        temujanji, tempahan, see a doctor, jumpa doktor""",
    "book": """book, book appointment, book an appointment, make an appointment,
        new appointment, reserve, schedule a visit, tempah, buat janji temu,
        buat temujanji, buat tempahan, nak jumpa doktor""",
    "manage": """reschedule, change appointment, change my appointment,
        cancel appointment, cancel my appointment, check appointment,
        check my appointment, my appointment, tukar tarikh, tukar janji temu,
        batal janji temu, batalkan temujanji, semak janji temu, ubah temujanji""",
    "yes": """yes, yeah, yep, confirm, correct, ok, okay, sure, proceed,
        ya, betul, sahkan, boleh, teruskan, setuju""",
    "no": """no, nope, cancel, stop, tidak, tak, tak nak, batal, jangan""",
    "repeat": """repeat, say again, say that again, pardon, come again, ulang,
        sebut semula, cakap semula, ulang semula""",
    "main": """main menu, go back, back, start over, menu utama, kembali,
        patah balik, balik menu""",
    "end": """goodbye, bye, end call, hang up, that is all, thats all,
        tamatkan panggilan, tamat panggilan, selesai, sekian""",
    "wait": """wait, keep waiting, stay on the line, i will wait, tunggu,
        saya tunggu""",
    "callback": """callback, call back, call me back, call me later,
        panggilan balik, telefon semula, call saya""",
    "english": """english, bahasa inggeris, inggeris""",
    "malay": """malay, bahasa, bahasa melayu, bahasa malaysia, melayu""",
    "citizen": """citizen, public, warganegara, orang awam, rakyat""",
    "customer": """customer, pelanggan""",
    "patient": """patient, pesakit""",
    "business": """business, company, perniagaan, syarikat, peniaga""",
}
PHRASES = {
    intent: [" ".join(p.split()) for p in raw.split(",") if p.strip()]
    for intent, raw in PHRASES.items()
}

# leaf action -> department it belongs to
PARENT = {"pay": "billing", "balance": "billing", "tech": "support",
          "account": "support", "book": "appointment", "manage": "appointment"}

# Words that are only meaningful when they are the (almost) whole answer
SHORT_ONLY = {"yes", "no", "wait", "main"}

NUMBERS = {
    "0": "0", "zero": "0", "sifar": "0", "kosong": "0",
    "1": "1", "one": "1", "satu": "1", "first": "1", "pertama": "1",
    "2": "2", "two": "2", "dua": "2", "second": "2", "kedua": "2",
    "3": "3", "three": "3", "tiga": "3", "third": "3", "ketiga": "3",
    "4": "4", "four": "4", "empat": "4", "fourth": "4", "keempat": "4",
}
NUMBER_FILLERS = {"number", "option", "press", "nombor", "pilihan", "tekan",
                  "the", "yang", "please", "one"}

MALAY_WORDS = set("""saya nak mahu ingin bil bayar rosak tempahan janji temu akaun
    profil manusia petugas boleh tolong perlu cakap buat tukar tarikh baki semak
    lupa kata laluan kad hilang talian perlahan takde tak tidak ya betul ulang
    kembali utama berapa jumpa doktor pegawai ejen warganegara pelanggan pesakit
    perniagaan melayu batal""".split())

NEGATION = re.compile(
    r"\b(?:not|dont want|do not want|bukan|tak nak|tidak mahu|taknak)\s+"
    r"(?:to |the |a |an |my |about |for )?(?!working|connecting)(\w+)")


def normalize(text):
    text = (text or "").lower().replace("'", "").replace("’", "")
    text = re.sub(r"[^\w\s]", " ", text)
    return " ".join(text.split())


def detect_language(text):
    return "ms" if set(normalize(text).split()) & MALAY_WORDS else "en"


def spoken_number(text):
    """'two', 'option dua', 'number 3' -> key. Returns None for sentences."""
    tokens = normalize(text).split()
    if not tokens or len(tokens) > 3:
        return None
    if len(tokens) == 1:
        return NUMBERS.get(tokens[0])
    if tokens[0] in NUMBER_FILLERS:
        return NUMBERS.get(tokens[-1])
    return None


def _similar(a, b):
    return SequenceMatcher(None, a, b).ratio()


def score_intents(text, extra=None):
    """Return {intent: score} for one utterance."""
    clean = NEGATION.sub(" ", normalize(text))
    tokens = clean.split()
    padded = f" {clean} "
    scores = {}
    for intent, phrases in PHRASES.items():
        if intent in SHORT_ONLY and len(tokens) > 4:
            continue
        total, used = 0.0, set()
        every = phrases + [normalize(k) for k in (extra or {}).get(intent, [])]
        # longest first so "pay my bill" is counted once, as one strong phrase
        for phrase in sorted(set(every), key=len, reverse=True):
            words = phrase.split()
            if not words or f" {phrase} " not in padded:
                continue
            if set(words) <= used:
                continue
            used.update(words)
            total += 2 + 2 * len(words)
        # tolerate speech-to-text slips and typos: "biling", "apointment"
        for token in tokens:
            if token in used or len(token) < 5:
                continue
            for phrase in every:
                if " " not in phrase and len(phrase) >= 5 and _similar(token, phrase) >= 0.82:
                    total += 3
                    used.add(token)
                    break
        if total:
            scores[intent] = total
    return scores


def understand(alternatives, extra=None):
    """Pick the most meaningful of the speech recogniser's alternatives.

    Returns (scores, text_that_was_used).
    """
    best_scores, best_text, best_value = {}, alternatives[0], -1.0
    for index, text in enumerate(alternatives[:5]):
        scores = score_intents(text, extra)
        value = max(scores.values(), default=0) - index * 0.5
        if scores and value > best_value:
            best_scores, best_text, best_value = scores, text, value
    return best_scores, best_text


def choose_destination(scores):
    """Turn scores into one destination.

    Returns (intent, ambiguous_departments). intent is a leaf ("pay"), a
    department ("billing"), "agent" or None.
    """
    if scores.get("agent"):          # FR5: asking for a human always wins
        return "agent", []
    totals, leaves = {}, {}
    for intent, value in scores.items():
        department = PARENT.get(intent, intent)
        if department not in ("billing", "support", "appointment"):
            continue
        if intent in PARENT:
            leaves.setdefault(department, {})[intent] = value
        totals[department] = totals.get(department, 0) + value
    if not totals:
        return None, []
    top = max(totals.values())
    winners = [d for d, v in totals.items() if v == top]
    if len(winners) > 1:
        return None, winners
    department = winners[0]
    children = leaves.get(department, {})
    if children:
        best = max(children.values())
        names = [k for k, v in children.items() if v == best]
        if len(names) == 1:
            return names[0], []
    return department, []
