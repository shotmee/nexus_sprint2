// Страница входа на стенд. Без встроенных скриптов (CSP) и без бандла приложения: до входа сервер
// не отдаёт ни кода, ни контента демо (frontend/nginx.conf).
;(function () {
  var form = document.getElementById('login')
  var error = document.getElementById('error')
  var button = form.querySelector('button[type="submit"]')
  var reveal = document.getElementById('reveal')

  // «Показать» — посмотреть набранный пароль. Перед отправкой поле снова скрываем: так браузер узнаёт пароль
  // и предлагает его сохранить, а на экране он не остаётся
  function setShown(shown) {
    form.password.type = shown ? 'text' : 'password'
    reveal.textContent = shown ? 'Скрыть' : 'Показать'
  }
  reveal.addEventListener('click', function () {
    setShown(form.password.type === 'password')
    form.password.focus()
  })

  // Куда вернуть после входа: только путь на этом же сайте. URL разбираем так же, как браузер при переходе,
  // а потом схлопываем ведущие слэши: путь «//чужой.сайт» (получается из «/.//чужой.сайт», «/..//…»,
  // «https://стенд//…») браузер понял бы как адрес другого сайта.
  function nextPath() {
    var raw = new URLSearchParams(window.location.search).get('next') || '/'
    try {
      var url = new URL(raw, window.location.origin)
      if (url.origin !== window.location.origin) return '/'
      var path = '/' + url.pathname.replace(/^[\/\\]+/, '')
      if (path.indexOf('/login.html') === 0) return '/'
      return path + url.search + url.hash
    } catch (e) {
      return '/'
    }
  }

  // Уже вошли (или вход на этом стенде выключен) — сразу дальше
  fetch('/api/auth/status', { credentials: 'same-origin' })
    .then(function (r) {
      return r.ok ? r.json() : null
    })
    .then(function (s) {
      if (s && (!s.enabled || s.user)) window.location.replace(nextPath())
    })
    .catch(function () {})

  function fail(text) {
    error.textContent = text
    form.password.value = ''
    form.password.focus()
  }

  form.addEventListener('submit', function (e) {
    e.preventDefault()
    setShown(false)
    var username = form.username.value.trim()
    var password = form.password.value
    if (!username || !password) return fail('Введите логин и пароль')
    error.textContent = ''
    button.disabled = true
    button.textContent = 'Входим…'
    fetch('/api/auth/login', {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username: username, password: password }),
    })
      .then(function (r) {
        if (r.ok) return window.location.replace(nextPath())
        return r
          .json()
          .catch(function () {
            return {}
          })
          .then(function (body) {
            if (r.status === 429) fail(body.detail || 'Слишком много попыток. Подождите и попробуйте снова.')
            else if (r.status === 401) fail('Неверный логин или пароль')
            else fail('Не удалось войти. Попробуйте ещё раз.')
          })
      })
      .catch(function () {
        fail('Сервер недоступен. Проверьте подключение.')
      })
      .then(function () {
        button.disabled = false
        button.textContent = 'Войти'
      })
  })
})()
