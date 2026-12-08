const form = document.querySelector('.shop');
const quantities = [...form.querySelectorAll('[data-price]')];
const money = new Intl.NumberFormat('id-ID');
const link = form.querySelector('.cart-link');

function summarize() {
  let count = 0;
  let total = 0;
  const lines = [];
  for (const input of quantities) {
    const qty = input.valueAsNumber || 0;
    input.closest('article').classList.toggle('selected', qty > 0);
    if (qty <= 0 || !input.validity.valid) continue;
    const subtotal = qty * Number(input.dataset.price);
    count += qty;
    total += subtotal;
    const row = document.createElement('li');
    const price = document.createElement('b');
    price.textContent = 'Rp' + money.format(subtotal);
    row.append(qty + ' × ' + input.dataset.name, price);
    lines.push(row);
  }
  form.querySelector('#lines').replaceChildren(...lines);
  form.querySelector('#empty').hidden = count > 0;
  form.querySelector('#summary').textContent = count + ' item · Rp' + money.format(total);
  form.querySelector('#submit').disabled = count === 0;
  link.textContent = 'Lihat pesanan · Rp' + money.format(total);
  link.hidden = !count;
}

for (const button of form.querySelectorAll('[data-step]')) {
  button.hidden = false;
  button.addEventListener('click', () => {
    const input = button.parentElement.querySelector('[data-price]');
    if (button.dataset.step === '1') input.stepUp();
    else input.stepDown();
    summarize();
  });
}
const filters = form.querySelector('.filters');
filters.hidden = false;
for (const button of filters.querySelectorAll('button')) {
  button.addEventListener('click', () => {
    for (const other of filters.children) other.setAttribute('aria-pressed', String(other === button));
    for (const card of form.querySelectorAll('article')) {
      card.hidden = button.dataset.filter !== 'Semua' && button.dataset.filter !== card.dataset.category;
    }
  });
}
form.addEventListener('input', summarize);
window.addEventListener('pageshow', summarize);
summarize();
