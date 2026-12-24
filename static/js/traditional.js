/* A representative keypad-only IVR, used as the baseline in the evaluation. */
(() => {
    const study = studyFromUrl();
    let node = null, active = false, errors = 0, presses = 0, clock = null, began = 0, saved = false;

    const dead = (text) => ({ text: `${text} All officers are currently busy. To return to the previous menu, press 9.`, keys: {} });
    const done = (goal, text) => ({ text, goal });

    const accounts = {
        text: 'Accounts and charges. For electronic statement registration, press 1. For outstanding amount enquiries, press 2. For information on payment methods, press 3. For auto debit arrangements, press 4. To repeat these options, press star. For the previous menu, press 9.',
        keys: { 1: dead('Electronic statement.'), 2: done('balance', 'Your outstanding amount is 148 ringgit and 50 sen.'), 3: dead('Payment methods.'), 4: dead('Auto debit.') }
    };
    const difficulties = {
        text: 'Service difficulties. For fixed telephone line problems, press 1. For broadband service problems, press 2. For television service problems, press 3. For other equipment, press 4. To repeat these options, press star. For the previous menu, press 9.',
        keys: { 1: dead('Telephone line.'), 2: done('tech', 'Your broadband fault report has been received.'), 3: dead('Television.'), 4: dead('Equipment.') }
    };
    const visits = {
        text: 'Appointments and technician visits. To check the status of an existing visit, press 1. To reschedule, press 2. To request a new visit, press 3. To cancel a visit, press 4. To repeat these options, press star. For the previous menu, press 9.',
        keys: { 1: dead('Visit status.'), 2: dead('Reschedule.'), 3: done('book', 'Your new visit has been booked.'), 4: dead('Cancellation.') }
    };
    const security = {
        text: 'Security and access. To change your telephone PIN, press 1. For paperless billing access, press 2. For lost or stolen cards, press 3. To repeat these options, press star. For the previous menu, press 9.',
        keys: { 1: dead('Telephone PIN.'), 2: dead('Paperless billing.'), 3: done('account', 'Your card has been reported lost and is now blocked.') }
    };
    const residential = {
        text: 'Residential services. For new service registration, press 1. For accounts and charges, press 2. For service difficulties, press 3. For appointments and technician visits, press 4. For security and access, press 5. To repeat these options, press star. For the previous menu, press 9.',
        keys: { 1: dead('New registration.'), 2: accounts, 3: difficulties, 4: visits, 5: security }
    };
    const root = {
        text: 'Thank you for calling. Please be informed that calls may be recorded for quality and training purposes. Visit our website for our latest promotions and self service options. Please listen carefully as our menu options have recently changed. For residential services, press 1. For business services, press 2. For mobile services, press 3. For promotions and new packages, press 4. For all other enquiries, press 5. To repeat these options, press star.',
        keys: { 1: residential, 2: dead('Business services.'), 3: dead('Mobile services.'), 4: dead('Promotions.'), 5: dead('Other enquiries.') }
    };
    (function link(parent) {
        Object.values(parent.keys || {}).forEach((child) => { child.parent = parent; link(child); });
    })(root);

    const update = () => { $('errorCount').textContent = errors; $('pressCount').textContent = presses; };

    function play(text) {
        addLine($('chat'), 'system', text, 'IVR:');
        if ($('soundOn').checked) Voice.speak(text, 'en', 1.05);
    }

    // Is the wanted goal somewhere below this menu?
    const leadsTo = (menu, goal) => menu.goal === goal || Object.values(menu.keys || {}).some((c) => leadsTo(c, goal));

    function press(key) {
        if (!active) return;
        Voice.stop();
        presses += 1;
        addLine($('chat'), 'user', key, 'Pressed');
        if (key === '*') { play(node.text); }
        else if (key === '9' && node.parent) {
            node = node.parent;
            play(node.text);
        } else if (node.keys && node.keys[key]) {
            const next = node.keys[key];
            if (study && !leadsTo(next, study.task)) errors += 1;
            node = next;
            play(node.text);
            if (node.goal && (!study || node.goal === study.task)) finish(true);
        } else {
            errors += 1;
            play('Invalid selection. ' + node.text);
        }
        update();
    }

    async function finish(completed) {
        active = false;
        clearInterval(clock);
        $('startBtn').disabled = false;
        $('endBtn').disabled = true;
        $('status').textContent = completed ? 'Task completed' : 'Call ended';
        if (!study || saved) return;
        saved = true;
        const seconds = (performance.now() - began) / 1000;
        try {
            await api('/api/study/result', { ...study, system: 'traditional', seconds, errors, completed });
            $('taskBar').innerHTML = `Task ${completed ? 'completed' : 'not completed'} in ${seconds.toFixed(1)} s. Result saved. <a class="btn" href="/evaluate">Back to evaluation</a>`;
        } catch (error) { $('taskBar').textContent = error.message; }
    }

    $('startBtn').addEventListener('click', () => {
        active = true; node = root; errors = 0; presses = 0; saved = false; began = performance.now();
        $('chat').innerHTML = '';
        $('startBtn').disabled = true;
        $('endBtn').disabled = false;
        $('status').textContent = 'Connected';
        clock = startClock($('timer'));
        update();
        play(root.text);
    });
    $('endBtn').addEventListener('click', () => { Voice.stop(); finish(false); });
    $('soundOn').addEventListener('change', () => Voice.stop());
    window.addEventListener('pagehide', () => Voice.stop());
    buildKeypad($('keypad'), press);
    if (study) {
        $('taskBar').hidden = false;
        $('taskBar').textContent = `Your task: ${TASK_TEXT[study.task]} Press Call to begin; timing starts then.`;
    }
})();
