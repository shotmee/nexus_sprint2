// Cookie стенда в памяти приложения: вход (`start_auth`) и сессии героев (`start_demo_<герой>`).
//
// Почему не системное хранилище cookie. Сервер ставит cookie с SameSite=Strict, а нативный fetch на iOS и Android
// обращается с SameSite по-разному. Свой список в памяти ведёт себя одинаково на обеих платформах, и cookie
// не переживают перезапуск приложения: на телефоне не остаётся ни пароля, ни входа на стенд. После перезапуска
// нужно войти заново — это осознанная цена.
//
// Если платформа не отдаёт заголовок Set-Cookie (такое бывает у некоторых сетевых стеков), клиент переходит
// на системное хранилище cookie (`credentials: 'include'`) — см. client.ts.

interface StoredCookie {
  value: string
  path: string
  expires: number | null // мс; null — до перезапуска приложения
}

const jar = new Map<string, StoredCookie>()

/** Разбирает один или несколько Set-Cookie. Fetch склеивает несколько заголовков через «, », а в Expires тоже есть
 *  запятая («Sat, 21 Nov 2026 …») — поэтому делим только перед «имя=». */
export function storeSetCookie(header: string | null, now = Date.now()): void {
  if (!header) return
  for (const part of header.split(/,(?=\s*[A-Za-z0-9_-]+=)/)) {
    const [pair, ...attrs] = part.split(';')
    const eq = pair.indexOf('=')
    if (eq <= 0) continue
    const name = pair.slice(0, eq).trim()
    const value = pair.slice(eq + 1).trim() // кавычки не снимаем: как и браузер, возвращаем значение серверу как есть
    let path = '/'
    let expires: number | null = null
    for (const attr of attrs) {
      const [k, ...rest] = attr.trim().split('=')
      const v = rest.join('=').trim()
      const key = k.toLowerCase()
      if (key === 'path' && v) path = v
      else if (key === 'max-age' && v !== '') expires = now + Number(v) * 1000
      else if (key === 'expires' && expires === null) {
        const t = Date.parse(v)
        if (!Number.isNaN(t)) expires = t
      }
    }
    if (!value || (expires !== null && expires <= now)) jar.delete(name) // удаление cookie сервером
    else jar.set(name, { value, path, expires })
  }
}

/** Заголовок Cookie для запроса по этому пути — только живые cookie с подходящим Path. */
export function cookieHeader(path: string, now = Date.now()): string | undefined {
  const parts: string[] = []
  for (const [name, c] of jar) {
    if (c.expires !== null && c.expires <= now) {
      jar.delete(name)
      continue
    }
    if (path === c.path || path.startsWith(c.path.endsWith('/') ? c.path : `${c.path}/`) || c.path === '/') {
      parts.push(`${name}=${c.value}`)
    }
  }
  return parts.length ? parts.join('; ') : undefined
}

export const hasCookie = (name: string) => jar.has(name)
export const dropCookie = (name: string) => void jar.delete(name)
export const clearCookies = () => jar.clear()
