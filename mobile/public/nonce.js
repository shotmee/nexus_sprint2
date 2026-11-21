// CSP стенда пускает встроенные <style> только с одноразовым nonce этого ответа (style-src 'self' 'nonce-…', C36).
// nginx подставляет nonce в <meta name="csp-nonce"> (sub_filter, frontend/gen_nginx.py), а react-native-web и шрифты
// создают <style> сами — проставляем им nonce до загрузки приложения. Отдельным файлом: встроенные скрипты CSP запрещает.
;(function () {
  var meta = document.querySelector('meta[name="csp-nonce"]')
  var nonce = meta && meta.getAttribute('content')
  if (!nonce || nonce.indexOf('__') === 0) return // не через стенд (npm run web): CSP нет, nonce не нужен
  var create = document.createElement.bind(document)
  document.createElement = function (tag, options) {
    var el = create(tag, options)
    if (String(tag).toLowerCase() === 'style') {
      el.nonce = nonce
      el.setAttribute('nonce', nonce)
    }
    return el
  }
})()
