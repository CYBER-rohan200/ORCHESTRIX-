// One open student at a time. Keep edits local until Supabase returns the saved row.
const studentRecords = (() => {
    const modal = byId('academic'), form = byId('academicForm'), tabs = [...byId('academicTabs').children];
    const dialog = byId('deleteAcademic'), history = byId('academicHistory');
    let data, kind, editing, deleting, busy, generation = 0;
    const text = (id, value) => { byId(id).textContent = value; };
    const dateOf = row => (row.date || row.submission_date || '').slice(0,10);
    const status = row => row.status[0] + row.status.slice(1).toLowerCase();
    const title = row => row.status ? status(row) : (row.subject || 'Untitled') + ' · ' + (row.marks ?? '—') + '/100';
    const percentage = (value, count) => count ? (100 * value / count).toFixed(1) + '%' : '—';
    function message(value, error=false) {
        byId('academicNotice').style.color = error ? '#fda4af' : '#6ee7b7';
        text('academicNotice',value);
    }
    function lock(value) {
        busy = value;
        byId('academicFields').disabled = byId('closeAcademic').disabled = value;
        for (const button of [...tabs,...history.querySelectorAll('button')]) button.disabled = value;
    }
    function line(name, detail, row) {
        const item = document.createElement('div');
        const desc = document.createElement('div');
        desc.className = 'description';
        desc.textContent = name;
        const sub = document.createElement('small');
        sub.textContent = detail;
        desc.append(sub);
        item.append(desc);
        if (row) {
            for (const action of ['Edit','Delete']) {
                const button = document.createElement('button');
                button.className = action === 'Edit' ? 'action' : 'action danger';
                button.textContent = action;
                button.setAttribute('aria-label',action + ' ' + name + ' ' + detail);
                button.onclick = () => {
                    if (action === 'Edit') {
                        fill(row);
                        message('Editing ' + name + ' · ' + detail);
                        modal.scrollTop = 0;
                        byId(kind === 'marks' ? 'markSubject' : 'entryDate').focus();
                    } else {
                        deleting = row;
                        text('deleteInfo',data.student.username + ' · ' + name + ' · ' + detail + '. This cannot be undone.');
                        dialog.showModal();
                    }
                };
                item.append(button);
            }
        }
        history.append(item);
    }
    function fill(row=null) {
        editing = row;
        form.reset();
        text('academicError','');
        const contact = kind === 'contact', marks = kind === 'marks';
        byId('contactFields').hidden = !contact;
        byId('entryFields').hidden = contact;
        byId('markSubject').disabled = byId('subjectLabel').hidden = !marks;
        byId('markScore').disabled = byId('scoreLabel').hidden = !marks;
        byId('dayStatus').disabled = byId('statusLabel').hidden = kind !== 'attendance';
        byId('entryDate').disabled = contact;
        byId('cancelEntry').hidden = !row;
        byId('fullName').value = data.contact.full_name || '';
        byId('profilePhone').value = data.contact.phone || '';
        byId('markSubject').value = row?.subject || '';
        byId('markScore').value = row?.marks ?? '';
        byId('dayStatus').value = row?.status || '';
        const now = new Date();
        byId('entryDate').value = row ? dateOf(row) : new Date(now - now.getTimezoneOffset()*60000).toISOString().slice(0,10);
        text('submitEntry',contact ? 'Save profile' : row ? 'Save changes' : marks ? 'Add mark' : 'Record attendance');
    }
    function render() {
        const {student,marks,attendance,parents} = data;
        const days = code => attendance.filter(r => r.status === code).length;
        const present = days('PRESENT'), late = days('LATE');
        text('academicTitle',data.contact.full_name || student.username);
        text('academicMeta',[student.username,'ID ' + student.id,'School ' + (student.school_id ?? '—')].join(' · '));
        text('meanScore',marks.length ? (marks.reduce((n,r) => n + (r.marks ?? 0),0)/marks.length).toFixed(1) + '%' : '—');
        text('attendanceRate',percentage(present+late,attendance.length));
        tabs.forEach(b => b.setAttribute('aria-pressed',String(b.dataset.panel === kind)));
        fill();
        history.replaceChildren();
        if (kind === 'contact') {
            text('academicSummary','Account and linked parents');
            line(student.email || 'No email', 'Account email · Use Edit in the roster to change username, email or school.');
            line(student.institution_code ? 'Institution linked' : 'No institution code',student.last_login ? 'Last login ' + new Date(student.last_login).toLocaleDateString() : 'No login recorded');
            for (const parent of parents) line(parent.users?.username || 'Parent','Parent ID ' + parent.parent_id + ' · ' + (parent.users?.email || 'No email'));
            if (!parents.length) line('No linked parents','');
            if (data.learning) {
                const profile = data.learning;
                line('Latest learning profile', (profile.created_at || '').slice(0,10));
                for (const [key,label] of Object.entries({learning_style:'Learning style',learning_archetype:'Archetype',strengths:'Strengths',growth_areas:'Growth areas',subject_recommendations:'Recommended subjects'})) {
                    const value = profile[key];
                    if (value) line(label,Array.isArray(value) ? value.join(' · ') : String(value));
                }
            } else line('No learning profile yet','');
        } else {
            text('academicSummary',kind === 'marks' ? 'All assessments · ' + marks.length + ' recorded'
                : present + ' present · ' + late + ' late · ' + days('ABSENT') + ' absent · Late counts as attended');
            const sorted = [...data[kind]].sort((a,b) => dateOf(b).localeCompare(dateOf(a)) || b.id-a.id);
            for (const row of sorted) line(title(row),dateOf(row),row);
            if (!sorted.length) line('No entries yet','Use the form above to add the first entry.');
        }
    }
    async function saveRecord(method, row, body) {
        if (busy) return;
        lock(true);
        message('Saving…');
        text('academicError','');
        try {
            const path = '/students/' + data.student.id + '/' + kind + (row ? '/' + row.id : '');
            const saved = await requestRoster(path,method,body);
            if (kind === 'contact') data.contact = saved;
            else {
                data[kind] = data[kind].filter(item => item.id !== saved.id);
                if (method !== 'DELETE') data[kind].push(saved);
            }
            render();
            message(method === 'DELETE' ? 'Entry deleted.' : 'Saved to the database.');
        } catch (error) {
            message('');
            text('academicError',error.message);
        } finally {
            lock(false);
            modal.scrollTop = 0;
        }
    }
    form.onsubmit = event => {
        event.preventDefault();
        const day = byId('entryDate').value;
        const body = kind === 'contact'
            ? {full_name:byId('fullName').value.trim() || null,phone:byId('profilePhone').value.trim() || null}
            : kind === 'attendance' ? {date:day,status:byId('dayStatus').value}
            : {subject:byId('markSubject').value.trim(),marks:Number(byId('markScore').value),submission_date:day};
        saveRecord(kind === 'contact' || editing ? 'PUT' : 'POST',editing,body);
    };
    byId('keepEntry').onclick = () => dialog.close();
    byId('confirmDelete').onclick = () => { dialog.close(); saveRecord('DELETE',deleting); };
    byId('cancelEntry').onclick = () => { fill(); message(''); };
    byId('closeAcademic').onclick = () => modal.close();
    modal.oncancel = event => { if (busy) event.preventDefault(); };
    tabs.forEach(button => button.onclick = () => {
        if (!data || kind === button.dataset.panel) return;
        kind = button.dataset.panel;
        message('');
        render();
    });
    return async student => {
        const current = ++generation;
        data = null;
        kind = 'marks';
        text('academicTitle',student.username);
        for (const id of ['academicMeta','meanScore','attendanceRate']) text(id,'');
        tabs.forEach(b => { b.disabled = true; b.removeAttribute('aria-pressed'); });
        byId('academicBody').hidden = true;
        message('Loading student records…');
        modal.showModal();
        modal.scrollTop = 0;
        try {
            const record = await requestRoster('/students/' + student.id + '/records');
            if (generation !== current || !modal.open) return;
            data = record;
            message('');
            render();
            byId('academicBody').hidden = false;
            lock(false);
        } catch (error) {
            if (generation === current) message(error.message,true);
        }
    };
})();
