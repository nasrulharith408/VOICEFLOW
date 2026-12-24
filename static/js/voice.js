/* Speech output and speech recognition (Web Speech API). */
const Voice = (() => {
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    const synth = window.speechSynthesis;
    let recogniser = null;
    let generation = 0;
    let chosenVoice = '';

    function voicesFor(lang) {
        if (!synth) return [];
        // Indonesian voices are the closest fallback when no Malay voice is installed
        const wanted = lang === 'ms' ? ['ms', 'id'] : ['en'];
        const score = (v) => (/natural|neural|online|google/i.test(v.name) ? 2 : 0) + (/MY/i.test(v.lang) ? 1 : 0);
        for (const prefix of wanted) {
            const found = synth.getVoices().filter((v) => v.lang.toLowerCase().startsWith(prefix));
            if (found.length) return found.sort((a, b) => score(b) - score(a));
        }
        return [];
    }

    function stop() {
        generation += 1;
        synth?.cancel();
    }

    function speak(text, lang, rate, done) {
        stop();
        const mine = generation;
        const finish = () => { if (mine === generation) done?.(); };
        if (!synth || !text) return finish();
        // One sentence at a time: long utterances are cut off by some browsers
        const parts = text.match(/[^.?!]+[.?!]*(\s|$)/g) || [text];
        let index = 0;
        const next = () => {
            if (mine !== generation) return;
            if (index >= parts.length) return finish();
            const part = parts[index++].trim();
            const partLang = /^(Untuk|Sebut)\b/.test(part) ? 'ms' : lang;
            const utterance = new SpeechSynthesisUtterance(part);
            const voices = voicesFor(partLang);
            utterance.voice = voices.find((v) => v.name === chosenVoice) || voices[0] || null;
            utterance.lang = utterance.voice?.lang || (partLang === 'ms' ? 'ms-MY' : 'en-GB');
            utterance.rate = rate;
            let moved = false;
            const advance = () => { if (!moved) { moved = true; clearTimeout(watchdog); next(); } };
            // Some browsers never report the end of speech
            const watchdog = setTimeout(advance, 2500 + part.length * 110 / rate);
            utterance.onend = advance;
            utterance.onerror = advance;
            synth.speak(utterance);
        };
        next();
    }

    function abort() {
        if (recogniser) {
            const old = recogniser;
            recogniser = null;
            old.onresult = old.onerror = old.onend = null;
            old.abort();
        }
    }

    function listen({ lang, onStart, onInterim, onResult, onError, onEnd }) {
        if (!Recognition) return onError('unsupported');
        abort();
        const current = new Recognition();
        recogniser = current;
        current.lang = lang === 'ms' ? 'ms-MY' : 'en-MY';
        current.interimResults = true;
        current.maxAlternatives = 5;
        current.continuous = false;
        let delivered = false, failed = false;
        current.onstart = () => onStart?.();
        current.onresult = (event) => {
            const result = event.results[event.results.length - 1];
            if (!result.isFinal) return onInterim?.(result[0].transcript);
            delivered = true;
            onResult(Array.from(result, (a) => a.transcript.trim()).filter(Boolean));
        };
        current.onerror = (event) => {
            if (event.error === 'aborted') return;
            failed = true;
            onError(event.error);
        };
        current.onend = () => {
            if (recogniser === current) recogniser = null;
            onEnd?.();
            if (!delivered && !failed) onError('no-speech');
        };
        try { current.start(); } catch (e) { onError('start-failed'); }
    }

    return {
        canListen: !!Recognition,
        speak, stop, listen, abort, voicesFor,
        setVoice: (name) => { chosenVoice = name; },
        onVoices: (callback) => { if (synth) synth.onvoiceschanged = callback; callback(); },
        isListening: () => !!recogniser
    };
})();
