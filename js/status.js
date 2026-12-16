// Сторінка "Моя заявка": питає у сервера статус за кодом
const form = document.getElementById('status-form');
const note = document.getElementById('note');
const steps = document.querySelectorAll('.timeline li');

const ANSWERS = {
  en: { notFound: 'No request with this code', declined: 'This request was declined',
        offline: 'Status check works when the site runs with bot/main.py' },
  uk: { notFound: 'Заявку з таким кодом не знайдено', declined: 'Цю заявку відхилено',
        offline: 'Перевірка статусу працює, коли сайт запущений через bot/main.py' },
};

function showStatus(status) {
  const order = ['new', 'work', 'done'];
  steps.forEach(step => {
    step.classList.toggle('active', order.indexOf(step.dataset.status) <= order.indexOf(status));
  });
  note.textContent = status === 'spam' ? ANSWERS[lang].declined : '';
}

async function check(code) {
  showStatus(null);
  try {
    const response = await fetch('/api/status?code=' + encodeURIComponent(code));
    if (response.ok) {
      showStatus((await response.json()).status);
    } else {
      const data = await response.json();
      note.textContent = data.error === 'not found' ? ANSWERS[lang].notFound : ANSWERS[lang].offline;
    }
  } catch {
    note.textContent = ANSWERS[lang].offline;
  }
}

form.addEventListener('submit', event => {
  event.preventDefault();
  check(form.elements.code.value);
});

// код може прийти в адресі: status.html#A1B2C3
if (location.hash) {
  form.elements.code.value = location.hash.slice(1);
  check(form.elements.code.value);
}
