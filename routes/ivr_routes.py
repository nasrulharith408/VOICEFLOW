from flask import Blueprint, request, jsonify, session
import base64
import json
import os
import sys

from vosk import Model, KaldiRecognizer
from models.db import execute_query
from services.nlu import match_department

ivr_bp = Blueprint('ivr', __name__, url_prefix='/api')


def _model_path():
    base = getattr(sys, '_MEIPASS', os.path.dirname(os.path.dirname(__file__)))
    return os.path.join(base, 'models', 'vosk-model-en')


def _get_menus():
    try:
        return execute_query(
            "SELECT department, keywords, response_message "
            "FROM menu_options WHERE active = TRUE", fetch=True
        ) or []
    except Exception:
        return []


def _short_route_message(dept, lang):
    if lang == 'ms':
        return {
            'Billing': 'Menyambung ke jabatan Bil.',
            'Technical Support': 'Menyambung ke Sokongan Teknikal.',
            'Appointments': 'Menyambung ke Tempahan Janji Temu.',
            'Account': 'Menyambung ke jabatan Akaun.',
            'Human Operator': 'Menyambung kepada Petugas Manusia.'
        }.get(dept, 'Menyambung sekarang.')
    return {
        'Billing': 'Connecting you to Billing.',
        'Technical Support': 'Connecting you to Technical Support.',
        'Appointments': 'Connecting you to Appointments.',
        'Account': 'Connecting you to Account.',
        'Human Operator': 'Connecting you to a human operator.'
    }.get(dept, 'Connecting now.')


@ivr_bp.route('/start_call', methods=['POST'])
def start_call():
    data = request.get_json(silent=True) or {}
    lang = data.get('language', 'en')
    user_type = data.get('user_type', 'citizen')
    if user_type not in ('citizen', 'customer', 'patient', 'business'):
        user_type = 'citizen'
    session_id = session.get('call_session_id')

    if not session_id:
        return jsonify({'error': 'No session'}), 400

    try:
        existing = execute_query(
            "SELECT 1 FROM call_sessions WHERE session_id = %s",
            (session_id,), fetch=True
        )
        if not existing:
            execute_query(
                "INSERT INTO call_sessions (session_id, user_type) "
                "VALUES (%s, %s)", (session_id, user_type)
            )
        else:
            execute_query(
                "UPDATE call_sessions SET status='active', resolved=FALSE, "
                "department_routed=NULL, end_time=NULL, fallback_count=0, user_type=%s "
                "WHERE session_id=%s", (user_type, session_id)
            )

        # Personalized greeting based on user type (Thesis Scope iii)
        if lang == 'ms':
            type_map = {
                'citizen': 'warganegara',
                'customer': 'pelanggan',
                'patient': 'pesakit',
                'business': 'perniagaan'
            }
            greeting = f"Selamat datang ke VoiceFlow. Sebagai {type_map.get(user_type, 'pengguna')}, apa yang boleh saya bantu hari ini?"
        else:
            greeting = f"Welcome to VoiceFlow. As a {user_type}, how can I help you today?"

        execute_query(
            "INSERT INTO call_transcripts (session_id, speaker, message) "
            "VALUES (%s, 'system', %s)", (session_id, greeting)
        )
        return jsonify({'message': greeting, 'language': lang})
    except Exception as e:
        return jsonify({'error': 'Database error', 'detail': str(e)}), 500


@ivr_bp.route('/transcribe', methods=['POST'])
def transcribe():
    data = request.get_json(silent=True) or {}
    encoded = data.get('pcm')
    sample_rate = int(data.get('sample_rate', 16000))

    if not encoded:
        return jsonify({'error': 'Missing audio'}), 400

    model_path = _model_path()
    if not os.path.isdir(model_path):
        return jsonify({'error': 'Offline speech model is missing'}), 503

    try:
        pcm = base64.b64decode(encoded)
        model = Model(model_path)
        recognizer = KaldiRecognizer(model, sample_rate)
        recognizer.AcceptWaveform(pcm)
        result = json.loads(recognizer.FinalResult())
        return jsonify({'text': (result.get('text') or '').strip()})
    except Exception as e:
        return jsonify({'error': 'Speech recognition failed', 'detail': str(e)}), 500


@ivr_bp.route('/process_speech', methods=['POST'])
def process_speech():
    data = request.get_json(silent=True) or {}
    user_text = (data.get('text') or '').strip()
    ui_lang = data.get('language', 'en')
    session_id = session.get('call_session_id')

    if not user_text or not session_id:
        return jsonify({'error': 'Missing data'}), 400
    if len(user_text) > 500:
        user_text = user_text[:500]

    try:
        execute_query(
            "INSERT INTO call_transcripts (session_id, speaker, message) "
            "VALUES (%s, 'user', %s)", (session_id, user_text)
        )

        menus = _get_menus()
        department, _db_msg, detected_lang = match_department(user_text, menus)
        reply_lang = ui_lang if ui_lang in ('en', 'ms') else detected_lang

        if not department:
            fallback_count = execute_query(
                "SELECT fallback_count FROM call_sessions WHERE session_id=%s",
                (session_id,), fetch=True
            )[0]['fallback_count'] or 0
            fallback_count += 1
            execute_query(
                "UPDATE call_sessions SET fallback_count=%s WHERE session_id=%s",
                (fallback_count, session_id)
            )
            if fallback_count >= 2:
                department = 'Human Operator'
                _db_msg = None

        if department:
            status = 'transferred' if department == 'Human Operator' else 'active'
            execute_query(
                "UPDATE call_sessions SET department_routed=%s, status=%s "
                "WHERE session_id=%s", (department, status, session_id)
            )

            spoken = _short_route_message(department, reply_lang)

            execute_query(
                "INSERT INTO call_transcripts (session_id, speaker, message) "
                "VALUES (%s, 'system', %s)", (session_id, spoken)
            )
            return jsonify({
                'matched': True,
                'department': department,
                'message': spoken,
                'language': reply_lang,
                'action': 'transfer' if department == 'Human Operator' else 'route',
                'redirect_url': f"/department/{department.replace(' ', '%20')}?lang={reply_lang}"
            })

        fallback = (
            "Maaf, saya tidak dapat mendengar dengan jelas. Boleh anda sebut semula?"
            if reply_lang == 'ms'
            else "Sorry, I didn't hear that clearly. Could you please say that again?"
        )

        execute_query(
            "INSERT INTO call_transcripts (session_id, speaker, message) "
            "VALUES (%s, 'system', %s)", (session_id, fallback)
        )
        return jsonify({'matched': False, 'message': fallback, 'action': 'retry'})
    except Exception as e:
        return jsonify({'error': 'Server error', 'detail': str(e)}), 500


@ivr_bp.route('/end_call', methods=['POST'])
def end_call():
    session_id = session.get('call_session_id')
    if session_id:
        try:
            execute_query(
                "UPDATE call_sessions SET end_time=NOW(), status='completed' "
                "WHERE session_id=%s", (session_id,)
            )
        except Exception:
            pass
    return jsonify({'success': True})


@ivr_bp.route('/feedback', methods=['POST'])
def submit_feedback():
    data = request.get_json(silent=True) or {}
    session_id = session.get('call_session_id')
    rating = data.get('rating')
    comment = (data.get('comment') or '').strip()[:1000]

    if not session_id or not rating:
        return jsonify({'error': 'Missing data'}), 400
    try:
        rating_int = int(rating)
        if not 1 <= rating_int <= 5:
            raise ValueError
    except (ValueError, TypeError):
        return jsonify({'error': 'Invalid rating'}), 400

    try:
        execute_query(
            "INSERT INTO user_feedback (session_id, rating, comment) "
            "VALUES (%s, %s, %s)", (session_id, rating_int, comment)
        )
        execute_query(
            "UPDATE call_sessions SET resolved=TRUE WHERE session_id=%s",
            (session_id,)
        )
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'error': 'Server error', 'detail': str(e)}), 500


@ivr_bp.route('/callback', methods=['POST'])
def request_callback():
    data = request.get_json(silent=True) or {}
    session_id = session.get('call_session_id')
    phone_number = (data.get('phone_number') or '').strip()[:30]

    if not session_id:
        return jsonify({'error': 'No active session'}), 400
    if not phone_number:
        return jsonify({'error': 'Phone number is required'}), 400

    try:
        execute_query(
            "INSERT INTO callback_requests (session_id, phone_number) "
            "VALUES (%s, %s)", (session_id, phone_number)
        )
        execute_query(
            "UPDATE call_sessions SET status='callback_requested', "
            "department_routed='Human Operator' WHERE session_id=%s",
            (session_id,)
        )
        return jsonify({
            'success': True,
            'message': 'Callback registered. A human operator will contact you.'
        })
    except Exception as e:
        return jsonify({'error': 'Server error', 'detail': str(e)}), 500