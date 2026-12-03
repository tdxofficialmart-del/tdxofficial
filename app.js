const KEY = 'nexus_db_v1';
const SESSION = 'nexus_session_v1';

function loadDB() {
  try { return JSON.parse(localStorage.getItem(KEY)) || seed(); }
  catch { return seed(); }
}
function saveDB(db) { localStorage.setItem(KEY, JSON.stringify(db)); }
function seed() {
  const db = {
    users: [
      { id: 1, name: 'Admin User', email: 'admin@nexus.app', password: 'admin123', role: 'admin', status: 'active', created: Date.now() },
      { id: 2, name: 'Jane Doe', email: 'jane@nexus.app', password: 'user123', role: 'user', status: 'active', created: Date.now() },
      { id: 3, name: 'John Smith', email: 'john@nexus.app', password: 'user123', role: 'user', status: 'blocked', created: Date.now() },
    ],
    activity: [],
  };
  saveDB(db);
  return db;
}
function getSession() { try { return JSON.parse(localStorage.getItem(SESSION)); } catch { return null; } }
function setSession(u) { localStorage.setItem(SESSION, JSON.stringify(u)); }
function clearSession() { localStorage.removeItem(SESSION); }
function log(msg) {
  const db = loadDB(); db.activity.unshift({ msg, ts: Date.now() }); db.activity = db.activity.slice(0, 50); saveDB(db);
}
function toast(msg) {
  const t = document.createElement('div'); t.className = 'toast'; t.textContent = msg;
  document.body.appendChild(t); setTimeout(() => t.remove(), 2500);
}
function $(sel, root=document) { return root.querySelector(sel); }
function $all(sel, root=document) { return [...root.querySelectorAll(sel)]; }

let currentUser = getSession();

function render() {
  const app = document.getElementById('app');
  app.innerHTML = '';
  if (!currentUser) { renderAuth(app); return; }
  if (currentUser.role === 'admin') renderAdmin(app); else renderUser(app);
}

function renderAuth(app) {
  app.innerHTML = `
    <div class="auth-wrap">
      <div class="card auth-card">
        <h1>Nexus<span style="color:var(--accent)">.</span></h1>
        <p class="muted center" style="text-align:center;margin-bottom:16px">User & Admin Panel</p>
        <div class="tabs">
          <button id="tabLogin" class="active">Login</button>
          <button id="tabRegister">Register</button>
        </div>
        <div id="authForm"></div>
      </div>
    </div>`;
  let mode = 'login';
  const formBox = $('#authForm');
  function showLogin() {
    formBox.innerHTML = `
      <form class="form" id="loginForm">
        <input name="email" type="email" placeholder="Email" required />
        <input name="password" type="password" placeholder="Password" required />
        <button type="submit">Sign in</button>
        <p class="muted" style="text-align:center">Demo: admin@nexus.app / admin123  ·  jane@nexus.app / user123</p>
      </form>`;
    $('#loginForm').onsubmit = e => {
      e.preventDefault();
      const d = new FormData(e.target);
      const db = loadDB();
      const u = db.users.find(x => x.email === d.get('email') && x.password === d.get('password'));
      if (!u) return toast('Invalid credentials');
      if (u.status === 'blocked') return toast('Account blocked');
      currentUser = u; setSession(u); log(`Login: ${u.email}`); toast('Welcome back!'); render();
    };
  }
  function showRegister() {
    formBox.innerHTML = `
      <form class="form" id="regForm">
        <input name="name" placeholder="Full name" required />
        <input name="email" type="email" placeholder="Email" required />
        <input name="password" type="password" placeholder="Password (min 6)" required minlength="6" />
        <select name="role"><option value="user">User</option><option value="admin">Admin</option></select>
        <button type="submit">Create account</button>
      </form>`;
    $('#regForm').onsubmit = e => {
      e.preventDefault();
      const d = new FormData(e.target);
      const db = loadDB();
      if (db.users.some(x => x.email === d.get('email'))) return toast('Email already used');
      const u = { id: Date.now(), name: d.get('name'), email: d.get('email'), password: d.get('password'), role: d.get('role'), status: 'active', created: Date.now() };
      db.users.push(u); saveDB(db); log(`New account: ${u.email} (${u.role})`);
      currentUser = u; setSession(u); toast('Account created'); render();
    };
  }
  $('#tabLogin').onclick = () => { mode='login'; $('#tabLogin').classList.add('active'); $('#tabRegister').classList.remove('active'); showLogin(); };
  $('#tabRegister').onclick = () => { mode='register'; $('#tabRegister').classList.add('active'); $('#tabLogin').classList.remove('active'); showRegister(); };
  showLogin();
}

function topbar(title) {
  return `
    <div class="topbar">
      <div class="brand">Nexus<span>.</span> <span class="muted" style="font-weight:400;font-size:13px;margin-left:8px">${title}</span></div>
      <div class="row">
        <span class="badge ${currentUser.role}">${currentUser.role}</span>
        <span class="muted">${currentUser.name}</span>
        <button class="ghost" id="logoutBtn">Logout</button>
      </div>
    </div>`;
}

function renderUser(app) {
  const db = loadDB();
  app.innerHTML = topbar('User Panel') + `
    <div class="container">
      <h1>Welcome, ${currentUser.name}</h1>
      <p class="muted">Your personal dashboard.</p>
      <div class="grid cols-3" style="margin:20px 0">
        <div class="card"><div class="stat">${db.activity.filter(a=>a.msg.includes(currentUser.email)).length}</div><div class="stat-label">Your actions logged</div></div>
        <div class="card"><div class="stat">${new Date(currentUser.created).toLocaleDateString()}</div><div class="stat-label">Member since</div></div>
        <div class="card"><div class="stat">${currentUser.status}</div><div class="stat-label">Account status</div></div>
      </div>
      <div class="card">
        <h3>Profile</h3>
        <form class="form" id="profileForm">
          <input name="name" value="${currentUser.name}" placeholder="Name" required />
          <input name="password" type="password" placeholder="New password (leave blank to keep)" />
          <button type="submit">Save changes</button>
        </form>
      </div>
      <div class="card" style="margin-top:16px">
        <h3>Recent Activity</h3>
        <ul class="list">
          ${db.activity.slice(0,8).map(a=>`<li><span>${a.msg}</span><span class="muted">${new Date(a.ts).toLocaleTimeString()}</span></li>`).join('') || '<li class="empty">No activity yet</li>'}
        </ul>
      </div>
    </div>`;
  $('#logoutBtn').onclick = logout;
  $('#profileForm').onsubmit = e => {
    e.preventDefault();
    const d = new FormData(e.target);
    const db = loadDB();
    const u = db.users.find(x=>x.id===currentUser.id);
    u.name = d.get('name');
    if (d.get('password')) u.password = d.get('password');
    saveDB(db); currentUser = u; setSession(u); log(`Profile updated: ${u.email}`); toast('Saved'); render();
  };
}

function renderAdmin(app) {
  const db = loadDB();
  app.innerHTML = topbar('Admin Panel') + `
    <div class="container">
      <h1>Admin Dashboard</h1>
      <p class="muted">Manage users, roles, and monitor activity.</p>
      <div class="grid cols-3" style="margin:20px 0">
        <div class="card"><div class="stat">${db.users.length}</div><div class="stat-label">Total users</div></div>
        <div class="card"><div class="stat">${db.users.filter(u=>u.role==='admin').length}</div><div class="stat-label">Admins</div></div>
        <div class="card"><div class="stat">${db.users.filter(u=>u.status==='blocked').length}</div><div class="stat-label">Blocked</div></div>
      </div>

      <div class="card">
        <div class="row between">
          <h3>Users</h3>
          <button id="addUserBtn">+ Add user</button>
        </div>
        <div style="overflow-x:auto;margin-top:12px">
          <table class="table">
            <thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Status</th><th>Actions</th></tr></thead>
            <tbody>
              ${db.users.map(u=>`
                <tr>
                  <td>${u.name}</td>
                  <td>${u.email}</td>
                  <td><span class="badge ${u.role}">${u.role}</span></td>
                  <td><span class="badge ${u.status==='active'?'active':'blocked'}">${u.status}</span></td>
                  <td class="row">
                    <button class="ghost" data-edit="${u.id}">Edit</button>
                    <button class="ghost" data-toggle="${u.id}">${u.status==='active'?'Block':'Unblock'}</button>
                    ${u.id!==currentUser.id?`<button class="danger" data-del="${u.id}">Delete</button>`:''}
                  </td>
                </tr>`).join('')}
            </tbody>
          </table>
        </div>
      </div>

      <div class="card" style="margin-top:16px">
        <h3>Activity Log</h3>
        <ul class="list">
          ${db.activity.slice(0,15).map(a=>`<li><span>${a.msg}</span><span class="muted">${new Date(a.ts).toLocaleString()}</span></li>`).join('') || '<li class="empty">No activity</li>'}
        </ul>
      </div>
    </div>`;

  $('#logoutBtn').onclick = logout;
  $('#addUserBtn').onclick = () => openUserModal();
  $all('[data-edit]').forEach(b=>b.onclick=()=>openUserModal(+b.dataset.edit));
  $all('[data-toggle]').forEach(b=>b.onclick=()=>{
    const id=+b.dataset.toggle; const db=loadDB(); const u=db.users.find(x=>x.id===id);
    u.status = u.status==='active'?'blocked':'active'; saveDB(db); log(`Status changed: ${u.email} -> ${u.status}`); toast('Updated'); render();
  });
  $all('[data-del]').forEach(b=>b.onclick=()=>{
    const id=+b.dataset.del; const db=loadDB(); const u=db.users.find(x=>x.id===id);
    if (!confirm(`Delete ${u.email}?`)) return;
    db.users = db.users.filter(x=>x.id!==id); saveDB(db); log(`Deleted user: ${u.email}`); toast('Deleted'); render();
  });
}

function openUserModal(id=null) {
  const db = loadDB();
  const u = id ? db.users.find(x=>x.id===id) : null;
  const backdrop = document.createElement('div');
  backdrop.className = 'modal-backdrop';
  backdrop.innerHTML = `
    <div class="modal">
      <h2>${u?'Edit user':'Add user'}</h2>
      <form class="form" id="userForm">
        <input name="name" placeholder="Name" value="${u?u.name:''}" required />
        <input name="email" type="email" placeholder="Email" value="${u?u.email:''}" required />
        <input name="password" type="password" placeholder="${u?'New password (blank to keep)':'Password'}" ${u?'':'required'} minlength="6" />
        <select name="role">
          <option value="user" ${u&&u.role==='user'?'selected':''}>User</option>
          <option value="admin" ${u&&u.role==='admin'?'selected':''}>Admin</option>
        </select>
        <select name="status">
          <option value="active" ${!u||u.status==='active'?'selected':''}>Active</option>
          <option value="blocked" ${u&&u.status==='blocked'?'selected':''}>Blocked</option>
        </select>
        <div class="row">
          <button type="submit">${u?'Save':'Create'}</button>
          <button type="button" class="ghost" id="cancelModal">Cancel</button>
        </div>
      </form>
    </div>`;
  document.body.appendChild(backdrop);
  $('#cancelModal').onclick = () => backdrop.remove();
  $('#userForm').onsubmit = e => {
    e.preventDefault();
    const d = new FormData(e.target);
    const db2 = loadDB();
    if (u) {
      const target = db2.users.find(x=>x.id===u.id);
      target.name = d.get('name'); target.email = d.get('email'); target.role = d.get('role'); target.status = d.get('status');
      if (d.get('password')) target.password = d.get('password');
      log(`User edited: ${target.email}`);
    } else {
      if (db2.users.some(x=>x.email===d.get('email'))) { toast('Email exists'); return; }
      const nu = { id: Date.now(), name: d.get('name'), email: d.get('email'), password: d.get('password'), role: d.get('role'), status: d.get('status'), created: Date.now() };
      db2.users.push(nu); log(`User created: ${nu.email}`);
    }
    saveDB(db2); backdrop.remove(); toast('Saved'); render();
  };
}

function logout() { clearSession(); currentUser = null; log('Logout'); render(); }

render();