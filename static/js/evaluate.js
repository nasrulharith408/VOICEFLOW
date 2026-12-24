(() => {
    const read = () => { try { return sessionStorage.getItem('participant') || ''; } catch (e) { return ''; } };
    $('participant').value = read();

    function code() {
        const value = $('participant').value.trim().toUpperCase();
        if (!/^[A-Z0-9_-]{1,12}$/.test(value)) {
            $('codeMsg').textContent = 'Enter a participant code first (letters and numbers).';
            $('participant').focus();
            return null;
        }
        try { sessionStorage.setItem('participant', value); } catch (e) { /* optional */ }
        return value;
    }

    $('saveCode').addEventListener('click', () => { const c = code(); if (c) $('codeMsg').textContent = `Using ${c}.`; });
    document.querySelectorAll('[data-task]').forEach((button) => button.addEventListener('click', () => {
        const participant = code();
        if (!participant) return;
        const page = button.dataset.system === 'voiceflow' ? '/ivr' : '/traditional';
        location.href = `${page}?task=${button.dataset.task}&p=${participant}`;
    }));
    $('susForm').addEventListener('submit', async (event) => {
        event.preventDefault();
        const participant = code();
        if (!participant) { $('susMsg').textContent = 'Enter a participant code at the top first.'; return; }
        const form = new FormData($('susForm'));
        const answers = Array.from({ length: 10 }, (_, i) => Number(form.get('q' + (i + 1))));
        try {
            const result = await api('/api/study/sus', { participant, system: $('susSystem').value, answers });
            $('susMsg').textContent = `Saved. SUS score: ${result.score}`;
            $('susForm').reset();
        } catch (error) { $('susMsg').textContent = error.message; }
    });
})();
