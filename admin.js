document.getElementById('adminLogout').onclick = async () => {
  try { await ShekerAPI.request('/api/auth/logout', 'POST', {}); location.href = '/'; }
  catch (error) { alert(error.message); }
};

const orderTable = document.getElementById('ordersTable');
const searchInput = document.getElementById('orderSearch');
const sortSelect = document.getElementById('orderSort');
const directionButton = document.getElementById('orderDirection');
const resetButton = document.getElementById('orderReset');
let sortDescending = true;

if (orderTable && searchInput && sortSelect) {
  const rows = () => Array.from(orderTable.querySelectorAll('tr[data-order-row]'));

  const applyOrderView = () => {
    const query = searchInput.value.trim().toLocaleLowerCase();
    const key = sortSelect.value;
    const visibleRows = rows().filter(row => {
      const text = [
        row.dataset.orderId,
        row.dataset.orderName,
        row.dataset.orderTotal,
        row.dataset.orderDate,
        row.dataset.orderStatus,
        row.cells[2]?.textContent,
        row.cells[3]?.textContent
      ].join(' ').toLocaleLowerCase();
      return !query || text.includes(query);
    });

    const value = row => {
      if (key === 'id' || key === 'total') return Number(row.dataset['order' + (key === 'id' ? 'Id' : 'Total')]) || 0;
      if (key === 'name') return row.dataset.orderName.toLocaleLowerCase();
      if (key === 'date') return row.dataset.orderDate;
      return row.dataset.orderStatus;
    };

    visibleRows.sort((a, b) => {
      const left = value(a);
      const right = value(b);
      const result = typeof left === 'number' ? left - right : String(left).localeCompare(String(right), 'ru');
      return sortDescending ? -result : result;
    });
    visibleRows.forEach(row => orderTable.appendChild(row));
    rows().forEach(row => { row.hidden = !visibleRows.includes(row); });
    directionButton.textContent = sortDescending ? '↓ По убыванию' : '↑ По возрастанию';
  };

  searchInput.addEventListener('input', applyOrderView);
  sortSelect.addEventListener('change', applyOrderView);
  directionButton.addEventListener('click', () => { sortDescending = !sortDescending; applyOrderView(); });
  resetButton.addEventListener('click', () => {
    searchInput.value = '';
    sortSelect.value = 'id';
    sortDescending = true;
    applyOrderView();
  });
  document.querySelectorAll('[data-sort-key]').forEach(button => {
    button.addEventListener('click', () => {
      const key = button.dataset.sortKey;
      if (sortSelect.value === key) sortDescending = !sortDescending;
      else { sortSelect.value = key; sortDescending = true; }
      applyOrderView();
    });
  });
  applyOrderView();
}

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
