let isCallActive = false;
let currentLang = 'en';
let callSeconds = 0;
let callTimer = null;
let captureStream = null;
let captureContext = null;
let captureProcessor = null;
let captureSource = null;
let pcmChunks = [];
let captureTimer = null;
let recording = false;
let lastFallbackCount = 0;

const startBtn = document.getElementById('startBtn');
const endBtn = document.getElementById('endBtn');
const micBtn = document.getElementById('micBtn');
const sendBtn = document.getElementById('sendBtn');
const humanBtn = document.getElementById('humanBtn');
const callbackBtn = document.getElementById('callbackBtn');
const typedInput = document.getElementById('typedInput');
const chat = document.getElementById('chat');
const statusEl = document.getElementById('status');
const listeningBanner = document.getElementById('listeningBanner');
const listeningText = document.getElementById('listeningText');
const callDuration = document.getElementById('callDuration');
const callStatusTitle = document.getElementById('callStatusTitle');
const callStatusMeta = document.getElementById('callStatusMeta');
const stateDot = document.getElementById('stateDot');
const callLanguage = document.getElementById('callLanguage');
const quickActions = document.querySelectorAll('.quick-action');

function escapeHtml(value) {
    return String(value).replace(/[&<>"']/g, character => ({
        '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
    }[character]));
}

function addMessage(speaker, text) {
    const placeholder = chat.querySelector('.welcome-card');
    if (placeholder) placeholder.remove();
    const row = document.createElement('div');
    row.className = `message-row ${speaker}`;
    const label = speaker === 'user'
        ? (currentLang === 'ms' ? 'Anda' : 'You')
        : speaker === 'operator'
            ? (currentLang === 'ms' ? 'Petugas' : 'Operator')
            : 'VoiceFlow';

    const avatar = speaker === 'assistant'
        ? '<div class="assistant-avatar">V</div>'
        : speaker === 'operator'
            ? '<div class="operator-avatar">S</div>'
            : '';
    row.innerHTML = `${avatar}<div><div class="bubble">${escapeHtml(text)}</div><div class="message-meta">${label}</div></div>`;
    chat.appendChild(row);
    chat.scrollTop = chat.scrollHeight;
}

function showTyping(show, speaker = 'assistant') {
    document.getElementById('typingIndicator')?.remove();
    if (!show) return;
    const row = document.createElement('div');
    row.id = 'typingIndicator';
    row.className = `message-row ${speaker}`;
    row.innerHTML = `<div class="assistant-avatar">${speaker === 'operator' ? 'S' : 'V'}</div><div class="typing-row"><i></i><i></i><i></i></div>`;
    chat.appendChild(row);
    chat.scrollTop = chat.scrollHeight;
}

function speak(text) {
    return new Promise(resolve => {
        if (!('speechSynthesis' in window)) return resolve();
        speechSynthesis.cancel();
        const voices = speechSynthesis.getVoices();
        const languagePrefix = currentLang === 'ms' ? 'ms' : 'en';
        const voice = voices.find(item => item.lang.toLowerCase().startsWith(languagePrefix));
        const utterance = new SpeechSynthesisUtterance(text);
        if (voice) utterance.voice = voice;
        utterance.lang = currentLang === 'ms' ? 'ms-MY' : 'en-US';
        utterance.rate = 0.92;
        utterance.pitch = 1;
        utterance.volume = 1;
        utterance.onend = resolve;
        utterance.onerror = resolve;
        speechSynthesis.speak(utterance);
    });
}

function setCallStatus(title, meta, active) {
    callStatusTitle.textContent = title;
    callStatusMeta.textContent = meta;
    stateDot.classList.toggle('active', Boolean(active));
}

function formatTime(seconds) {
    const minutes = Math.floor(seconds / 60).toString().padStart(2, '0');
    const remainder = (seconds % 60).toString().padStart(2, '0');
    return `${minutes}:${remainder}`;
}

function setLanguage(lang) {
    currentLang = lang;
    document.getElementById('btnEN').classList.toggle('active', lang === 'en');
    document.getElementById('btnBM').classList.toggle('active', lang === 'ms');
    callLanguage.textContent = lang === 'ms' ? 'Bahasa Melayu' : 'English';
    document.documentElement.lang = lang === 'ms' ? 'ms' : 'en';

    const labels = {
        en: {
            sidebarEyebrow: 'CALL STATUS', durationLabel: 'Duration', languageLabel: 'Language',
            languageTitle: 'Response language', startLabel: 'Start call', endLabel: 'End call',
            conversationEyebrow: 'VOICEFLOW ASSISTANT', conversationTitle: 'How can we help you today?',
            secureLabel: 'Secure session', welcomeTitle: 'Welcome to VoiceFlow',
            welcomeText: 'Start a call, then speak or choose a service below.',
            micLabel: 'Speak', actionsEyebrow: 'QUICK ACTIONS', choiceCount: '3 available',
            humanSmall: 'LIVE ASSISTANCE', humanLabel: 'Speak to an operator',
            callbackLabel: 'Request a callback', placeholder: 'Type what you need...',
            status: isCallActive ? 'Ready. Speak, type, or choose an option.' : 'Start a call to begin.'
        },
        ms: {
            sidebarEyebrow: 'STATUS PANGGILAN', durationLabel: 'Tempoh', languageLabel: 'Bahasa',
            languageTitle: 'Bahasa jawapan', startLabel: 'Mulakan panggilan', endLabel: 'Tamat panggilan',
            conversationEyebrow: 'PENOLONG VOICEFLOW', conversationTitle: 'Apa yang boleh kami bantu?',
            secureLabel: 'Sesi selamat', welcomeTitle: 'Selamat datang ke VoiceFlow',
            welcomeText: 'Mulakan panggilan, kemudian bercakap atau pilih perkhidmatan.',
            micLabel: 'Bercakap', actionsEyebrow: 'TINDAKAN PANTAS', choiceCount: '3 tersedia',
            humanSmall: 'BANTUAN LANGSUNG', humanLabel: 'Bercakap dengan petugas',
            callbackLabel: 'Minta panggilan balik', placeholder: 'Taip keperluan anda...',
            status: isCallActive ? 'Sedia. Bercakap, taip atau pilih pilihan.' : 'Mulakan panggilan untuk bermula.'
        }
    };
    const text = labels[lang];
    Object.entries(text).forEach(([id, value]) => {
        const element = document.getElementById(id);
        if (element && id !== 'status') element.textContent = value;
    });
    if (!isCallActive) statusEl.textContent = text.status;
    typedInput.placeholder = text.placeholder;

    quickActions.forEach(action => {
        const strong = action.querySelector('strong');
        const small = action.querySelector('small');
        strong.textContent = lang === 'ms' ? action.dataset.ms : action.dataset.en;
        const smallText = action.dataset.en;
        if (smallText === 'Pay a bill') small.textContent = lang === 'ms' ? 'Bil dan pembayaran' : 'Billing and payment';
        if (smallText === 'Get support') small.textContent = lang === 'ms' ? 'Bantuan teknikal' : 'Technical assistance';
        if (smallText === 'Make appointment') small.textContent = lang === 'ms' ? 'Jadualkan lawatan' : 'Schedule a visit';
    });
}

async function startCall() {
    if (isCallActive) return;
    isCallActive = true;
    callSeconds = 0;
    lastFallbackCount = 0;
    startBtn.disabled = true;
    endBtn.disabled = false;
    micBtn.disabled = false;
    sendBtn.disabled = false;
    typedInput.disabled = false;
    humanBtn.disabled = false;
    callbackBtn.disabled = false;
    setCallStatus(
        currentLang === 'ms' ? 'Panggilan aktif' : 'Call active',
        currentLang === 'ms' ? 'VoiceFlow menyambung' : 'Connected to VoiceFlow',
        true
    );
    callTimer = setInterval(() => {
        callSeconds += 1;
        callDuration.textContent = formatTime(callSeconds);
    }, 1000);
    statusEl.textContent = currentLang === 'ms' ? 'Menyambung...' : 'Connecting...';
    showTyping(true);

    try {
        const response = await fetch('/api/start_call', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({language: currentLang})
        });
        const data = await response.json();
        showTyping(false);
        if (!response.ok) throw new Error(data.error || 'Unable to start call');
        addMessage('assistant', data.message);
        await speak(data.message);
        statusEl.textContent = currentLang === 'ms'
            ? 'Sedia. Bercakap, taip atau pilih pilihan.'
            : 'Ready. Speak, type, or choose an option.';
    } catch (error) {
        showTyping(false);
        addMessage('assistant', currentLang === 'ms'
            ? 'Maaf, sambungan tidak dapat dimulakan. Sila cuba lagi.'
            : 'Sorry, the call could not be started. Please try again.');
        statusEl.textContent = error.message;
    }
}

async function sendText(text) {
    const cleanText = text.trim();
    if (!cleanText || !isCallActive) return;
    typedInput.value = '';
    micBtn.disabled = true;
    sendBtn.disabled = true;
    addMessage('user', cleanText);
    showTyping(true);
    statusEl.textContent = currentLang === 'ms' ? 'Memproses permintaan...' : 'Processing request...';

    try {
        const response = await fetch('/api/process_speech', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({text: cleanText, language: currentLang})
        });
        const data = await response.json();
        showTyping(false);
        if (!response.ok) throw new Error(data.detail || data.error || 'Request failed');
        addMessage('assistant', data.message);
        await speak(data.message);

        if (data.matched && data.redirect_url) {
            statusEl.textContent = currentLang === 'ms' ? 'Pemindahan berjaya.' : 'Transfer confirmed.';
            setTimeout(() => window.location.href = data.redirect_url, 900);
        } else {
            lastFallbackCount += 1;
            statusEl.textContent = currentLang === 'ms'
                ? 'Sila cuba lagi atau pilih pilihan yang tersedia.'
                : 'Please try again or choose an available option.';
            micBtn.disabled = false;
            sendBtn.disabled = false;
        }
    } catch (error) {
        showTyping(false);
        addMessage('assistant', currentLang === 'ms'
            ? 'Sambungan bermasalah. Sila cuba lagi.'
            : 'The connection encountered a problem. Please try again.');
        statusEl.textContent = error.message;
        micBtn.disabled = false;
        sendBtn.disabled = false;
    }
}

async function endCall() {
    if (!isCallActive) return;
    isCallActive = false;
    stopCapture(true);
    clearInterval(callTimer);
    startBtn.disabled = false;
    endBtn.disabled = true;
    micBtn.disabled = true;
    sendBtn.disabled = true;
    typedInput.disabled = true;
    humanBtn.disabled = true;
    callbackBtn.disabled = true;
    setCallStatus(
        currentLang === 'ms' ? 'Panggilan tamat' : 'Call ended',
        `${formatTime(callSeconds)} ${currentLang === 'ms' ? 'tempoh' : 'duration'}`,
        false
    );
    statusEl.textContent = currentLang === 'ms'
        ? 'Memohon maklum balas...'
        : 'Opening feedback...';
    try { await fetch('/api/end_call', {method:'POST'}); } catch (_) {}
    setTimeout(() => window.location.href = '/feedback', 600);
}

function floatTo16Bit(floatSamples) {
    const buffer = new ArrayBuffer(floatSamples.length * 2);
    const view = new DataView(buffer);
    for (let index = 0; index < floatSamples.length; index += 1) {
        const value = Math.max(-1, Math.min(1, floatSamples[index]));
        view.setInt16(index * 2, value < 0 ? value * 0x8000 : value * 0x7fff, true);
    }
    return new Uint8Array(buffer);
}

function bytesToBase64(bytes) {
    let binary = '';
    for (let offset = 0; offset < bytes.length; offset += 0x8000) {
        binary += String.fromCharCode(...bytes.subarray(offset, offset + 0x8000));
    }
    return btoa(binary);
}

async function stopCapture(sendAudio = true) {
    if (!recording && !captureStream) return;
    recording = false;
    micBtn.classList.remove('listening');
    micBtn.dataset.recording = 'false';
    listeningBanner.hidden = true;
    clearTimeout(captureTimer);
    captureProcessor?.disconnect();
    captureSource?.disconnect();
    captureStream?.getTracks().forEach(track => track.stop());
    if (captureContext) await captureContext.close();
    captureProcessor = null;
    captureSource = null;
    captureStream = null;
    captureContext = null;

    const length = pcmChunks.reduce((total, chunk) => total + chunk.length, 0);
    const pcm = new Uint8Array(length);
    let offset = 0;
    pcmChunks.forEach(chunk => {
        pcm.set(chunk, offset);
        offset += chunk.length;
    });
    pcmChunks = [];
    if (!sendAudio) return;
    micBtn.disabled = true;
    if (!length) {
        statusEl.textContent = currentLang === 'ms'
            ? 'Tiada suara dikesan. Sila taip atau cuba lagi.'
            : 'No speech detected. Please type or try again.';
        micBtn.disabled = false;
        return;
    }
    showTyping(true);
    try {
        const response = await fetch('/api/transcribe', {
            method:'POST',
            headers:{'Content-Type':'application/json'},
            body:JSON.stringify({pcm:bytesToBase64(pcm), sample_rate:16000})
        });
        const data = await response.json();
        showTyping(false);
        micBtn.disabled = false;
        if (data.text) sendText(data.text);
        else statusEl.textContent = currentLang === 'ms'
            ? 'Suara tidak jelas. Sila cuba lagi atau taip.'
            : 'Speech was not clear. Please try again or type.';
    } catch (_) {
        showTyping(false);
        micBtn.disabled = false;
        statusEl.textContent = currentLang === 'ms'
            ? 'Pengecaman suara gagal. Sila taip permintaan.'
            : 'Voice recognition failed. Please type your request.';
    }
}

async function startCapture() {
    if (!isCallActive || recording) return;
    if (!navigator.mediaDevices?.getUserMedia) {
        statusEl.textContent = currentLang === 'ms'
            ? 'Mikrofon tidak disokong. Sila taip permintaan.'
            : 'Microphone is not supported. Please type your request.';
        return;
    }
    try {
        captureStream = await navigator.mediaDevices.getUserMedia({audio:true});
        captureContext = new (window.AudioContext || window.webkitAudioContext)();
        captureSource = captureContext.createMediaStreamSource(captureStream);
        captureProcessor = captureContext.createScriptProcessor(4096, 1, 1);
        pcmChunks = [];
        captureProcessor.onaudioprocess = event => {
            const input = event.inputBuffer.getChannelData(0);
            const ratio = captureContext.sampleRate / 16000;
            const length = Math.floor(input.length / ratio);
            const resampled = new Float32Array(length);
            for (let index = 0; index < length; index += 1) {
                resampled[index] = input[Math.floor(index * ratio)];
            }
            pcmChunks.push(floatTo16Bit(resampled));
        };
        captureSource.connect(captureProcessor);
        captureProcessor.connect(captureContext.destination);
        recording = true;
        micBtn.classList.add('listening');
        micBtn.dataset.recording = 'true';
        listeningBanner.hidden = false;
        listeningText.textContent = currentLang === 'ms'
            ? 'Listening... bercakap sekarang'
            : 'Listening... please speak now';
        statusEl.textContent = currentLang === 'ms'
            ? 'Bercakap sekarang, kemudian klik Mic untuk tamat.'
            : 'Speak now, then click Mic to finish.';
        captureTimer = setTimeout(() => stopCapture(true), 8000);
    } catch (_) {
        statusEl.textContent = currentLang === 'ms'
            ? 'Akses mikrofon ditolak. Benarkan mikrofon atau taip permintaan.'
            : 'Microphone access was denied. Allow access or type your request.';
    }
}

function requestHumanOperator() {
    if (!isCallActive) return;
    sendText(currentLang === 'ms' ? 'Saya nak bercakap dengan petugas manusia' : 'Talk to a human operator');
}

async function requestCallback() {
    if (!isCallActive) return;
    const promptText = currentLang === 'ms'
        ? 'Masukkan nombor telefon untuk panggilan balik'
        : 'Enter your phone number for a callback';
    const phone = window.prompt(promptText);
    if (!phone?.trim()) return;
    callbackBtn.disabled = true;
    try {
        const response = await fetch('/api/callback', {
            method:'POST',
            headers:{'Content-Type':'application/json'},
            body:JSON.stringify({phone_number:phone.trim()})
        });
        const data = await response.json();
        addMessage('assistant', data.message || data.error);
        statusEl.textContent = data.success
            ? (currentLang === 'ms' ? 'Panggilan balik berjaya didaftarkan.' : 'Callback registered successfully.')
            : (data.error || 'Callback request failed.');
    } catch (_) {
        statusEl.textContent = currentLang === 'ms'
            ? 'Panggilan balik tidak dapat didaftarkan.'
            : 'Callback could not be registered.';
    } finally {
        callbackBtn.disabled = false;
    }
}

startBtn.addEventListener('click', startCall);
endBtn.addEventListener('click', endCall);
humanBtn.addEventListener('click', requestHumanOperator);
callbackBtn.addEventListener('click', requestCallback);
sendBtn.addEventListener('click', () => sendText(typedInput.value));
typedInput.addEventListener('keydown', event => {
    if (event.key === 'Enter') sendText(typedInput.value);
});
micBtn.addEventListener('click', () => recording ? stopCapture(true) : startCapture());
quickActions.forEach(action => {
    action.addEventListener('click', () => sendText(action.dataset.text));
});
setLanguage('en');
