/* Server session is authoritative. Local storage is only a display/cart cache. */
window.ShekerAPI = (() => {
  let csrf = '';
  let user = null;
  async function refresh() {
    const response = await fetch('/api/auth/session', {credentials: 'same-origin'});
    if (!response.ok) throw new Error('Не удалось соединиться с сервером');
    const data = await response.json();
    csrf = data.csrf_token;
    user = data.user;
    localStorage.removeItem('shekerAuthed');
    localStorage.removeItem('shekerUser');
    return user;
  }
  const ready = refresh();
  ready.catch(() => {});
  async function request(url, method = 'GET', body, extraHeaders = {}) {
    await ready;
    const response = await fetch(url, {method, credentials: 'same-origin',
      headers: {'Content-Type': 'application/json', 'X-CSRF-Token': csrf, ...extraHeaders},
      ...(body === undefined ? {} : {body: JSON.stringify(body)})});
    const data = response.status === 204 ? {} : await response.json();
    if (!response.ok) throw new Error(data.error || 'Не удалось выполнить запрос');
    if (data.csrf_token) csrf = data.csrf_token;
    if ('user' in data) user = data.user;
    return data;
  }
  return {ready, refresh, request, get user() { return user; }};
})();

document.addEventListener('DOMContentLoaded', async () => {
  const $ = id => document.getElementById(id);
  const sidebar = $('shekerSidebar');
  if (!sidebar) return;
  const api = window.ShekerAPI;
  const modal = $('shekerAuthModal');
  const view = $('shekerProfileView');
  const edit = $('shekerProfileEdit');
  const prompt = $('shekerAuthPrompt');
  const save = $('shekerSaveAuth');
  const title = modal.querySelector('.modalTitle');
  const grid = edit.querySelector('.grid');
  const passwordLabel = document.createElement('label');
  passwordLabel.textContent = 'Пароль';
  const password = document.createElement('input');
  password.type = 'password'; password.id = 'shekerPassword'; password.maxLength = 128;
  password.autocomplete = 'current-password';
  passwordLabel.append(password); grid.append(passwordLabel);
  const toggle = document.createElement('button');
  toggle.type = 'button'; toggle.className = 'iconBtn';
  toggle.style.width = 'auto'; toggle.style.padding = '0 12px';
  edit.querySelector('.actions').prepend(toggle);
  const hint = edit.querySelector('.hint');
  hint.setAttribute('role', 'status'); hint.setAttribute('aria-live', 'polite');
  const adminButton = document.createElement('button');
  adminButton.textContent = '🤎 Администрация'; adminButton.dataset.action = 'admin';
  adminButton.classList.add('hidden'); $('shekerMenu').prepend(adminButton);
  let mode = 'login';
  function updateMenu() {
    adminButton.classList.toggle('hidden', api.user?.role !== 'admin');
    $('shekerMenu').querySelector('[data-action="profile"]').textContent = api.user ? '👤 Профиль' : '👤 Войти';
    prompt.classList.toggle('hidden', !!api.user || !localStorage.getItem('selectedCity'));
  }
  function open(modeName = 'login') {
    mode = modeName;
    prompt.classList.add('hidden'); modal.classList.remove('hidden');
    view.classList.toggle('hidden', mode !== 'view'); edit.classList.toggle('hidden', mode === 'view');
    $('shekerEditBtn').classList.toggle('hidden', !api.user);
    title.textContent = {login: 'Войти', register: 'Регистрация', edit: 'Профиль', view: 'Профиль'}[mode];
    hint.textContent = mode === 'register' ? 'Пароль: не менее 10 символов, буквы и цифры.' : '';
    password.value = ''; passwordLabel.classList.toggle('hidden', mode === 'edit');
    password.autocomplete = mode === 'register' ? 'new-password' : 'current-password';
    toggle.classList.toggle('hidden', mode === 'edit');
    toggle.textContent = mode === 'login' ? 'Создать аккаунт' : 'Уже есть аккаунт';
    save.textContent = mode === 'login' ? 'Войти' : mode === 'register' ? 'Зарегистрироваться' : 'Сохранить';
    for (const id of ['shekerFirstName', 'shekerLastName', 'shekerPhone'])
      $(id).closest('label').classList.toggle('hidden', mode === 'login');
    const fields = {FirstName: 'first_name', LastName: 'last_name', Phone: 'phone', Email: 'email'};
    for (const [id, key] of Object.entries(fields)) {
      $('sheker' + id).value = api.user?.[key] || '';
      $('view' + id).textContent = api.user?.[key] || '—';
    }
    if (mode === 'login') $('shekerEmail').focus();
  }
  toggle.onclick = () => open(mode === 'login' ? 'register' : 'login');
  $('shekerOpenAuth').onclick = () => open('login');
  $('shekerEditBtn').onclick = () => open('edit');
  $('shekerAuthClose').onclick = () => { modal.classList.add('hidden'); updateMenu(); };
  modal.onclick = e => { if (e.target === modal) $('shekerAuthClose').click(); };
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') $('shekerAuthClose').click();
    if (e.key === 'Enter' && !modal.classList.contains('hidden') && !edit.classList.contains('hidden')) save.click();
  });
  $('shekerBurger').onclick = () => $('shekerMenu').classList.toggle('hidden');
  document.addEventListener('click', e => { if (!sidebar.contains(e.target)) $('shekerMenu').classList.add('hidden'); });
  $('shekerMenu').onclick = async e => {
    const action = e.target.closest('[data-action]')?.dataset.action;
    if (action === 'profile') open(api.user ? 'view' : 'login');
    if (action === 'admin') location.href = '/finance';
    if (action === 'logout') {
      try { await api.request('/api/auth/logout', 'POST', {}); await api.refresh(); updateMenu(); }
      catch (error) { alert(error.message); }
    }
    if (action === 'support') location.href = '/projectNA4.html';
    if (action === 'settings' || action === 'lang') alert('Этот раздел скоро появится');
  };
  save.onclick = async () => {
    if (save.disabled) return;
    save.disabled = true; hint.textContent = '';
    try {
      const data = {email: $('shekerEmail').value.trim(), password: password.value,
        first_name: $('shekerFirstName').value.trim(), last_name: $('shekerLastName').value.trim(),
        phone: $('shekerPhone').value.trim()};
      await api.request('/api/auth/' + (mode === 'edit' ? 'profile' : mode), mode === 'edit' ? 'PUT' : 'POST', data);
      password.value = ''; modal.classList.add('hidden'); updateMenu();
      if (api.user?.role === 'admin' && mode === 'login') { location.href = '/finance'; return; }
      const destination = new URLSearchParams(location.search).get('next');
      if (destination === 'cart') location.href = '/cart.html';
    } catch (error) { hint.textContent = error.message; }
    finally { save.disabled = false; }
  };
  window.addEventListener('sheker:city-selected', updateMenu);
  try { await api.ready; updateMenu(); if (new URLSearchParams(location.search).has('login')) open('login'); }
  catch (error) { hint.textContent = error.message; }
});
