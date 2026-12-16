// ===== Меню на телефоні =====
const menu = document.querySelector('.menu');
const burger = document.querySelector('.burger');

burger.addEventListener('click', () => menu.classList.toggle('open'));
menu.addEventListener('click', () => menu.classList.remove('open'));


// ===== Повідомлення внизу екрана =====
const toast = document.querySelector('.toast');
let toastTimer;

function showToast(text) {
  toast.textContent = text;
  toast.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove('show'), 4500);
}


// ===== Конструктор проєкту =====
const builder = document.getElementById('builder');
const form = document.getElementById('form');

// повертає текст вибраних кнопок, наприклад "Сайт, Кілька мов"
function getChosen(name) {
  const inputs = builder.querySelectorAll(`input[name=${name}]:checked`);
  return [...inputs].map(input => input.nextElementSibling.textContent).join(', ');
}

function updateResult() {
  builder.querySelectorAll('[data-out]').forEach(field => {
    field.textContent = getChosen(field.dataset.out) || '—';
  });
}

builder.addEventListener('change', updateResult);
document.addEventListener('langchange', updateResult);

document.getElementById('builder-send').addEventListener('click', () => {
  if (!getChosen('type')) {
    showToast(message('pickType'));
    return;
  }
  const labels = builder.querySelectorAll('.builder-result dt');
  const lines = [...labels].map(dt => dt.textContent + ': ' + dt.nextElementSibling.textContent);
  form.elements.subject.value = getChosen('type');
  form.elements.message.value = lines.join('\n');
  document.getElementById('contact').scrollIntoView();
  showToast(message('briefReady'));
});


// ===== Калькулятор ручної роботи =====
const calculator = document.getElementById('calculator');
const WEEKS_IN_MONTH = 52 / 12;

function getNumber(name) {
  return Number(calculator.querySelector(`input[name=${name}]`).value);
}

function formatMoney(number) {
  return '€ ' + Math.round(number).toLocaleString(lang === 'uk' ? 'uk-UA' : 'en-US');
}

function updateCalculator() {
  calculator.querySelectorAll('input').forEach(input => {
    input.parentElement.querySelector('output').textContent = input.value;
  });
  const month = getNumber('people') * getNumber('hours') * getNumber('rate') * WEEKS_IN_MONTH;
  document.getElementById('calc-month').textContent = formatMoney(month);
  document.getElementById('calc-year').textContent = formatMoney(month * 12);
}

calculator.addEventListener('input', updateCalculator);
document.addEventListener('langchange', updateCalculator);
updateCalculator();

document.getElementById('calc-send').addEventListener('click', () => {
  // переносимо цифри у форму заявки
  const lines = [...calculator.querySelectorAll('.calc-label')].map(label =>
    label.firstElementChild.textContent + ': ' + label.lastElementChild.textContent);
  calculator.querySelectorAll('dt').forEach(dt => {
    lines.push(dt.textContent + ': ' + dt.nextElementSibling.textContent);
  });
  form.elements.subject.value = document.getElementById('calc-send').textContent;
  form.elements.message.value = lines.join('\n');
  document.getElementById('contact').scrollIntoView();
  showToast(message('briefReady'));
});


// ===== Кнопка "нагору" =====
const upButton = document.querySelector('.up');

window.addEventListener('scroll', () => {
  upButton.classList.toggle('show', window.scrollY > 600);
}, { passive: true });

upButton.addEventListener('click', () => window.scrollTo({ top: 0 }));


// ===== Смужка прокрутки зверху =====
const progress = document.createElement('div');
progress.className = 'progress';
document.body.append(progress);

function updateProgress() {
  const max = document.documentElement.scrollHeight - window.innerHeight;
  progress.style.scale = (max > 0 ? window.scrollY / max : 0) + ' 1';
}

window.addEventListener('scroll', updateProgress, { passive: true });
updateProgress();


// ===== Підсвітка пункту меню, де зараз знаходиться людина =====
const menuLinks = document.querySelectorAll('.menu a[href^="#"]');

function updateMenu() {
  let currentId = 'home';
  menuLinks.forEach(link => {
    const section = document.querySelector(link.hash);
    if (section.getBoundingClientRect().top < window.innerHeight / 3) currentId = section.id;
  });
  menuLinks.forEach(link => link.classList.toggle('current', link.hash === '#' + currentId));
}

window.addEventListener('scroll', updateMenu, { passive: true });
updateMenu();


// ===== Плавна поява блоків =====
const observer = new IntersectionObserver(entries => {
  entries.forEach(entry => {
    if (entry.isIntersecting) {
      entry.target.classList.add('visible');
      observer.unobserve(entry.target);
    }
  });
});

document.querySelectorAll('.reveal').forEach(block => observer.observe(block));


// ===== Модальне вікно =====
const modal = document.getElementById('modal');
const modalNote = modal.querySelector('.modal-note');

document.querySelectorAll('[data-modal]').forEach(link => {
  link.addEventListener('click', event => {
    event.preventDefault();
    modalNote.textContent = '';
    modal.showModal();
  });
});

modal.querySelector('.modal-close').addEventListener('click', () => modal.close());

// клік по темному фону теж закриває вікно
modal.addEventListener('mousedown', event => {
  const box = modal.getBoundingClientRect();
  const outside = event.clientX < box.left || event.clientX > box.right ||
                  event.clientY < box.top || event.clientY > box.bottom;
  if (event.target === modal && outside) modal.close();
});


// ===== Відправка заявки: на сервер, далі в базу даних і в Telegram =====
// Одна функція для обох форм. showError показує повідомлення, якщо щось не так.
function connectForm(targetForm, showError) {
  targetForm.addEventListener('submit', async event => {
    event.preventDefault();

    if (location.hostname.endsWith('github.io')) return showError(message('notConnected'));
    if (location.protocol === 'file:') return showError(message('runBot'));

    const button = targetForm.querySelector('button');
    button.disabled = true;
    try {
      const response = await fetch('/api/requests', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(Object.fromEntries(new FormData(targetForm))),
      });
      if (response.status === 429) {
        button.disabled = false;
        return showError(message('tooMany'));
      }
      if (!response.ok) throw new Error(response.status);
      const { code } = await response.json();
      targetForm.reset();
      // відкриваємо сторінку, де клієнт бачить свій код і статус
      location.href = 'status.html#' + code;
    } catch {
      showError(message('failed'));
    }
    button.disabled = false;
  });
}

connectForm(form, showToast);
connectForm(document.getElementById('modal-form'), text => modalNote.textContent = text);
