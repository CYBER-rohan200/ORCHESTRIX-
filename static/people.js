const byId = id => document.getElementById(id);
const scope = byId('scope'), search = byId('searchRoster'), editor = byId('editor');
const save = byId('saveStudent'), cancel = byId('cancelEdit');
let accounts = [], version = 0, mode, selected;

async function requestRoster(path, method = 'GET', body) {
    const res = await fetch(path, {
        method, cache:'no-store',
        headers: {'Content-Type':'application/json', Authorization:'Bearer ' + localStorage.getItem('admin_token')},
        body: body && JSON.stringify(body)
    });
    const json = await res.json().catch(() => ({}));
    if (res.status === 401) throw Error('Session expired. Sign in again.');
    if (!res.ok || !json.data) {
        if (Array.isArray(json.detail)) throw Error(json.detail.map(e => e.loc.at(-1) + ' · ' + e.msg).join(' '));
        throw Error(json.detail || 'Could not confirm the result. Refresh before trying again.');
    }
    if(method!=='GET') window.dispatchEvent(new Event('orchestrixChange'));
    return json.data;
}

function notice(message, failed = false) {
    byId('notice').style.color = failed ? '#fda4af' : '';
    byId('notice').textContent = message;
}

function renderRoster() {
    const active = accounts.filter(u => u.is_active !== false);
    byId('statStudents').textContent = active.filter(u => u.role === 'student').length;
    byId('statAdmins').textContent = active.filter(u => u.role === 'admin').length;
    byId('statRemoved').textContent = accounts.filter(u => u.role === 'student' && u.is_active === false).length;
    const query = search.value.toLowerCase().trim();
    let list = accounts.filter(u => {
        const group = u.role !== 'student' ? 'other' : u.is_active === false ? 'removed' : 'student';
        return group === scope.value && [u.username,u.id,u.email,u.school_id,u.role].join(' ').toLowerCase().includes(query);
    });
    const school = byId('campus'),sort=byId('order').value;
    const prior=school.value;
    school.replaceChildren(new Option('All',''),...Array.from(new Set(accounts.map(a=>a.school_id).filter(x=>x!=null)),v=>new Option(v,v)));
    school.value=prior; if(school.selectedIndex<0)school.value='';
    if(school.value)list=list.filter(a=>String(a.school_id)===school.value);
    if(sort)list.sort((a,b)=>sort==='id'?a.id-b.id:(sort==='az'?1:-1)*a.username.localeCompare(b.username));
    byId('matches').replaceChildren(...list.slice(0,8).map(a=>new Option(a.username,a.username)));
    document.querySelectorAll('[data-scope]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.scope===scope.value)));
    const records = byId('records');
    records.replaceChildren();
    byId('resultCount').textContent = list.length + (list.length === 1 ? ' result' : ' results');
    function append(parent, tag, style, text = '') {
        const item = document.createElement(tag);
        item.className = style;
        item.textContent = text;
        parent.append(item);
        return item;
    }
    if (!list.length) append(records,'p','p-8 text-slate-400 text-center',query ? 'No matches found.' : 'No accounts in this view.');
    for (const u of list) {
        const row = append(records,'div','flex flex-wrap items-center justify-between gap-3 p-4 hover:bg-slate-700/20');
        const info = append(row,'div','min-w-0 break-words');
        row.dataset.key=u.id;
        append(info,'p','font-semibold',u.username);
        append(info,'small','roleTag',u.is_active===false?'Removed':u.role);
        const meta = ['ID ' + u.id, u.school_id && 'School ' + u.school_id, u.email];
        if (u.role !== 'student') meta.push(u.role, 'Last login ' + (u.last_login ? new Date(u.last_login).toLocaleDateString() : 'never'));
        append(info,'p','text-sm text-slate-400',meta.filter(Boolean).join(' · '));
        if (u.role !== 'student') continue;
        const actions = append(row,'div','flex flex-wrap gap-2');
        for (const name of u.is_active === false ? ['Restore'] : ['Records','Edit','Remove']) {
            const button = append(actions,'button','action' + (name === 'Remove' ? ' danger' : name === 'Records' ? ' primary' : ''),name);
            button.setAttribute('aria-label',name + ' ' + u.username);
            button.onclick = () => name === 'Records' ? studentRecords(u) : openEditor(name,u);
        }
    }
}

async function fetchUsers() {
    const current = ++version;
    notice('Loading accounts…');
    try {
        const data = await requestRoster('/users');
        if (current !== version) return;
        accounts = data;
        renderRoster();
        notice('');
    } catch (error) {
        if (current === version) notice(error.message,true);
    }
}

function openEditor(action, student = {}) {
    mode = action;
    selected = student;
    const statusOnly = mode === 'Remove' || mode === 'Restore';
    byId('studentFields').hidden = byId('studentFields').disabled = statusOnly;
    byId('editorTitle').textContent = action + ' student' + (student.id ? ' · ID ' + student.id : '');
    byId('studentName').value = student.username || '';
    byId('studentEmail').value = student.email || '';
    byId('studentSchool').value = student.school_id ?? '';
    byId('confirmation').textContent = !statusOnly ? '' : mode === 'Remove'
        ? 'Remove ' + student.username + ' from the active roster and Agentic Hub? Attendance and marks are kept. You can restore this student later.'
        : 'Return ' + student.username + ' to the active roster and Agentic Hub?';
    byId('formError').textContent = '';
    save.textContent = action === 'Edit' ? 'Save changes' : action + ' student';
    save.classList.toggle('danger', action === 'Remove');
    editor.showModal();
    (statusOnly ? cancel : byId('studentName')).focus();
}

byId('studentForm').onsubmit = async event => {
    event.preventDefault();
    if (save.disabled) return;
    const label = save.textContent;
    const path = '/students' + (selected.id ? '/' + selected.id : '') + (mode === 'Restore' ? '/restore' : '');
    const method = {Add:'POST',Edit:'PUT',Remove:'DELETE',Restore:'POST'}[mode];
    const body = byId('studentFields').disabled ? undefined : {
        username:byId('studentName').value.trim(),
        email:byId('studentEmail').value.trim() || null,
        school_id:Number(byId('studentSchool').value)
    };
    save.disabled = cancel.disabled = true;
    save.textContent = 'Saving…';
    byId('formError').textContent = '';
    try {
        const row = await requestRoster(path,method,body);
        version++;
        accounts = [row,...accounts.filter(u => u.id !== row.id)];
        scope.value = 'student';byId('campus').value='';
        search.value = '';
        renderRoster();
        editor.close();
        notice(row.username + ' ' + {Add:'added',Edit:'updated',Remove:'removed',Restore:'restored'}[mode] + '.');
        localStorage.setItem('rosterChanged',String(Date.now()));
    } catch (err) {
        byId('formError').textContent = err.message;
    } finally {
        save.disabled = cancel.disabled = false;
        save.textContent = label;
    }
};
editor.oncancel = e => { if (save.disabled) e.preventDefault(); };
cancel.onclick = () => editor.close();
byId('newStudent').onclick = () => openEditor('Add');
byId('reloadRoster').onclick = fetchUsers;
scope.onchange = () => { search.value = ''; notice(''); renderRoster(); };
let timer;
search.oninput = ()=>{clearTimeout(timer);timer=setTimeout(renderRoster,140)};
byId('order').onchange=byId('campus').onchange=renderRoster;
byId('resetPeople').onclick=()=>{search.value=byId('order').value=byId('campus').value='';renderRoster();search.focus()};
byId('density').onclick=e=>{
 const flat=byId('records').classList.toggle('flat');
 e.currentTarget.textContent=flat?'Grid view':'List view';
 e.currentTarget.setAttribute('aria-pressed',String(flat))
};
document.querySelectorAll('[data-scope]').forEach(b=>b.onclick=()=>{scope.value=b.dataset.scope;scope.onchange()});

window.addEventListener('storage', e => { if (e.key === 'rosterChanged') fetchUsers(); });

