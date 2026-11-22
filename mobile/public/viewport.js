// iPhone, «Старт» на экране «Домой» (PWA) со строкой статуса поверх страницы (black-translucent в index.html).
// WebKit рисует страницу от верхнего края экрана, но высоту окна (100%, 100vh, innerHeight) считает без строки
// статуса: приложение выходит короче экрана, и снизу остаётся пустая полоса высотой со строку статуса
// (на iPhone 16 — 59 точек). Тогда растягиваем приложение на весь экран сами через --app-height (web.css).
// Если высота не урезана (другие версии iOS, Safari во вкладке, Android) — ничего не меняем.
// Отдельным файлом, а не в index.html: встроенные скрипты CSP стенда запрещает (C36).
;(function () {
  if (window.navigator.standalone !== true) return // только PWA на iOS: у Android своя высота окна, её не трогаем
  var root = document.documentElement
  function fit() {
    var portrait = window.innerHeight >= window.innerWidth
    // screen на iOS всегда в портретной ориентации — берём нужную сторону
    var full = portrait ? Math.max(screen.width, screen.height) : Math.min(screen.width, screen.height)
    var gap = full - window.innerHeight
    // Полоса — это строка статуса (десятки точек). Больше — уже что-то другое (например, клавиатура): не трогаем
    if (gap > 0 && gap <= 80) root.style.setProperty('--app-height', full + 'px')
    else root.style.removeProperty('--app-height')
  }
  fit()
  window.addEventListener('resize', fit)
  window.addEventListener('orientationchange', fit)
})()
