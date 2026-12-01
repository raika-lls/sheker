document.getElementById('adminLogout').onclick = async () => {
  try { await ShekerAPI.request('/api/auth/logout', 'POST', {}); location.href = '/'; }
  catch (error) { alert(error.message); }
};
document.addEventListener('click', async e => {
  const button = e.target.closest('button[data-save],button[data-delete]');
  if (!button || button.disabled) return;
  const remove = button.hasAttribute('data-delete');
  const id = remove ? button.dataset.delete : button.dataset.save;
  if (remove && !confirm('Удалить заказ №' + id + '?')) return;
  button.disabled = true;
  try {
    const body = remove ? undefined : {status: document.querySelector('select[data-order="' + id + '"]').value};
    await ShekerAPI.request('/api/orders/' + id, remove ? 'DELETE' : 'PUT', body);
    location.reload();
  } catch (error) { alert(error.message); button.disabled = false; }
});
