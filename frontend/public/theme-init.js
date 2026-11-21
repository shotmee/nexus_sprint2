// Тема до отрисовки — без вспышки: выбор пользователя, иначе системная.
// Отдельным файлом, а не встроенным скриптом: CSP стенда разрешает только свои файлы (nginx-security-headers.conf).
try {
  var t = localStorage.getItem('theme')
  if (t !== 'light' && t !== 'dark') t = matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
  document.documentElement.dataset.theme = t
} catch (e) {}
