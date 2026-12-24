/* Small helpers shared by every page. */
async function api(url, data) {
    const options = data === undefined ? {} : {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-VoiceFlow': '1' },
        body: JSON.stringify(data)
    };
    const response = await fetch(url, options);
    const result = await response.json().catch(() => ({}));
    if (!response.ok) {
        const error = new Error(result.error || 'Request failed');
        error.status = response.status;
        throw error;
    }
    return result;
}

const $ = (id) => document.getElementById(id);

function esc(value) {
    return String(value ?? '').replace(/[&<>"']/g, (c) => (
        { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

function addLine(box, who, text, label) {
    box.querySelector('.placeholder')?.remove();
    const div = document.createElement('div');
    div.className = 'msg ' + who;
    div.innerHTML = `<b>${esc(label)}</b> ${esc(text)}`;
    box.appendChild(div);
    box.scrollTop = box.scrollHeight;
}

function setupRating() {
    const stars = $('stars');
    if (!stars) return () => {};
    let rating = 0;
    const paint = () => stars.querySelectorAll('button').forEach(
        (b) => b.classList.toggle('on', Number(b.dataset.rating) <= rating));
    stars.addEventListener('click', (event) => {
        const button = event.target.closest('button');
        if (button) { rating = Number(button.dataset.rating); paint(); }
    });
    $('rateSubmit').addEventListener('click', async () => {
        try {
            await api('/api/call/feedback', { rating, comment: $('comment').value });
            $('rateMsg').textContent = 'Thank you. Your rating is saved.';
        } catch (error) { $('rateMsg').textContent = error.message; }
    });
    return () => { rating = 0; paint(); $('comment').value = ''; $('rateMsg').textContent = ''; };
}

/* Keypad with real telephone (DTMF) tones. */
let audioContext = null;
const TONES = { 1: [697, 1209], 2: [697, 1336], 3: [697, 1477], 4: [770, 1209], 5: [770, 1336], 6: [770, 1477],
    7: [852, 1209], 8: [852, 1336], 9: [852, 1477], '*': [941, 1209], 0: [941, 1336], '#': [941, 1477] };

function tone(key) {
    try {
        audioContext = audioContext || new (window.AudioContext || window.webkitAudioContext)();
        audioContext.resume();
        const gain = audioContext.createGain();
        gain.gain.value = 0.06;
        gain.connect(audioContext.destination);
        TONES[key].forEach((frequency) => {
            const osc = audioContext.createOscillator();
            osc.frequency.value = frequency;
            osc.connect(gain);
            osc.start();
            osc.stop(audioContext.currentTime + 0.12);
        });
    } catch (e) { /* sound is optional */ }
}

function buildKeypad(element, onKey) {
    const letters = { 2: 'ABC', 3: 'DEF', 4: 'GHI', 5: 'JKL', 6: 'MNO', 7: 'PQRS', 8: 'TUV', 9: 'WXYZ', 0: 'AGENT' };
    ['1', '2', '3', '4', '5', '6', '7', '8', '9', '*', '0', '#'].forEach((key) => {
        const button = document.createElement('button');
        button.type = 'button';
        button.dataset.key = key;
        button.innerHTML = `${key}<small>${letters[key] || ''}</small>`;
        button.addEventListener('click', () => { tone(key); onKey(key); });
        element.appendChild(button);
    });
    document.addEventListener('keydown', (event) => {
        if (event.target.matches('input, textarea, select') || event.ctrlKey || event.metaKey || event.altKey) return;
        if (event.key in TONES) { tone(event.key); onKey(event.key); }
    });
}

function startClock(element) {
    const began = Date.now();
    element.textContent = '00:00';
    return setInterval(() => {
        const s = Math.floor((Date.now() - began) / 1000);
        element.textContent = `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
    }, 500);
}

/* Evaluation task passed in the address, e.g. ?task=tech&p=P01 */
const TASK_TEXT = {
    balance: 'Find out your outstanding bill balance.',
    tech: 'Report that your broadband internet is broken.',
    book: 'Book a new appointment.',
    account: 'Report a lost card.'
};

function studyFromUrl() {
    const params = new URLSearchParams(location.search);
    const task = params.get('task'), participant = params.get('p');
    return TASK_TEXT[task] && participant ? { task, participant } : null;
}
