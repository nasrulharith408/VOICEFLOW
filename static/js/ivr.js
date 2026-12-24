/* The VoiceFlow phone simulator. */
(() => {
    const study = studyFromUrl();
    const state = { lang: 'en', active: false, busy: false, node: '', silence: 0, lastLine: 0 };
    let clock = null, poller = null, studyRun = null;
    const resetRating = setupRating();

    const TEXT = {
        en: {
            ready: 'Ready to call', calling: 'Calling…', speaking: 'VoiceFlow is speaking…', listening: 'Listening… speak now',
            thinking: 'Processing…', your: 'Speak, tap or type', ended: 'Call ended', waiting: 'Waiting for an agent…',
            you: 'You:', system: 'VoiceFlow:', agent: 'Agent:', options: 'Your options', rate: 'How was your call?',
            type: 'Or type here…', send: 'Send', call: 'Call', speak: 'Speak', end: 'End',
            silent: 'I did not hear anything.', tapMic: 'Tap the microphone when you are ready.',
            errors: {
                'not-allowed': 'Microphone blocked. Click the lock icon beside the address and allow the microphone.',
                'service-not-allowed': 'This browser does not allow speech recognition. Use Chrome or Edge.',
                'audio-capture': 'No microphone was found.',
                network: 'Speech recognition needs an internet connection. You can still tap or type.',
                'language-not-supported': 'This browser cannot recognise this language. Try Chrome.',
                unsupported: 'Voice input is not available in this browser. Use Chrome or Edge, or tap and type.',
                other: 'The microphone did not work. Please try again.'
            }
        },
        ms: {
            ready: 'Sedia untuk menghubungi', calling: 'Menghubungi…', speaking: 'VoiceFlow sedang bercakap…',
            listening: 'Mendengar… sila bercakap', thinking: 'Memproses…', your: 'Sebut, tekan atau taip',
            ended: 'Panggilan tamat', waiting: 'Menunggu petugas…', you: 'Anda:', system: 'VoiceFlow:', agent: 'Petugas:',
            options: 'Pilihan anda', rate: 'Bagaimana panggilan anda?', type: 'Atau taip di sini…', send: 'Hantar',
            call: 'Hubungi', speak: 'Cakap', end: 'Tamat',
            silent: 'Saya tidak mendengar apa-apa.', tapMic: 'Tekan mikrofon apabila anda bersedia.',
            errors: {
                'not-allowed': 'Mikrofon disekat. Klik ikon kunci di sebelah alamat dan benarkan mikrofon.',
                'service-not-allowed': 'Pelayar ini tidak membenarkan pengecaman suara. Guna Chrome atau Edge.',
                'audio-capture': 'Tiada mikrofon dijumpai.',
                network: 'Pengecaman suara memerlukan internet. Anda masih boleh tekan atau taip.',
                'language-not-supported': 'Pelayar ini tidak menyokong bahasa ini. Cuba Chrome.',
                unsupported: 'Input suara tidak tersedia. Guna Chrome atau Edge, atau tekan dan taip.',
                other: 'Mikrofon tidak berfungsi. Sila cuba lagi.'
            }
        }
    };
    const t = (key) => TEXT[state.lang][key];
    const setStatus = (text) => { $('status').textContent = text; };

    /* ---- microphone level meter ---- */
    let meter = null;
    async function startMeter() {
        // Phones cannot share the microphone with speech recognition
        if (meter || /Android|iPhone|iPad/i.test(navigator.userAgent) || !navigator.mediaDevices) return;
        try {
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            const context = new (window.AudioContext || window.webkitAudioContext)();
            const analyser = context.createAnalyser();
            analyser.fftSize = 512;
            context.createMediaStreamSource(stream).connect(analyser);
            const samples = new Uint8Array(analyser.fftSize);
            meter = { stream, context };
            const draw = () => {
                if (!meter) return;
                analyser.getByteTimeDomainData(samples);
                const peak = samples.reduce((max, v) => Math.max(max, Math.abs(v - 128)), 0);
                $('level').style.width = Math.min(100, peak * 1.6) + '%';
                requestAnimationFrame(draw);
            };
            draw();
        } catch (e) { /* recognition reports microphone problems itself */ }
    }
    function stopMeter() {
        if (!meter) return;
        meter.stream.getTracks().forEach((track) => track.stop());
        meter.context.close();
        meter = null;
        $('level').style.width = '0';
    }

    /* ---- listening ---- */
    function stopListening() {
        Voice.abort();
        $('micBtn').classList.remove('listening');
        $('interim').textContent = '';
    }

    function listen() {
        if (!state.active || state.busy) return;
        Voice.stop();
        Voice.listen({
            lang: state.lang,
            onStart: () => { $('micBtn').classList.add('listening'); setStatus(t('listening')); startMeter(); },
            onInterim: (text) => { $('interim').textContent = text; },
            onResult: (alternatives) => { state.silence = 0; stopListening(); send({ alternatives }); },
            onEnd: () => $('micBtn').classList.remove('listening'),
            onError: (code) => {
                stopListening();
                if (code === 'no-speech') {
                    state.silence += 1;
                    if (state.silence <= 2 && $('autoListen').checked) {
                        setStatus(t('silent'));
                        setTimeout(() => { if (state.active && !state.busy && !Voice.isListening()) listen(); }, 600);
                    } else {
                        setStatus(t('tapMic'));
                    }
                    return;
                }
                const message = t('errors')[code] || t('errors').other;
                setStatus(message);
                if (code !== 'start-failed') $('autoListen').checked = false;
            }
        });
    }

    function say(text, then) {
        if (!$('soundOn').checked) return then?.();
        setStatus(t('speaking'));
        Voice.speak(text, state.lang, Number($('rate').value), then);
    }

    function afterPrompt() {
        if (!state.active) return;
        if (state.node === 'queue') return setStatus(t('waiting'));
        setStatus(t('your'));
        // keypad entry and queue do not open the microphone by themselves
        if ($('autoListen').checked && Voice.canListen && state.node !== 'phone') listen();
    }

    /* ---- showing a turn ---- */
    function setLanguage(lang) {
        state.lang = lang;
        $('btnEN').classList.toggle('on', lang === 'en');
        $('btnBM').classList.toggle('on', lang === 'ms');
        document.documentElement.lang = lang;
        $('optTitle').textContent = t('options');
        $('rateTitle').textContent = t('rate');
        $('typed').placeholder = t('type');
        $('sendBtn').textContent = t('send');
        $('startBtn').querySelector('span').textContent = t('call');
        $('micBtn').querySelector('span').textContent = t('speak');
        $('endBtn').querySelector('span').textContent = t('end');
        if (!state.active) setStatus(t(state.node === 'ended' ? 'ended' : 'ready'));
        fillVoices();
    }

    function fillVoices() {
        const list = Voice.voicesFor(state.lang);
        $('voiceSelect').innerHTML = list.length
            ? list.map((v) => `<option value="${esc(v.name)}">${esc(v.name)}</option>`).join('')
            : '<option value="">Browser default</option>';
        Voice.setVoice(list[0]?.name || '');
    }

    function render(turn) {
        if (turn.lang !== state.lang) setLanguage(turn.lang);
        state.node = turn.node;
        state.lastLine = turn.last_line;
        if (turn.say) addLine($('chat'), 'system', turn.say, t('system'));
        $('crumbs').textContent = turn.breadcrumb.join('  ›  ');
        $('options').innerHTML = '';
        turn.options.forEach((option) => {
            const button = document.createElement('button');
            button.type = 'button';
            button.className = 'option' + (option.action === 'agent' ? ' agent' : '');
            button.innerHTML = `<kbd>${esc(option.key)}</kbd>${esc(option.label)}`;
            button.addEventListener('click', () => { tone(option.key); send({ key: option.key }, option.label); });
            $('options').appendChild(button);
        });
        $('cardPanel').hidden = !turn.card;
        if (turn.card) {
            $('cardTitle').textContent = turn.card.title;
            $('cardRows').innerHTML = turn.card.rows.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join('');
        }
        $('digits').hidden = turn.node !== 'phone';
        $('digits').textContent = turn.digits || '_';
        clearInterval(poller);
        if (turn.node === 'queue' || turn.node === 'connected') poller = setInterval(poll, 1500);
        checkStudy(turn);
    }

    async function poll() {
        try {
            const data = await api('/api/call/poll?after=' + state.lastLine);
            if (data.node && data.node !== state.node) {
                state.node = data.node;
                if (data.node === 'connected') { $('options').innerHTML = ''; $('crumbs').textContent = t('agent'); }
            }
            if (data.messages.length) {
                stopListening();
                data.messages.forEach((m) => { state.lastLine = m.line_id; addLine($('chat'), 'agent', m.message, t('agent')); });
                const spoken = data.messages.map((m) => m.message).join(' ');
                say(spoken, () => { if (data.node === 'ended') finish(); else afterPrompt(); });
            } else if (data.node === 'ended') {
                finish();
            }
        } catch (e) { /* try again on the next tick */ }
    }

    /* ---- call control ---- */
    function controls(active) {
        state.active = active;
        $('startBtn').disabled = active;
        ['micBtn', 'endBtn', 'typed', 'sendBtn'].forEach((id) => { $(id).disabled = !active; });
        if (active && !Voice.canListen) $('micBtn').disabled = true;
    }

    function finish() {
        controls(false);
        clearInterval(poller);
        clearInterval(clock);
        stopListening();
        stopMeter();
        state.node = 'ended';
        setStatus(t('ended'));
        $('options').innerHTML = '';
        $('ratePanel').hidden = false;
    }

    async function startCall() {
        if (state.active || state.busy) return;
        state.busy = true;
        Voice.stop();
        $('chat').innerHTML = '';
        $('ratePanel').hidden = true;
        resetRating();
        state.silence = 0;
        setStatus(t('calling'));
        try {
            const turn = await api('/api/call/start', { language: state.lang, test: !!study });
            controls(true);
            clock = startClock($('timer'));
            if (study) studyRun = { began: performance.now(), done: false };
            state.busy = false;
            render(turn);
            say(turn.say, afterPrompt);
        } catch (error) {
            state.busy = false;
            setStatus(error.message);
        }
    }

    async function send(payload, shownLabel) {
        if (!state.active || state.busy) return;
        state.busy = true;
        stopListening();
        Voice.stop();
        setStatus(t('thinking'));
        const began = performance.now();
        try {
            const turn = await api('/api/call/input', payload);
            $('latency').textContent = Math.round(performance.now() - began) + ' ms';
            const keyedDigit = state.node === 'phone' && payload.key;
            if (!keyedDigit) {
                const mine = payload.key ? (shownLabel ? `${payload.key} · ${shownLabel}` : payload.key) : turn.heard;
                addLine($('chat'), 'user', mine, t('you'));
            }
            render(turn);
            state.busy = false;
            if (turn.node === 'ended') { finish(); say(turn.say); }
            else if (turn.say) say(turn.say, afterPrompt);
            else afterPrompt();
        } catch (error) {
            state.busy = false;
            if (error.status === 409) finish(); else setStatus(error.message);
        }
    }

    async function endCall() {
        if (!state.active) return;
        Voice.stop();
        try { await api('/api/call/end', {}); } catch (e) { /* the call is closed on screen anyway */ }
        finish();
    }

    /* ---- evaluation task ---- */
    function checkStudy(turn) {
        if (!study || !studyRun || studyRun.done) return;
        if (!turn.completed.includes(study.task)) return;
        const parent = { balance: 'billing', tech: 'support', account: 'support', book: 'appointment' }[study.task];
        const wrongTurns = turn.path.filter((step) => step !== study.task && step !== parent).length;
        saveStudy(true, turn.errors + wrongTurns);
    }

    async function saveStudy(completed, errors) {
        studyRun.done = true;
        const seconds = (performance.now() - studyRun.began) / 1000;
        try {
            await api('/api/study/result', { ...study, system: 'voiceflow', seconds, errors, completed });
            $('taskBar').innerHTML = `Task ${completed ? 'completed' : 'not completed'} in ${seconds.toFixed(1)} s. Result saved. <a class="btn" href="/evaluate">Back to evaluation</a>`;
        } catch (error) { $('taskBar').textContent = error.message; }
    }

    /* ---- wiring ---- */
    $('startBtn').addEventListener('click', startCall);
    $('micBtn').addEventListener('click', () => {
        if (Voice.isListening()) { stopListening(); setStatus(t('your')); } else { state.silence = 0; listen(); }
    });
    $('endBtn').addEventListener('click', () => {
        if (study && studyRun && !studyRun.done) saveStudy(false, 0);
        endCall();
    });
    $('typeForm').addEventListener('submit', (event) => {
        event.preventDefault();
        const text = $('typed').value.trim();
        if (!text) return;
        $('typed').value = '';
        send({ text });
    });
    ['en', 'ms'].forEach((lang) => $(lang === 'en' ? 'btnEN' : 'btnBM').addEventListener('click', () => {
        const changed = lang !== state.lang;
        if (state.active) { if (changed || state.node === 'language') send({ text: lang === 'ms' ? 'melayu' : 'english' }); }
        else setLanguage(lang);
    }));
    buildKeypad($('keypad'), (key) => send({ key }));
    document.addEventListener('keydown', (event) => {
        if (event.code === 'Space' && !event.target.matches('input, textarea, select, button')) {
            event.preventDefault();
            if (!$('micBtn').disabled) $('micBtn').click();
        }
    });
    $('voiceSelect').addEventListener('change', (event) => Voice.setVoice(event.target.value));
    $('soundOn').addEventListener('change', (event) => { if (!event.target.checked) { Voice.stop(); afterPrompt(); } });
    window.addEventListener('pagehide', () => { Voice.stop(); Voice.abort(); stopMeter(); });

    Voice.onVoices(fillVoices);
    setLanguage(new URLSearchParams(location.search).get('lang') === 'ms' ? 'ms' : 'en');
    if (study) {
        $('taskBar').hidden = false;
        $('taskBar').textContent = `Your task: ${TASK_TEXT[study.task]} Press Call to begin; timing starts then.`;
    }
    if (!Voice.canListen) {
        $('browserWarning').hidden = false;
        $('browserWarning').textContent = TEXT.en.errors.unsupported;
    }
})();
