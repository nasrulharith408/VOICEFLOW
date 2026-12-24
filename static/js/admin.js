(() => {
    const page = document.querySelector('[data-page]')?.dataset.page;
    const fill = (id, rows, template, empty, columns) => {
        $(id).innerHTML = rows.length ? rows.map(template).join('')
            : `<tr><td colspan="${columns}" class="muted">${empty}</td></tr>`;
    };
    const speaker = { user: 'Caller:', system: 'VoiceFlow:', agent: 'Agent:' };
    const showLines = (lines) => {
        $('lines').innerHTML = '';
        lines.forEach((l) => addLine($('lines'), l.speaker, l.message, `${l.time} ${speaker[l.speaker]}`));
    };
    const report = (error) => alert(error.message);

    const pages = {
        async dashboard() {
            const refresh = async () => {
                const s = await api('/admin/api/stats');
                $('cards').innerHTML = [
                    ['Total calls', s.total], ['Resolved', s.resolved], ['Resolution rate', s.resolution_rate + '%'],
                    ['Sent to agent', s.transfers], ['Not understood', s.unrecognised], ['Callbacks', s.callbacks],
                    ['Average rating', s.rating || '–'], ['Average call', s.avg_seconds + ' s'], ['Response time', s.response_ms + ' ms']
                ].map(([name, value]) => `<div class="card"><h3>${name}</h3><b>${esc(value)}</b></div>`).join('');
                ['departments', 'languages', 'types'].forEach((id) => {
                    const max = Math.max(1, ...s[id].map((r) => r.count));
                    $(id).innerHTML = s[id].map((r) => `<div class="bar"><span>${esc(r.name)}</span><i style="width:${100 * r.count / max}%"></i><b>${r.count}</b></div>`).join('') || '<p class="muted">No calls yet.</p>';
                });
            };
            await refresh();
            setInterval(() => refresh().catch(() => {}), 10000);
        },

        async calls() {
            let all = [];
            const draw = () => {
                const word = $('search').value.toLowerCase();
                const rows = all.filter((c) => JSON.stringify(c).toLowerCase().includes(word));
                fill('rows', rows, (c) => `<tr><td>${esc(c.start_time)}</td><td>${esc(c.user_type)}</td><td>${esc(c.lang)}</td>
                    <td>${esc(c.department || '–')}</td><td>${esc(c.status)}</td><td>${c.resolved ? '✔' : '–'}</td>
                    <td>${c.rating ? '★'.repeat(c.rating) : '–'}</td>
                    <td><button class="btn small" data-view="${esc(c.session_id)}">View</button>
                    <button class="btn small red" data-delete="${esc(c.session_id)}">Delete</button></td></tr>`, 'No calls yet.', 8);
            };
            const load = async () => { all = await api('/admin/api/calls'); draw(); };
            $('search').addEventListener('input', draw);
            $('rows').addEventListener('click', async (event) => {
                const { view, delete: remove } = event.target.dataset;
                try {
                    if (view) {
                        showLines(await api('/admin/api/transcript/' + view));
                        const call = all.find((c) => c.session_id === view);
                        $('detailComment').textContent = call.comment ? 'Caller comment: ' + call.comment : '';
                        $('detail').hidden = false;
                        $('detail').scrollIntoView({ behavior: 'smooth' });
                    } else if (remove && confirm('Delete this call and its transcript?')) {
                        await api(`/admin/api/calls/${remove}/delete`, {});
                        $('detail').hidden = true;
                        await load();
                    }
                } catch (error) { report(error); }
            });
            await load();
        },

        async desk() {
            let selected = null, status = '', lastCount = -1;
            const refresh = async () => {
                const queue = await api('/admin/api/desk');
                $('queue').innerHTML = queue.map((q) => `<button class="option ${q.session_id === selected ? 'agent' : ''}" data-id="${esc(q.session_id)}">
                    ${esc(q.time)} · ${esc(q.user_type)} · ${q.lang === 'ms' ? 'BM' : 'EN'} · ${esc(q.status)}</button>`).join('') || '<p class="muted">Nobody is waiting.</p>';
                status = queue.find((q) => q.session_id === selected)?.status || '';
                $('acceptBtn').hidden = status !== 'waiting';
                $('reply').hidden = status !== 'connected';
                if (selected) {
                    const lines = await api('/admin/api/transcript/' + selected);
                    if (lines.length !== lastCount) { lastCount = lines.length; showLines(lines); }
                    if (!status) $('deskTitle').textContent = 'Call closed';
                }
            };
            const act = async (body) => {
                try { await api('/admin/api/desk/' + selected, body); } catch (error) { report(error); }
                await refresh();
            };
            $('queue').addEventListener('click', (event) => {
                const button = event.target.closest('[data-id]');
                if (!button) return;
                selected = button.dataset.id;
                lastCount = -1;
                $('deskTitle').textContent = 'Call data passed to you';
                refresh();
            });
            $('acceptBtn').addEventListener('click', () => act({ action: 'accept' }));
            $('resolveBtn').addEventListener('click', () => act({ action: 'resolve' }));
            $('reply').addEventListener('submit', (event) => {
                event.preventDefault();
                const text = $('replyText').value.trim();
                $('replyText').value = '';
                if (text) act({ action: 'message', text });
            });
            await refresh();
            setInterval(() => refresh().catch(() => {}), 2000);
        },

        async records() {
            const load = async () => fill('rows', await api('/admin/api/records'), (r) => `<tr><td>${esc(r.time)}</td><td>${esc(r.kind)}</td>
                <td>${esc(r.ref)}</td><td>${esc(r.detail)}</td><td>${esc(r.status)}</td>
                <td>${r.status === 'pending' ? `<button class="btn small" data-done="${r.record_id}">Mark done</button>` : ''}</td></tr>`, 'No requests yet.', 6);
            $('rows').addEventListener('click', async (event) => {
                const id = event.target.dataset.done;
                if (!id) return;
                try { await api(`/admin/api/records/${id}/done`, {}); await load(); } catch (error) { report(error); }
            });
            await load();
        },

        async keywords() {
            const load = async () => fill('rows', await api('/admin/api/keywords'), (k) => `<tr><td>${esc(k.intent)}</td><td>${esc(k.phrase)}</td>
                <td><button class="btn small red" data-delete="${k.keyword_id}">Delete</button></td></tr>`, 'No extra phrases yet.', 3);
            $('testForm').addEventListener('submit', async (event) => {
                event.preventDefault();
                try {
                    const r = await api('/admin/api/test_phrase', { text: $('testText').value });
                    $('testResult').textContent = r.destination ? `Routes to: ${r.destination} (language: ${r.language})`
                        : r.tied.length ? `Ambiguous, the caller is asked: ${r.tied.join(' or ')}`
                        : Object.keys(r.scores).length ? `Recognised command: ${Object.keys(r.scores).join(', ')}`
                        : 'Not understood.';
                } catch (error) { report(error); }
            });
            $('addForm').addEventListener('submit', async (event) => {
                event.preventDefault();
                try {
                    await api('/admin/api/keywords', { intent: $('intent').value, phrase: $('phrase').value });
                    $('phrase').value = '';
                    await load();
                } catch (error) { report(error); }
            });
            $('rows').addEventListener('click', async (event) => {
                const id = event.target.dataset.delete;
                if (!id) return;
                try { await api(`/admin/api/keywords/${id}/delete`, {}); await load(); } catch (error) { report(error); }
            });
            await load();
        },

        async evaluation() {
            const names = { voiceflow: 'VoiceFlow', traditional: 'Traditional IVR' };
            const load = async () => {
                const data = await api('/admin/api/evaluation');
                fill('summary', ['traditional', 'voiceflow'], (system) => {
                    const s = data.summary.find((x) => x.system === system) || {};
                    const sus = data.sus.find((x) => x.system === system);
                    return `<tr><td>${names[system]}</td><td>${s.participants ?? 0}</td><td>${s.attempts ?? 0}</td><td>${s.seconds ?? '–'}</td>
                        <td>${s.errors ?? '–'}</td><td>${s.success != null ? s.success + '%' : '–'}</td><td>${sus ? `${sus.score} (n=${sus.n})` : '–'}</td></tr>`;
                }, '', 7);
                fill('rows', data.rows, (r) => `<tr><td>${esc(r.participant)}</td><td>${names[r.system]}</td><td>${esc(r.task)}</td>
                    <td>${r.seconds}</td><td>${r.errors}</td><td>${r.completed ? '✔' : '✖'}</td></tr>`, 'No results yet. Run tasks from the Evaluation page.', 6);
            };
            $('clearBtn').addEventListener('click', async () => {
                if (!confirm('Delete all evaluation results? Export them first if you need them.')) return;
                try { await api('/admin/api/evaluation/clear', {}); await load(); } catch (error) { report(error); }
            });
            await load();
        },

        settings() {
            const save = async (body, message) => {
                try { await api('/admin/api/settings', body); $('settingsMsg').textContent = message; }
                catch (error) { $('settingsMsg').textContent = error.message; }
            };
            $('waitForm').addEventListener('submit', (event) => {
                event.preventDefault();
                save({ wait_minutes: $('wait').value }, 'Wait time saved.');
            });
            $('passwordForm').addEventListener('submit', (event) => {
                event.preventDefault();
                save({ old_password: $('oldPassword').value, new_password: $('newPassword').value }, 'Password changed.');
                $('passwordForm').reset();
            });
        }
    };
    if (pages[page]) Promise.resolve(pages[page]()).catch(report);
})();
