let isCallActive = false;
let recognition = null;
let currentLang = 'en';
let humanVoice = null;
let selectedUserType = 'citizen';

const statusEl = document.getElementById('status');
const startBtn = document.getElementById('startBtn');
const micBtn = document.getElementById('micBtn');
const endBtn = document.getElementById('endBtn');
const chat = document.getElementById('chat');
const quick = document.getElementById('quick');
const quickChips = document.getElementById('quickChips');
const quickTitle = document.getElementById('quickTitle');
const textFallback = document.getElementById('textFallback');
const typedInput = document.getElementById('typedInput');
const subtitle = document.getElementById('subtitle');
const btnEN = document.getElementById('btnEN');
const btnBM = document.getElementById('btnBM');
const listeningBanner = document.getElementById('listeningBanner');
const listeningText = document.getElementById('listeningText');

function loadHumanVoice() {
    if (!('speechSynthesis' in window)) return;
    const voices = speechSynthesis.getVoices();
    if (!voices.length) return;

    const targetLang = currentLang === 'ms' ? 'ms' : 'en';
    const prioritized = voices.filter(v => v.lang.toLowerCase().startsWith(targetLang));
    humanVoice =
        prioritized.find(v => /natural|neural|google|online/i.test(v.name)) ||
        prioritized.find(v => /female|male|samantha|david|aisyah|farid/i.test(v.name)) ||
        prioritized[0] ||
        voices[0];
}
if ('speechSynthesis' in window) {
    speechSynthesis.onvoiceschanged = loadHumanVoice;
    loadHumanVoice();
}

function setLanguage(lang) {
    currentLang = lang;
    if (btnEN) btnEN.classList.toggle('active', lang === 'en');
    if (btnBM) btnBM.classList.toggle('active', lang === 'ms');

    if (subtitle) {
        subtitle.textContent = lang === 'ms'
            ? 'Perkhidmatan Suara Pintar — Bercakap terus tanpa menu rumit'
            : 'Smart Voice Service — Speak naturally, no complex menus';
    }
    if (statusEl && !isCallActive) {
        statusEl.innerHTML = lang === 'ms'
            ? 'Klik <strong>Mulakan Panggilan</strong> untuk mula'
            : 'Click <strong>Start Call</strong> to begin';
    }
    if (startBtn && startBtn.style.display !== 'none') {
        startBtn.textContent = lang === 'ms' ? '📞 Mulakan Panggilan' : '📞 Start Call';
    }
    if (micBtn) micBtn.textContent = lang === 'ms' ? '🎤 Bercakap' : '🎤 Speak';
    if (endBtn) endBtn.textContent = lang === 'ms' ? '❌ Tamat Panggilan' : '❌ End Call';

    if (typedInput) {
        typedInput.placeholder = lang === 'ms'
            ? 'Taip keperluan anda dan tekan Enter…'
            : 'Type what you need and press Enter…';
    }
    if (quickTitle) {
        quickTitle.textContent = lang === 'ms' ? '💡 Pilihan pantas:' : '💡 Quick options:';
    }
    const userTypeTitle = document.getElementById('userTypeTitle');
    if (userTypeTitle) {
        userTypeTitle.innerHTML = lang === 'ms'
            ? '<strong>Siapa yang anda ingin bantu?</strong>'
            : '<strong>Who are you calling for?</strong>';
    }
    document.querySelectorAll('.user-type').forEach((button) => {
        const labels = {
            en: { citizen: '👥 Citizen', customer: '🛒 Customer', patient: '🏥 Patient', business: '🏢 Business' },
            ms: { citizen: '👥 Warganegara', customer: '🛒 Pelanggan', patient: '🏥 Pesakit', business: '🏢 Perniagaan' }
        };
        button.textContent = labels[lang][button.dataset.type];
    });
    if (quickChips) {
        const chips = lang === 'ms' ? [
            ['Saya nak bayar bil', '💳 Bayar bil'],
            ['Internet saya rosak', '🔧 Internet rosak'],
            ['Buat tempahan janji temu', '📅 Tempahan'],
            ['Cakap dengan manusia', '🧑‍💼 Petugas manusia']
        ] : [
            ['I want to pay my bill', '💳 Pay my bill'],
            ['My internet is broken', '🔧 Internet broken'],
            ['Book an appointment', '📅 Book appointment'],
            ['Talk to a human', '🧑‍💼 Human operator']
        ];
        quickChips.innerHTML = chips.map(
            ([text, label]) => `<button onclick="quickSpeak('${text}')">${label}</button>`
        ).join('');
    }
    if (recognition) {
        recognition.lang = lang === 'ms' ? 'ms-MY' : 'en-US';
    }
    loadHumanVoice();
}

function escapeHtml(s) {
    return s.replace(/[&<>"']/g, c => ({
        '&': '&amp;', '<': '&lt;', '>': '&gt;',
        '"': '&quot;', "'": '&#39;'
    }[c]));
}

function addMessage(speaker, text) {
    if (chat.querySelector('.placeholder')) chat.innerHTML = '';
    const div = document.createElement('div');
    div.className = 'msg ' + speaker;
    const label = speaker === 'user'
        ? (currentLang === 'ms' ? '👤 Pelanggan' : '👤 Caller')
        : '🎧 VoiceFlow';
    div.innerHTML = `<strong>${label}:</strong> ${escapeHtml(text)}`;
    chat.appendChild(div);
    chat.scrollTop = chat.scrollHeight;
}

function showLoadingBubble() {
    if (chat.querySelector('.placeholder')) chat.innerHTML = '';
    const div = document.createElement('div');
    div.className = 'loading-msg';
    div.id = 'loadingBubble';
    div.innerHTML = `
        <span>${currentLang === 'ms' ? 'Memproses permintaan' : 'Processing request'}</span>
        <span class="typing-dots"><span></span><span></span><span></span></span>
    `;
    chat.appendChild(div);
    chat.scrollTop = chat.scrollHeight;
}

function removeLoadingBubble() {
    const el = document.getElementById('loadingBubble');
    if (el) el.remove();
}

function speak(text) {
    return new Promise((resolve) => {
        addMessage('system', text);
        if (!('speechSynthesis' in window)) return resolve();
        speechSynthesis.cancel();
        const utter = new SpeechSynthesisUtterance(text);
        if (humanVoice) utter.voice = humanVoice;
        utter.lang = currentLang === 'ms' ? 'ms-MY' : 'en-US';
        utter.rate = 0.94;
        utter.pitch = 1.02;
        utter.volume = 1.0;
        utter.onend = resolve;
        utter.onerror = resolve;
        speechSynthesis.speak(utter);
    });
}

function showListening(show) {
    if (!listeningBanner) return;
    listeningBanner.style.display = show ? 'flex' : 'none';
    if (listeningText) {
        listeningText.textContent = currentLang === 'ms'
            ? '🎧 Mendengar… sila bercakap sekarang'
            : '🎧 Listening… please speak now';
    }
    if (micBtn) micBtn.classList.toggle('listening', show);
}

async function sendToBackend(text) {
    addMessage('user', text);
    showListening(false);
    micBtn.disabled = true;
    showLoadingBubble();

    try {
        const res = await fetch('/api/process_speech', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ text, language: currentLang })
        });
        if (!res.ok) throw new Error('Bad response');
        const data = await res.json();
        removeLoadingBubble();

        await speak(data.message);

        if (data.matched && data.redirect_url) {
            statusEl.textContent = currentLang === 'ms'
                ? '✅ Membuka halaman jabatan…'
                : '✅ Opening department portal…';
            setTimeout(() => {
                window.location.href = data.redirect_url;
            }, 1100);
        } else {
            statusEl.textContent = currentLang === 'ms'
                ? '🎤 Sila cuba lagi — klik Bercakap atau pilih pantas.'
                : '🎤 Please try again — click Speak or choose a quick option.';
            micBtn.disabled = false;
        }
    } catch (err) {
        removeLoadingBubble();
        statusEl.textContent = currentLang === 'ms'
            ? '⚠️ Ralat sambungan. Sila cuba lagi.'
            : '⚠️ Connection error. Please try again.';
        micBtn.disabled = false;
    }
}

function quickSpeak(text) {
    if (!isCallActive) return;
    sendToBackend(text);
}

if (typedInput) {
    typedInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && typedInput.value.trim()) {
            sendToBackend(typedInput.value.trim());
            typedInput.value = '';
        }
    });
}

startBtn.addEventListener('click', async () => {
    isCallActive = true;
    startBtn.style.display = 'none';
    const userTypePanel = document.getElementById('userTypePanel');
    if (userTypePanel) userTypePanel.style.display = 'none';
    micBtn.disabled = false;
    endBtn.disabled = false;
    quick.style.display = 'block';
    if (textFallback) textFallback.style.display = 'block';
    statusEl.textContent = currentLang === 'ms' ? '📡 Menyambung…' : '📡 Connecting…';
    showLoadingBubble();

    try {
        const res = await fetch('/api/start_call', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ language: currentLang, user_type: selectedUserType })
        });
        const data = await res.json();
        removeLoadingBubble();
        await speak(data.message);
        statusEl.textContent = currentLang === 'ms'
            ? '✅ Sedia — klik Bercakap atau pilih pilihan pantas.'
            : '✅ Ready — click Speak or use a quick option.';
    } catch (err) {
        removeLoadingBubble();
        statusEl.textContent = currentLang === 'ms'
            ? '❌ Gagal menyambung ke pelayan.'
            : '❌ Failed to connect to server.';
    }
});

const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
if (SpeechRecognition) {
    recognition = new SpeechRecognition();
    recognition.lang = 'en-US';
    recognition.interimResults = false;

    recognition.onstart = () => {
        showListening(true);
        statusEl.textContent = currentLang === 'ms'
            ? '🎧 Sedang mendengar…'
            : '🎧 Listening…';
    };
    recognition.onresult = (event) => {
        const text = event.results[0][0].transcript;
        sendToBackend(text);
    };
    recognition.onerror = () => {
        showListening(false);
        statusEl.textContent = currentLang === 'ms'
            ? '⏳ Sedang menyemak… sila cuba bercakap semula.'
            : '⏳ Checking… please try speaking again.';
        micBtn.disabled = false;
    };
    recognition.onend = () => {
        showListening(false);
    };

    micBtn.addEventListener('click', () => {
        if (!isCallActive) return;
        recognition.lang = currentLang === 'ms' ? 'ms-MY' : 'en-US';
        try { recognition.start(); } catch (e) {}
    });
} else {
    micBtn.textContent = currentLang === 'ms'
        ? '🎤 Mic tidak disokong — taip di bawah'
        : '🎤 Mic not supported — type below';
}

async function endCall() {
    isCallActive = false;
    showListening(false);
    removeLoadingBubble();
    micBtn.disabled = true;
    endBtn.disabled = true;
    statusEl.textContent = currentLang === 'ms'
        ? '📴 Panggilan tamat — ke halaman maklum balas…'
        : '📴 Call ended — redirecting to feedback…';
    try { await fetch('/api/end_call', { method: 'POST' }); } catch (e) {}
    setTimeout(() => window.location.href = '/feedback', 900);
}

endBtn.addEventListener('click', endCall);
document.querySelectorAll('.user-type').forEach((button) => {
    button.addEventListener('click', () => {
        selectedUserType = button.dataset.type;
        document.querySelectorAll('.user-type').forEach((item) => {
            item.classList.toggle('active', item === button);
        });
    });
});
setLanguage('en');