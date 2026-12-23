import re
from difflib import SequenceMatcher

# Direct bilingual phrase rules (matches even if DB keywords are incomplete)
PHRASE_RULES = [
    ('Human Operator', [
        'human', 'operator', 'real person', 'talk to someone', 'talk to a person',
        'speak to a person', 'representative', 'agent', 'staff', 'manager',
        'manusia', 'petugas', 'cakap dengan manusia', 'orang sebenar', 'wakil'
    ]),
    ('Technical Support', [
        'internet', 'wifi', 'broken', 'not working', 'cannot connect', 'no connection',
        'error', 'bug', 'crash', 'technical', 'tech support', 'support',
        'rosak', 'masalah', 'tidak boleh', 'tak boleh', 'bantuan teknikal',
        'aplikasi', 'app', 'login', 'password', 'reset'
    ]),
    ('Billing', [
        'bill', 'billing', 'pay', 'payment', 'invoice', 'charge', 'refund',
        'receipt', 'balance', 'outstanding', 'owe', 'money',
        'bil', 'bayar', 'invois', 'caj', 'bayaran', 'wang', 'baki'
    ]),
    ('Appointments', [
        'appointment', 'book', 'booking', 'schedule', 'reserve', 'slot',
        'reschedule', 'cancel appointment', 'visit', 'meeting',
        'tempahan', 'janji temu', 'temujanji', 'buat tempahan', 'tukar tarikh'
    ]),
    ('Account', [
        'account', 'profile', 'membership', 'register', 'sign up',
        'update account', 'my details', 'username', 'kyc',
        'akaun', 'profil', 'keahlian', 'daftar', 'kemaskini akaun'
    ]),
]

STOPWORDS = {
    'i', 'want', 'to', 'the', 'a', 'an', 'my', 'me', 'please',
    'can', 'you', 'help', 'with', 'for', 'need', 'have', 'is',
    'it', 'on', 'in', 'of', 'and', 'or', 'about', 'some', 'would',
    'like', 'hi', 'hello',
    'saya', 'nak', 'mahu', 'ingin', 'untuk', 'yang', 'dan',
    'tolong', 'boleh', 'ada', 'dengan', 'ini', 'itu', 'di', 'ke',
    'hendak', 'perlu', 'bantuan', 'masalah', 'nama'
}


def normalize(text):
    text = (text or '').lower().strip()
    text = re.sub(r'[^\w\s]', ' ', text)
    return re.sub(r'\s+', ' ', text)


def fuzzy(a, b, threshold=0.72):
    if a == b:
        return True
    if len(a) < 3 or len(b) < 3:
        return False
    return SequenceMatcher(None, a, b).ratio() >= threshold


def detect_language(text):
    malay = {
        'saya', 'nak', 'mahu', 'ingin', 'bil', 'bayar', 'rosak',
        'masalah', 'bantuan', 'tempahan', 'janji', 'temu', 'akaun',
        'profil', 'manusia', 'petugas', 'boleh', 'tolong', 'perlu',
        'cakap', 'buat', 'kemaskini'
    }
    tokens = normalize(text).split()
    return 'ms' if any(t in malay for t in tokens) else 'en'


def _phrase_score(text, phrases):
    score = 0
    for p in phrases:
        p = p.lower().strip()
        if not p:
            continue
        if p in text:
            score += 6 if ' ' in p else 4
    return score


def _token_score(text, keywords):
    tokens = [t for t in text.split() if t not in STOPWORDS]
    score = 0
    for kw in keywords:
        kw = kw.strip().lower()
        if not kw:
            continue
        if kw in text:
            score += 3
        for token in tokens:
            if fuzzy(token, kw, 0.78):
                score += 2
                break
    return score


def match_department(user_text, menus):
    """
    Returns (department, response_message, detected_language)
    """
    if not user_text:
        return None, None, 'en'

    lang = detect_language(user_text)
    text = normalize(user_text)
    scores = {}

    # 1) Built-in bilingual phrases
    for dept, phrases in PHRASE_RULES:
        scores[dept] = scores.get(dept, 0) + _phrase_score(text, phrases)

    # 2) Database keywords
    if menus:
        for menu in menus:
            dept = menu.get('department') or ''
            kw_raw = menu.get('keywords') or ''
            kws = [k.strip() for k in kw_raw.split(',') if k.strip()]
            if dept:
                scores[dept] = scores.get(dept, 0) + _token_score(text, kws)

    # Pick highest score
    best_dept, best_score = None, 0
    for dept, sc in scores.items():
        if sc > best_score:
            best_score, best_dept = sc, dept

    if best_dept and best_score >= 3:
        db_msg = None
        for menu in (menus or []):
            if menu.get('department') == best_dept:
                db_msg = menu.get('response_message')
                break
        return best_dept, db_msg, lang

    return None, None, lang