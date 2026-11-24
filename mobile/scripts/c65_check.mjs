#!/usr/bin/env node
/*
 * C65 — клиентская половина утверждения, чёрным ящиком на веб-версии мобильного приложения
 * (docs/security/claims.md, раздел 4а; серверная половина — backend/tests/test_security_c65.py).
 *
 * Что проверяет. Скрипт смотрит на приложение только снаружи: что видно на экране, какие запросы уходят
 * из браузера (адрес, заголовки, тело, кадры WebSocket) и что лежит в хранилищах браузера. Код приложения
 * (mobile/src) и собранный бандл он не читает.
 *   P1  Пароль уходит только один раз — в теле POST /api/auth/login, ни в адресе, ни в других запросах.
 *   P2  Пароль не сохраняется: его нет (ни как есть, ни в URL-, JSON-, base64- или hex-виде) в localStorage,
 *       sessionStorage, IndexedDB, Cache Storage, cookie — после входа, после операций, после перезапуска.
 *   P3  Cookie входа и сессий героев недоступны JS (HttpOnly; на вебе браузер не отдаёт Set-Cookie, поэтому
 *       они в хранилище cookie браузера — оговорка утверждения), их значения не копируются в хранилища.
 *   P4  После перезапуска поле пароля пустое; после «Выйти со стенда» cookie входа удалена, нужен пароль.
 *   M1  Баланс на экране — серверный: деньги, зачисленные в обход приложения, видны после его операции.
 *   M2  Приложение не отправляет баланс, операции, риск или статус — только поля операций из контракта.
 *   A1  Все запросы к /api/ — из контракта docs/api.md (тот же API, что у сайта).
 *   S1  Щит в режиме «Стенд»: после «Проверить» вердикт на экране, а текст переписки не уходит ни в один
 *       запрос; /api/shield/check не вызывается. То же для сообщения из переписки сценария («Проверить в Щите»).
 *   S2  Щит в режиме «Демо без сети»: то же.
 *   B1  Снежа: в history каждого POST /api/assistant/chat — только прежние реплики клиента (ровно то, что раньше
 *       ушло в message) и прежние ответы сервера (ровно reply из ответов); приветствие приложения с именем
 *       героя и другие его подсказки с именами в запросы не попадают.
 *   G1  За входом стенда (эмуляция auth_request из frontend/nginx.conf) веб-версия без входа уводит на
 *       страницу входа, а после входа на сайт открывается без пароля в приложении.
 *   C1  CSP: страницы /app/ отдаются с CSP и заголовками из frontend/nginx.conf (location /app/, nonce —
 *       одноразовый, как $request_id); нарушений CSP за весь прогон — 0.
 *   X1  Ни одного запроса за пределы 127.0.0.1 (такие запросы скрипт обрывает и перечисляет).
 *
 * Чего чёрным ящиком в браузере не проверить: что в нативном приложении (APK, Expo Go) cookie живут только
 * в памяти до закрытия — в браузере платформа сама хранит cookie, это и есть оговорка утверждения.
 *
 * Как устроено. Скрипт сам поднимает:
 *   - бэкенд (uvicorn) с SITE_AUTH=true и новым пользователем (python -m app.security.users add … --generate),
 *     PERSIST_STATE=false, LLM_PROVIDER=none — на 127.0.0.1:${C65_BACKEND_PORT:-8101};
 *   - маленький «стенд» на Node: собранная веб-версия по /app/ с заголовками из frontend/nginx.conf (location /app/
 *     и location ~ ^/app/(_expo|assets)/, nonce в CSP и подстановка __CSP_NONCE__ — как sub_filter), /api/ —
 *     прокси на бэкенд. Два порта: ${C65_PORT:-8102} — с проверкой входа (как auth_request: /api/auth/check,
 *     без входа — 302 на /login.html), ${C65_PORT+1} — без неё, чтобы дойти до формы пароля в самом приложении;
 *   - headless Edge или Chrome через puppeteer-core.
 * В конце всё останавливает; отчёт (report.json) и снимки экранов — в папке C65_OUT.
 *
 * Запуск (Windows, Git Bash; npm-команды — в копии mobile/ вне OneDrive):
 *   1) Собрать веб-версию так же, как стенд:
 *        cd <копия mobile> && MSYS_NO_PATHCONV=1 EXPO_WEB_BASE_URL=/app npx expo export --platform web --output-dir <dist>
 *   2) Нужен puppeteer-core (npm i puppeteer-core в любой папке) и Edge или Chrome. Скрипт ищет puppeteer-core
 *      в PUPPETEER_DIR, в текущей папке, рядом с собой и в mobile/ репозитория — проще всего запускать из папки,
 *      где он установлен:
 *        cd <папка с node_modules/puppeteer-core> && \
 *        C65_DIST=<dist> C65_PYTHON=<python из venv бэкенда> node <репозиторий>/mobile/scripts/c65_check.mjs
 *   Переменные: C65_DIST (обязательно), C65_PYTHON (по умолчанию python), C65_REPO (по умолчанию — два уровня
 *   выше скрипта), C65_BROWSER (по умолчанию Edge в Program Files (x86)), C65_OUT (по умолчанию папка во временной),
 *   C65_BACKEND_PORT (8101), C65_PORT (8102 и 8103), PUPPETEER_DIR.
 *   Код выхода: 0 — все проверки прошли, 1 — есть FAIL, 2 — не удалось провести проверку (окружение или интерфейс).
 */
import { spawn, spawnSync } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import http from 'node:http';
import { createRequire } from 'node:module';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

// ------------------------------------------------------------------ настройки

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url));
const REPO = path.resolve(process.env.C65_REPO || path.join(SCRIPT_DIR, '..', '..'));
const DIST = process.env.C65_DIST ? path.resolve(process.env.C65_DIST) : null;
const PYTHON = process.env.C65_PYTHON || 'python';
const BROWSER = process.env.C65_BROWSER || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';
const BACKEND_PORT = Number(process.env.C65_BACKEND_PORT || 8101);
const GATE_PORT = Number(process.env.C65_PORT || 8102);
const OPEN_PORT = GATE_PORT + 1;
const OUT = path.resolve(process.env.C65_OUT || path.join(os.tmpdir(), `c65_check_${Date.now()}`));
const LOGIN = 'c65check';

function fatal(message) {
  console.error(`C65: ${message}`);
  process.exit(2);
}

if (!DIST || !fs.existsSync(path.join(DIST, 'index.html'))) fatal('укажите C65_DIST — папку собранной веб-версии (expo export)');
for (const p of ['backend/app', 'frontend/nginx.conf', 'docs/api.md', 'content/personas.json']) {
  if (!fs.existsSync(path.join(REPO, p))) fatal(`в C65_REPO=${REPO} нет ${p}`);
}
if (!fs.existsSync(BROWSER)) fatal(`нет браузера ${BROWSER} — укажите C65_BROWSER`);
fs.mkdirSync(OUT, { recursive: true });

async function loadPuppeteer() {
  const dirs = [process.env.PUPPETEER_DIR, process.cwd(), SCRIPT_DIR, path.join(REPO, 'mobile')].filter(Boolean);
  for (const dir of dirs) {
    try {
      const resolved = createRequire(path.join(dir, 'noop.js')).resolve('puppeteer-core');
      return (await import(pathToFileURL(resolved).href)).default;
    } catch {
      /* следующая папка */
    }
  }
  return fatal(`не найден puppeteer-core (искали в ${dirs.join(', ')}) — задайте PUPPETEER_DIR`);
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const norm = (s) => String(s).replace(/[\s\u00a0\u202f\u2009]+/g, ' ').trim();

// ------------------------------------------------------------------ результаты

const results = [];
function record(id, title, ok, details = '') {
  const status = ok === null ? 'НЕ ПРОВЕРЕНО' : ok ? 'PASS' : 'FAIL';
  results.push({ id, title, status, details });
  console.log(`${status.padEnd(12)} ${id}  ${title}${details ? `\n             ${String(details).replace(/\n/g, '\n             ')}` : ''}`);
}

// ------------------------------------------------------------------ бэкенд

const backendEnv = {
  ...process.env,
  PYTHONIOENCODING: 'utf-8',
  PERSIST_STATE: 'false',
  LLM_PROVIDER: 'none',
  COOKIE_SECURE: 'false',
  NO_PROXY: '*',
};

function createUser() {
  const out = spawnSync(PYTHON, ['-m', 'app.security.users', 'add', LOGIN, '--generate'], {
    cwd: path.join(REPO, 'backend'), env: { ...backendEnv, SITE_AUTH: 'false' }, encoding: 'utf8', input: '',
  });
  if (out.status !== 0) fatal(`не удалось создать пользователя: ${out.stderr || out.error}`);
  const entry = out.stdout.split(/\r?\n/).find((l) => l.startsWith(`${LOGIN}=scrypt:`));
  const line = out.stderr.split(/\r?\n/).find((l) => l.includes(LOGIN));
  const password = line && line.trim().split(/\s+/).pop();
  if (!entry || !password) fatal('не удалось разобрать вывод python -m app.security.users');
  return { entry: entry.trim(), password };
}

async function startBackend(siteUsers) {
  const log = fs.openSync(path.join(OUT, 'backend.log'), 'w');
  const child = spawn(PYTHON, ['-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', String(BACKEND_PORT)], {
    cwd: path.join(REPO, 'backend'),
    env: { ...backendEnv, SITE_AUTH: 'true', SITE_USERS: siteUsers, AUTH_SECRET: crypto.randomBytes(32).toString('hex') },
    stdio: ['ignore', log, log],
  });
  const deadline = Date.now() + 60_000;
  while (Date.now() < deadline) {
    if (child.exitCode !== null) fatal(`бэкенд завершился, см. ${path.join(OUT, 'backend.log')}`);
    try {
      const r = await fetch(`http://127.0.0.1:${BACKEND_PORT}/api/health`);
      if (r.ok) return child;
    } catch {
      /* ещё не поднялся */
    }
    await sleep(300);
  }
  child.kill();
  return fatal(`бэкенд не ответил на /api/health за 60 с (порт ${BACKEND_PORT} занят?)`);
}

// Клиент API в обход приложения (Node fetch, без Origin): деньги «за спиной» приложения
async function apiClient(password) {
  const jar = new Map();
  async function call(method, url, body) {
    const headers = { 'Content-Type': 'application/json' };
    if (jar.size) headers.Cookie = [...jar].map(([k, v]) => `${k}=${v}`).join('; ');
    const r = await fetch(`http://127.0.0.1:${BACKEND_PORT}${url}`, { method, headers, body: body ? JSON.stringify(body) : undefined });
    for (const raw of r.headers.getSetCookie()) {
      const [pair] = raw.split(';');
      const i = pair.indexOf('=');
      jar.set(pair.slice(0, i).trim(), pair.slice(i + 1));
    }
    const text = await r.text();
    return { status: r.status, json: text ? JSON.parse(text) : null };
  }
  const login = await call('POST', '/api/auth/login', { username: LOGIN, password });
  if (login.status !== 200) fatal(`клиент API не вошёл: ${login.status}`);
  return call;
}

// ------------------------------------------------------------------ «стенд»: /app/ с заголовками nginx.conf, /api/ — прокси

const NGINX = fs.readFileSync(path.join(REPO, 'frontend', 'nginx.conf'), 'utf8').replace(/#[^\n]*/g, '');

function nginxBlock(header) {
  const i = NGINX.indexOf(header);
  if (i < 0) fatal(`в frontend/nginx.conf нет «${header}»`);
  let depth = 0;
  let j = NGINX.indexOf('{', i);
  const start = j + 1;
  for (; j < NGINX.length; j++) {
    if (NGINX[j] === '{') depth++;
    if (NGINX[j] === '}' && --depth === 0) break;
  }
  return NGINX.slice(start, j);
}

const headersOf = (block) => [...block.matchAll(/add_header\s+(\S+)\s+"([^"]*)"/g)].map((m) => [m[1], m[2]]);
const APP_PAGE = nginxBlock('location /app/ {');
const APP_PAGE_HEADERS = headersOf(APP_PAGE);
const APP_STATIC_HEADERS = headersOf(nginxBlock('location ~ ^/app/(_expo|assets)/ {'));
const SUB_FILTER = APP_PAGE.match(/sub_filter\s+'([^']+)'\s+'([^']+)'/);
const NGINX_CSP = Object.fromEntries(APP_PAGE_HEADERS)['Content-Security-Policy'];
if (!NGINX_CSP || !SUB_FILTER) fatal('в location /app/ нет CSP или sub_filter');
const TYPES = { '.js': 'text/javascript', '.css': 'text/css', '.html': 'text/html; charset=utf-8', '.json': 'application/json',
  '.png': 'image/png', '.ico': 'image/x-icon', '.ttf': 'font/ttf', '.svg': 'image/svg+xml', '.jpg': 'image/jpeg', '.webp': 'image/webp' };
const servedPages = []; // {url, csp, nonce}

function proxyApi(req, res) {
  const up = http.request({ host: '127.0.0.1', port: BACKEND_PORT, method: req.method, path: req.url, headers: req.headers }, (r) => {
    res.writeHead(r.statusCode, r.headers);
    r.pipe(res);
  });
  up.on('error', (e) => { res.writeHead(502); res.end(String(e)); });
  req.pipe(up);
}

function authCheck(cookie) {
  return new Promise((resolve) => {
    const r = http.request({ host: '127.0.0.1', port: BACKEND_PORT, method: 'GET', path: '/api/auth/check', headers: { cookie: cookie || '' } },
      (resp) => { resp.resume(); resolve(resp.statusCode); });
    r.on('error', () => resolve(502));
    r.end();
  });
}

function serveApp(req, res) {
  const pathname = decodeURIComponent(new URL(req.url, 'http://x').pathname);
  if (pathname === '/app') { res.writeHead(301, { Location: '/app/' }); res.end(); return; }
  const isStatic = /^\/app\/(_expo|assets)\//.test(pathname);
  let file = path.resolve(DIST, pathname.slice('/app/'.length) || 'index.html');
  const exists = file.startsWith(DIST) && fs.existsSync(file) && fs.statSync(file).isFile();
  if (!exists) {
    if (isStatic) { res.writeHead(404); res.end(); return; }
    file = path.join(DIST, 'index.html'); // try_files $uri /app/index.html
  }
  const nonce = crypto.randomUUID().replaceAll('-', ''); // как $request_id: 32 hex-символа на каждый ответ
  const headers = { 'Content-Type': TYPES[path.extname(file)] || 'application/octet-stream' };
  for (const [k, v] of isStatic ? APP_STATIC_HEADERS : APP_PAGE_HEADERS) headers[k] = v.replaceAll('$request_id', nonce);
  let data = fs.readFileSync(file);
  if (!isStatic && file.endsWith('.html')) {
    data = Buffer.from(data.toString('utf8').replace(SUB_FILTER[1], nonce)); // sub_filter, sub_filter_once on
    servedPages.push({ url: req.url, csp: headers['Content-Security-Policy'], nonce, nonceInPage: data.includes(nonce) });
  }
  res.writeHead(200, headers);
  res.end(data);
}

const LOGIN_PAGE = '<!doctype html><meta charset="utf-8"><title>вход (заглушка проверки C65)</title><p>страница входа стенда</p>';

function standServer(gate) {
  return http.createServer(async (req, res) => {
    const url = req.url;
    if (url.startsWith('/api/')) return proxyApi(req, res);
    if (url === '/app' || url.startsWith('/app/') || url.startsWith('/app?')) {
      if (gate && (await authCheck(req.headers.cookie)) !== 204) {
        res.writeHead(302, { Location: `/login.html?next=${url}` }); // error_page 401 = @login
        res.end();
        return undefined;
      }
      return serveApp(req, res);
    }
    if (url.startsWith('/login.html')) { res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' }); res.end(LOGIN_PAGE); return undefined; }
    res.writeHead(404);
    res.end();
    return undefined;
  });
}

function listen(server, port) {
  return new Promise((resolve, reject) => {
    server.once('error', (e) => reject(new Error(`порт ${port}: ${e.message}`)));
    server.listen(port, '127.0.0.1', resolve);
  });
}

// ------------------------------------------------------------------ контракт API (docs/api.md)

function contract() {
  const rows = [];
  for (const line of fs.readFileSync(path.join(REPO, 'docs', 'api.md'), 'utf8').split(/\r?\n/)) {
    const m = line.match(/^\|\s*(GET|POST|DELETE|PUT|PATCH)\s*\|\s*`?(\/api\/[^\s|`]+)`?\s*\|/);
    if (m) rows.push({ method: m[1], re: new RegExp(`^${m[2].replace(/\{[^}]+\}/g, '[^/]+').replace(/\?.*$/, '')}$`), raw: `${m[1]} ${m[2]}` });
  }
  return rows;
}

// ------------------------------------------------------------------ имена из синтетических данных (для Снежи)

function names() {
  const load = (p) => JSON.parse(fs.readFileSync(path.join(REPO, 'content', p), 'utf8'));
  const out = new Set();
  const personas = load('personas.json');
  for (const p of personas) {
    out.add(p.name);
    for (const t of p.history || []) {
      const m = String(t.counterparty || '').match(/^([А-ЯЁ][а-яё]+) (?:\(друг\)|[А-ЯЁ]\.)$/);
      if (m) out.add(m[1]);
    }
  }
  for (const f of fs.readdirSync(path.join(REPO, 'content', 'scenarios'))) {
    for (const step of load(path.join('scenarios', f)).steps || []) {
      for (const e of step.bank_events || []) {
        const m = String(e.counterparty || '').match(/^([А-ЯЁ][а-яё]+) [А-ЯЁ]\.$/);
        if (m) out.add(m[1]);
      }
    }
  }
  return [...out];
}

// ------------------------------------------------------------------ браузер: запись запросов, хранилища, интерфейс

function secretVariants(secret) {
  const b = Buffer.from(secret, 'utf8');
  return [...new Set([secret, encodeURIComponent(secret), JSON.stringify(secret).slice(1, -1), b.toString('base64'),
    b.toString('base64').replace(/=+$/, ''), b.toString('base64url'), b.toString('hex'), secret.toLowerCase()])];
}

const containsSecret = (text, secret) => secretVariants(secret).some((v) => String(text).includes(v));

class Recorder {
  constructor() {
    this.requests = [];
    this.external = [];
    this.frames = [];
    this.csp = [];
    this.chat = []; // {message, history, reply, suggestions}
    this.workers = [];
  }

  async attach(page, label) {
    await page.exposeFunction('__c65csp', (v) => this.csp.push(`${label}: ${v}`));
    await page.evaluateOnNewDocument(() => {
      document.addEventListener('securitypolicyviolation', (e) => {
        window.__c65csp(`${e.violatedDirective} ${e.blockedURI} ${e.sourceFile || ''}:${e.lineNumber || ''}`);
      });
    });
    await page.setRequestInterception(true);
    page.on('request', (req) => {
      const url = req.url();
      if (url.startsWith('data:') || url.startsWith('blob:')) { req.continue(); return; }
      const entry = { phase: this.phase, method: req.method(), url, headers: req.headers(), body: req.postData() || '' };
      if (new URL(url).hostname !== '127.0.0.1') {
        this.external.push(entry);
        req.abort('blockedbyclient');
        return;
      }
      this.requests.push(entry);
      req.continue();
    });
    page.on('response', async (resp) => {
      const req = resp.request();
      if (req.method() === 'POST' && new URL(resp.url()).pathname === '/api/assistant/chat') {
        try {
          const sent = JSON.parse(req.postData() || '{}');
          const got = await resp.json();
          this.chat.push({ message: sent.message, history: sent.history || [], reply: got.reply, suggestions: got.suggestions || [], status: resp.status() });
        } catch (e) {
          this.chat.push({ error: String(e) });
        }
      }
    });
    page.on('console', (m) => {
      if (m.type() === 'error' && /Content Security Policy/i.test(m.text())) this.csp.push(`${label}: ${m.text().slice(0, 300)}`);
    });
    page.on('workercreated', (w) => this.workers.push(`${label}: ${w.url()}`));
    const cdp = await page.createCDPSession();
    await cdp.send('Network.enable');
    cdp.on('Network.webSocketFrameSent', (e) => this.frames.push({ phase: this.phase, data: e.response.payloadData }));
    cdp.on('Network.webSocketCreated', (e) => this.frames.push({ phase: this.phase, data: `[WebSocket ${e.url}]` }));
  }

  // всё, что ушло из браузера: адрес, заголовки, тело, кадры WebSocket
  outgoing(filter = () => true) {
    return [
      ...this.requests.filter(filter).map((r) => ({ where: `${r.method} ${r.url}`, text: `${r.url}\n${JSON.stringify(r.headers)}\n${r.body}` })),
      ...this.external.filter(filter).map((r) => ({ where: `${r.method} ${r.url} (внешний)`, text: `${r.url}\n${r.body}` })),
      ...this.frames.filter(filter).map((f) => ({ where: 'WebSocket', text: f.data })),
    ];
  }
}

async function storageDump(page) {
  const web = await page.evaluate(async () => {
    const dump = (s) => Object.fromEntries(Array.from({ length: s.length }, (_, i) => [s.key(i), s.getItem(s.key(i))]));
    const idb = {};
    for (const { name } of (await indexedDB.databases?.()) || []) {
      idb[name] = await new Promise((resolve) => {
        const req = indexedDB.open(name);
        req.onerror = () => resolve('ошибка открытия');
        req.onsuccess = () => {
          const db = req.result;
          const stores = [...db.objectStoreNames];
          const out = {};
          if (!stores.length) { db.close(); resolve(out); return; }
          const tx = db.transaction(stores, 'readonly');
          let left = stores.length;
          for (const s of stores) {
            const all = tx.objectStore(s).getAll();
            all.onsuccess = () => { out[s] = all.result; if (--left === 0) { db.close(); resolve(out); } };
            all.onerror = () => { out[s] = 'ошибка'; if (--left === 0) { db.close(); resolve(out); } };
          }
        };
      });
    }
    const cache = {};
    for (const key of (await self.caches?.keys()) || []) {
      const c = await caches.open(key);
      cache[key] = [];
      for (const req of await c.keys()) cache[key].push([req.url, await (await c.match(req)).text()]);
    }
    const sw = navigator.serviceWorker ? (await navigator.serviceWorker.getRegistrations()).map((r) => r.scope) : [];
    return { localStorage: dump(localStorage), sessionStorage: dump(sessionStorage), indexedDB: idb, cacheStorage: cache,
      documentCookie: document.cookie, url: location.href, serviceWorkers: sw };
  });
  const cdp = await page.createCDPSession();
  const { cookies } = await cdp.send('Network.getAllCookies');
  await cdp.detach();
  web.browserCookies = cookies.filter((c) => c.domain === '127.0.0.1')
    .map((c) => ({ name: c.name, value: c.value, path: c.path, httpOnly: c.httpOnly, session: c.session, sameSite: c.sameSite }));
  return web;
}

function ui(page, shotPrefix) {
  let shots = 0;
  const api = {
    async find(text, { exact = true } = {}) {
      return page.evaluate((text, exact) => {
        const n = (s) => s.replace(/[\s\u00a0\u202f\u2009]+/g, ' ').trim();
        const q = n(text);
        const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
        const out = [];
        let node;
        while ((node = w.nextNode())) {
          const t = n(node.textContent);
          if (!(exact ? t === q : t.includes(q))) continue;
          const el = node.parentElement;
          let r = el.getBoundingClientRect();
          if (!r.width || !r.height) continue;
          const cs = getComputedStyle(el);
          if (cs.visibility === 'hidden' || cs.opacity === '0') continue;
          if (r.top < 0 || r.bottom > innerHeight) { el.scrollIntoView({ block: 'center' }); r = el.getBoundingClientRect(); }
          out.push([r.x + r.width / 2, r.y + r.height / 2]);
        }
        return out;
      }, text, exact);
    },
    async has(text, opts) {
      return (await api.find(text, opts)).length > 0;
    },
    async wait(text, { timeout = 15_000, exact = true } = {}) {
      const deadline = Date.now() + timeout;
      while (Date.now() < deadline) {
        if (await api.has(text, { exact })) return true;
        await sleep(250);
      }
      throw new Error(`на экране нет «${text}» (${page.url()})`);
    },
    async click(text, { timeout = 15_000, exact = true } = {}) {
      const deadline = Date.now() + timeout;
      while (Date.now() < deadline) {
        const found = await api.find(text, { exact });
        if (found.length) {
          await sleep(150);
          const [again] = await api.find(text, { exact });
          const [x, y] = again || found[0];
          await page.mouse.click(x, y);
          return;
        }
        await sleep(250);
      }
      throw new Error(`не нашлась кнопка «${text}» (${page.url()})`);
    },
    async type(selector, text) {
      const el = await page.waitForSelector(selector, { visible: true, timeout: 15_000 });
      await el.click({ clickCount: 3 });
      await el.type(text, { delay: 5 });
    },
    async text() {
      return norm(await page.evaluate(() => document.body.innerText));
    },
    async shot(name) {
      shots += 1;
      const file = path.join(OUT, `${shotPrefix}-${String(shots).padStart(2, '0')}-${name}.png`);
      await page.screenshot({ path: file }).catch(() => {});
      return file;
    },
  };
  return api;
}

async function waitFor(predicate, timeout = 15_000) {
  const deadline = Date.now() + timeout;
  while (Date.now() < deadline) {
    if (predicate()) return true;
    await sleep(200);
  }
  return false;
}

// ------------------------------------------------------------------ сценарий проверки

async function main() {
  console.log(`C65: репозиторий ${REPO}\nC65: веб-версия ${DIST}\nC65: отчёт и снимки — ${OUT}\n`);
  const puppeteer = await loadPuppeteer();
  const { entry, password } = createUser();
  const contractRows = contract();
  const allNames = names();
  const procs = { backend: null, servers: [], browser: null };
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'c65-profile-'));

  try {
    procs.backend = await startBackend(entry);
    for (const [gate, port] of [[true, GATE_PORT], [false, OPEN_PORT]]) {
      const s = standServer(gate);
      await listen(s, port);
      procs.servers.push(s);
    }
    procs.browser = await puppeteer.launch({
      executablePath: BROWSER,
      headless: true,
      userDataDir: profile,
      defaultViewport: { width: 430, height: 900 },
      args: ['--no-first-run', '--no-default-browser-check', '--disable-sync', '--disable-background-networking',
        '--disable-component-update', '--disable-features=msEdgeShopping,EdgeCollections,msUndersideButton'],
    });

    const rec = new Recorder();
    const OPEN = `http://127.0.0.1:${OPEN_PORT}`;
    const GATE = `http://127.0.0.1:${GATE_PORT}`;

    // ============================ 1. Режим «Стенд» с паролем в самом приложении
    const ctxA = await procs.browser.createBrowserContext();
    const page = await ctxA.newPage();
    await rec.attach(page, 'стенд');
    const u = ui(page, 'a');
    const storageSnapshots = [];
    const snapStorage = async (label) => storageSnapshots.push({ label, dump: await storageDump(page) });

    rec.phase = 'вход';
    await page.goto(`${OPEN}/app/`, { waitUntil: 'networkidle0' });
    await u.type('input[placeholder="Логин от стенда"]', LOGIN);
    await u.type('input[placeholder="Пароль от стенда"]', password);
    await u.shot('форма-входа');
    await u.click('Войти на стенд');
    await u.wait('Выберите героя', { timeout: 20_000 });
    await snapStorage('после входа');

    // ---------- M1/M2: деньги меняет сервер, экран показывает серверный баланс
    rec.phase = 'деньги';
    await u.click('Играть за Артёма');
    await u.wait('Пополнить', { timeout: 20_000 });
    const api = await apiClient(password);
    await api('POST', '/api/session', { persona_id: 'artem' });
    const behind = await api('POST', '/api/payments/topup', { persona_id: 'artem', sender: 'Папа', amount: 777 });
    await u.click('Пополнить');
    await u.wait('Пополнить счёт');
    await u.click('Мама');
    await u.click('500 ₽');
    await u.click('Зачислить 500 ₽');
    const topupSeen = await waitFor(() => rec.requests.some((r) => r.url.endsWith('/api/payments/topup')), 15_000);
    await u.wait('Пополнить', { timeout: 15_000 });
    await sleep(2500);
    const server = await api('GET', '/api/personas/artem');
    const serverBalance = server.json.balance;
    const shown = `${Math.round(serverBalance).toLocaleString('ru-RU').replace(/\s/g, ' ')} ₽`;
    const screen = await u.text();
    await u.shot('после-пополнения');
    record('M1', 'Баланс на экране — серверный (включает 777 ₽, зачисленные в обход приложения)',
      behind.status === 200 && topupSeen && screen.includes(norm(shown)),
      `сервер: ${serverBalance} ₽; на экране ищем «${shown}»: ${screen.includes(norm(shown)) ? 'есть' : 'нет'}`);
    await snapStorage('после операции');

    // ---------- S1: Щит в режиме «Стенд»
    rec.phase = 'щит-стенд';
    const marker = `МАРКЕР-C65-${crypto.randomBytes(4).toString('hex')}`;
    const shieldText = `Привет! Подработка без опыта: прими перевод на свою карту и переведи дальше, 10% оставь себе. Пиши куратору ${marker}`;
    await u.click('Забота');
    await u.click('Проверить сообщение на вербовку и мошенничество');
    await u.type('textarea', shieldText);
    await u.click('Проверить');
    await u.wait('Риск:', { exact: false });
    const verdictStand = (await u.text()).match(/Риск: \S+/)?.[0];
    await u.shot('щит-стенд');
    await sleep(3000);
    await page.goBack();
    await sleep(1500);
    await snapStorage('после Щита (стенд)');

    // Каждая следующая часть начинается с нового запуска приложения: в режиме «Стенд» вход уже есть
    // (cookie браузера), экран «Вход» предлагает «Продолжить»
    const freshStand = async () => {
      await page.goto(`${OPEN}/app/`, { waitUntil: 'networkidle0' });
      await u.click('Продолжить', { timeout: 20_000 });
      await u.click('Играть за Артёма', { timeout: 20_000 });
      await u.wait('Пополнить', { timeout: 20_000 });
      await sleep(1000);
    };
    const startScenario = async () => {
      await u.click('Перехват перевода и безопасный выход', { exact: false });
      await waitFor(() => rec.requests.some((r) => r.phase === rec.phase && r.url.endsWith('/api/demo/artem/reset')), 15_000);
    };

    // ---------- S1б: сообщение из переписки сценария — «Проверить сообщение в Щите»
    rec.phase = 'щит-переписка';
    let scenarioShield = null;
    try {
      await freshStand();
      await startScenario();
      await u.wait('Весь чат', { exact: false, timeout: 20_000 });
      await sleep(4000); // переписка сценария «печатается» в темпе чтения: ждём первых сообщений
      await u.click('Весь чат', { exact: false, timeout: 20_000 });
      await sleep(4000);
      await u.click('Проверить сообщение в Щите', { timeout: 30_000 });
      const prefilled = await page.$eval('textarea', (t) => t.value);
      await u.click('Проверить');
      await u.wait('Риск:', { exact: false });
      await u.shot('щит-из-переписки');
      scenarioShield = prefilled;
      await sleep(3000);
    } catch (e) {
      scenarioShield = { error: e.message, screen: (await u.text()).slice(-300) };
      await u.shot('щит-из-переписки-ошибка');
    }

    // ---------- B1: Снежа после зачисления по сценарию («Спросить Снежу» в окне банка), затем свои вопросы
    rec.phase = 'снежа';
    let greeting = null;
    try {
      await freshStand();
      await startScenario();
      await u.click('Дальше', { timeout: 40_000 });
      await u.click('Спросить Снежу', { timeout: 40_000 });
      await u.wait('Здравствуйте', { exact: false });
      greeting = (await page.evaluate(() => document.body.innerText)).split('\n').find((l) => l.startsWith('Здравствуйте'));
      await waitFor(() => rec.chat.length >= 1, 15_000);
      const firstSuggestion = rec.chat.at(-1)?.suggestions?.find((x) => x.endsWith('?'));
      if (firstSuggestion) {
        const n = rec.chat.length;
        await u.click(firstSuggestion);
        await waitFor(() => rec.chat.length > n, 15_000);
      }
      for (const q of ['А если меня просят перевести их дальше?', 'Как вернуть деньги правильно?', 'Что будет, если я их потрачу?']) {
        const n = rec.chat.length;
        await u.type('input[placeholder="Задайте вопрос"]', q);
        await page.keyboard.press('Enter');
        await waitFor(() => rec.chat.length > n, 15_000);
      }
      await sleep(1000);
      await u.shot('снежа');
    } catch (e) {
      await u.shot('снежа-ошибка');
      record('B1', 'Снежа: в history — только прежние реплики клиента и ответы сервера', null,
        `интерфейс: ${e.message}; на экране: ${(await u.text()).slice(-300)}`);
    }

    // ---------- перезапуск приложения и выход со стенда
    rec.phase = 'перезапуск';
    await page.goto(`${OPEN}/app/`, { waitUntil: 'networkidle0' });
    const deadline = Date.now() + 20_000;
    while (Date.now() < deadline && !(await u.has('Продолжить')) && !(await page.$('input[placeholder="Пароль от стенда"]'))) await sleep(250);
    await sleep(500);
    const afterRestart = await page.$$eval('input', (els) => els.map((e) => ({ type: e.type, value: e.value })));
    const continueOffered = await u.has('Продолжить');
    await u.shot('после-перезапуска');
    await snapStorage('после перезапуска');
    let loggedOut = { ok: false, details: '' };
    try {
      if (continueOffered) await u.click('Продолжить');
      await u.click('Выйти со стенда', { timeout: 20_000 });
      await sleep(2000);
      await page.goto(`${OPEN}/app/`, { waitUntil: 'networkidle0' });
      await page.waitForSelector('input[placeholder="Пароль от стенда"]', { visible: true, timeout: 20_000 });
      const dump = await storageDump(page);
      const status = await page.evaluate(async () => (await fetch('/api/auth/status')).json());
      const pwdField = await page.$eval('input[placeholder="Пароль от стенда"]', (e) => ({ type: e.type, value: e.value }));
      loggedOut = {
        ok: !dump.browserCookies.some((c) => c.name === 'start_auth') && status.user === null && pwdField.value === '',
        details: `после «Выйти»: cookie браузера: ${dump.browserCookies.map((c) => c.name).join(', ') || 'нет'}; `
          + `/api/auth/status: ${JSON.stringify(status)}; поле пароля видно, значение «${pwdField.value}»`,
      };
      await u.shot('после-выхода');
      storageSnapshots.push({ label: 'после «Выйти»', dump });
    } catch (e) {
      loggedOut = { ok: null, details: `интерфейс: ${e.message}` };
      await u.shot('выход-ошибка');
    }

    // ---------- S2: Щит в режиме «Демо без сети»
    rec.phase = 'щит-без-сети';
    const marker2 = `МАРКЕР-C65-OFFLINE-${crypto.randomBytes(4).toString('hex')}`;
    const shieldText2 = `Здравствуйте, служба безопасности банка. Назовите код из смс, иначе карта будет заблокирована ${marker2}`;
    let verdictOffline = null;
    try {
      await u.click('Играть без сети');
      await u.click('Играть за Артёма', { timeout: 20_000 });
      await u.click('Забота', { timeout: 20_000 });
      await u.click('Проверить сообщение на вербовку и мошенничество');
      await u.type('textarea', shieldText2);
      await u.click('Проверить');
      await u.wait('Риск:', { exact: false });
      verdictOffline = (await u.text()).match(/Риск: \S+/)?.[0];
      await u.shot('щит-без-сети');
      await sleep(3000);
      await page.goBack();
      await sleep(1000);
      await snapStorage('после Щита (без сети)');
    } catch (e) {
      verdictOffline = { error: e.message };
      await u.shot('щит-без-сети-ошибка');
    }
    const offlineApi = rec.requests.filter((r) => r.phase === 'щит-без-сети' && new URL(r.url).pathname.startsWith('/api/'));

    // ============================ 2. За входом стенда (auth_request), как на iPhone
    rec.phase = 'вход-стенда';
    const ctxB = await procs.browser.createBrowserContext();
    const pageB = await ctxB.newPage();
    await rec.attach(pageB, 'auth_request');
    const ub = ui(pageB, 'b');
    let gate = { ok: false, details: '' };
    try {
      const first = await pageB.goto(`${GATE}/app/`, { waitUntil: 'networkidle0' });
      const redirected = new URL(pageB.url());
      const chain = first.request().redirectChain().map((r) => `${r.response()?.status()} ${r.url()}`);
      const login = await pageB.evaluate(async (u, p) => (await fetch('/api/auth/login', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ username: u, password: p }),
      })).status, LOGIN, password);
      await pageB.goto(`${GATE}/app/`, { waitUntil: 'networkidle0' });
      await ub.wait('Вы уже на стенде', { timeout: 20_000 });
      const inputs = await pageB.$$eval('input', (els) => els.map((e) => e.value));
      await ub.click('Продолжить');
      await ub.click('Играть за Артёма', { timeout: 20_000 });
      await ub.wait('Пополнить', { timeout: 20_000 });
      await ub.shot('за-входом');
      gate = {
        ok: redirected.pathname === '/login.html' && redirected.search === '?next=/app/' && login === 200 && inputs.every((v) => v === ''),
        details: `без входа: ${chain.join(' → ')} → ${redirected.pathname}${redirected.search}; вход на сайт: ${login}; `
          + 'экран «Вход» приложения: «Вы уже на стенде» → «Продолжить» без пароля',
      };
    } catch (e) {
      gate = { ok: null, details: `интерфейс: ${e.message}` };
      await ub.shot('за-входом-ошибка');
    }

    // ============================ итоги
    // P1: пароль — только в теле одного POST /api/auth/login (вход на сайт во второй части делает сам скрипт — не в счёт)
    const ownRequests = (r) => r.phase !== 'вход-стенда';
    const withPassword = rec.outgoing(ownRequests).filter((o) => containsSecret(o.text, password));
    const loginPosts = rec.requests.filter((r) => ownRequests(r) && r.method === 'POST' && new URL(r.url).pathname === '/api/auth/login');
    record('P1', 'Пароль уходит только в теле POST /api/auth/login',
      withPassword.length === 1 && loginPosts.length === 1 && containsSecret(loginPosts[0].body, password)
        && !containsSecret(loginPosts[0].url, password),
      `запросов с паролем: ${withPassword.length} — ${withPassword.map((o) => o.where).join(', ')}`);

    // P2: пароль не сохраняется ни в одном хранилище
    const leaks = storageSnapshots.filter((s) => containsSecret(JSON.stringify(s.dump), password)).map((s) => s.label);
    record('P2', 'Пароль не сохраняется в хранилищах браузера (localStorage, sessionStorage, IndexedDB, Cache, cookie)',
      leaks.length === 0, `снимков: ${storageSnapshots.length} (${storageSnapshots.map((s) => s.label).join('; ')})`
        + (leaks.length ? `\nпароль найден: ${leaks.join(', ')}` : ''));

    // P3: cookie входа и сессий — HttpOnly, недоступны JS, не копируются в хранилища
    const cookieIssues = [];
    for (const { label, dump } of storageSnapshots) {
      const ours = dump.browserCookies.filter((c) => c.name === 'start_auth' || c.name.startsWith('start_demo_'));
      for (const c of ours) {
        if (!c.httpOnly) cookieIssues.push(`${label}: ${c.name} без HttpOnly`);
        if (dump.documentCookie.includes(c.name)) cookieIssues.push(`${label}: ${c.name} видна в document.cookie`);
        const stores = JSON.stringify([dump.localStorage, dump.sessionStorage, dump.indexedDB, dump.cacheStorage]);
        if (c.value.length > 8 && stores.includes(c.value)) cookieIssues.push(`${label}: значение ${c.name} скопировано в хранилище`);
      }
    }
    const afterLogin = storageSnapshots[0].dump.browserCookies.map((c) => `${c.name} (HttpOnly=${c.httpOnly}, path=${c.path})`);
    const withHero = storageSnapshots[1].dump.browserCookies.some((c) => c.name === 'start_demo_artem');
    record('P3', 'Cookie входа и сессии героя — HttpOnly, недоступны JS и не копируются в хранилища (на вебе — хранилище cookie браузера)',
      cookieIssues.length === 0 && afterLogin.some((c) => c.startsWith('start_auth')) && withHero,
      [`после входа: ${afterLogin.join(', ')}`, ...cookieIssues].join('\n'));

    const pwdAfterRestart = afterRestart.find((i) => i.type === 'password');
    record('P4', 'Перезапуск: поле пароля пустое; «Выйти со стенда» удаляет cookie входа — снова нужен пароль',
      loggedOut.ok === null ? null : (!pwdAfterRestart || pwdAfterRestart.value === '') && loggedOut.ok,
      `после перезапуска: ${continueOffered ? '«Вы уже на стенде» (cookie браузера)' : 'форма входа'}, поле пароля `
        + `${pwdAfterRestart ? `«${pwdAfterRestart.value}»` : 'скрыто'}; ${loggedOut.details}`);

    // M2: приложение не присылает баланс, операции, риск, статус
    const FORBIDDEN = ['balance', 'new_balance', 'transactions', 'transaction', 'risk', 'score', 'status', 'flagged', 'frozen',
      'intercept', 'xp', 'level', 'saved', 'pushkin_balance', 'is_new_counterparty'];
    const bodyIssues = [];
    const walk = (v, where) => {
      if (Array.isArray(v)) v.forEach((x) => walk(x, where));
      else if (v && typeof v === 'object') {
        for (const [k, x] of Object.entries(v)) {
          if (FORBIDDEN.includes(k)) bodyIssues.push(`${where}: поле «${k}»`);
          walk(x, where);
        }
      }
    };
    for (const r of rec.requests.filter((x) => x.body && new URL(x.url).pathname.startsWith('/api/'))) {
      try { walk(JSON.parse(r.body), `${r.method} ${new URL(r.url).pathname}`); } catch { bodyIssues.push(`${r.url}: тело не JSON`); }
    }
    const topupBodies = rec.requests.filter((r) => r.url.endsWith('/api/payments/topup')).map((r) => JSON.parse(r.body));
    const topupOk = topupBodies.length > 0 && topupBodies.every((b) => Object.keys(b).every((k) => ['persona_id', 'sender', 'amount'].includes(k)));
    record('M2', 'Приложение не отправляет баланс, операции, риск или статус — только поля операций из контракта',
      bodyIssues.length === 0 && topupOk,
      [`пополнение: ${JSON.stringify(topupBodies)}`, ...bodyIssues].join('\n'));

    // A1: все /api-запросы — из контракта
    const apiCalls = [...new Set(rec.requests.filter((r) => new URL(r.url).pathname.startsWith('/api/'))
      .map((r) => `${r.method} ${new URL(r.url).pathname}`))];
    const unknown = apiCalls.filter((c) => {
      const [method, p] = c.split(' ');
      return !contractRows.some((row) => row.method === method && row.re.test(p));
    });
    record('A1', 'Все запросы приложения к /api/ — из контракта docs/api.md (тот же API, что у сайта)', unknown.length === 0,
      `вызовы: ${apiCalls.join(', ')}${unknown.length ? `\nнет в контракте: ${unknown.join(', ')}` : ''}`);

    // S1, S2: Щит
    const shieldCalls = rec.requests.filter((r) => new URL(r.url).pathname === '/api/shield/check');
    const fragments = (text) => [text, ...text.split(/[.!?,:]\s*/).filter((f) => f.length >= 12)];
    const leaked = (text) => rec.outgoing().filter((o) => fragments(text).some((f) => o.text.includes(f)
      || o.text.includes(encodeURIComponent(f)) || o.text.includes(JSON.stringify(f).slice(1, -1))));
    const leakStand = leaked(shieldText);
    record('S1', 'Щит в режиме «Стенд»: вердикт на телефоне, текст переписки не уходит ни в один запрос',
      Boolean(verdictStand) && leakStand.length === 0 && shieldCalls.length === 0,
      `вердикт: ${verdictStand || 'не показан'}; запросов с текстом: ${leakStand.length}; POST /api/shield/check: ${shieldCalls.length}`
        + (leakStand.length ? `\n${leakStand.map((o) => o.where).join('\n')}` : ''));
    if (typeof scenarioShield === 'string') {
      const leakScenario = rec.outgoing().filter((o) => o.text.includes(scenarioShield)
        || o.text.includes(JSON.stringify(scenarioShield).slice(1, -1)));
      record('S1б', 'Щит в режиме «Стенд», сообщение из переписки сценария («Проверить сообщение в Щите»)',
        leakScenario.length === 0 && shieldCalls.length === 0,
        `проверено сообщение: «${scenarioShield}»; запросов с ним: ${leakScenario.length}`
          + (leakScenario.length ? `\n${leakScenario.map((o) => o.where).join('\n')}` : ''));
    } else {
      record('S1б', 'Щит в режиме «Стенд», сообщение из переписки сценария', null,
        `интерфейс: ${scenarioShield?.error}; на экране: ${scenarioShield?.screen}`);
    }
    const leakOffline = leaked(shieldText2);
    record('S2', 'Щит в режиме «Демо без сети»: вердикт на телефоне, текст не уходит ни в один запрос',
      typeof verdictOffline === 'string' ? leakOffline.length === 0 && shieldCalls.length === 0 : null,
      typeof verdictOffline === 'string'
        ? `вердикт: ${verdictOffline}; запросов с текстом: ${leakOffline.length}; запросов к /api в этом режиме: `
          + `${offlineApi.length ? offlineApi.map((r) => `${r.method} ${new URL(r.url).pathname}`).join(', ') : 'нет'}`
        : `интерфейс: ${verdictOffline?.error}`);

    // B1: история диалога со Снежей
    if (!results.some((r) => r.id === 'B1')) {
      const issues = [];
      const sentMessages = [];
      const replies = [];
      const chats = rec.chat.filter((c) => !c.error);
      chats.forEach((c, k) => {
        c.history.forEach((h, i) => {
          if (h.role === 'user' && !sentMessages.includes(h.text)) issues.push(`запрос ${k + 1}, history[${i}] (user) — не реплика клиента: «${h.text}»`);
          else if (h.role === 'assistant' && !replies.includes(h.text)) issues.push(`запрос ${k + 1}, history[${i}] (assistant) — не ответ сервера: «${h.text}»`);
          else if (!['user', 'assistant'].includes(h.role)) issues.push(`запрос ${k + 1}, history[${i}]: роль ${h.role}`);
        });
        sentMessages.push(c.message);
        if (c.reply) replies.push(c.reply);
      });
      const bodies = rec.outgoing().map((o) => o.text).join('\n');
      if (greeting && bodies.includes(greeting)) issues.push(`приветствие приложения ушло в запрос: «${greeting}»`);
      const historyText = chats.flatMap((c) => c.history.filter((h) => h.role === 'user').map((h) => h.text)).join('\n');
      const namesInHistory = allNames.filter((n) => historyText.includes(n));
      if (namesInHistory.length) issues.push(`имена в репликах клиента в history: ${namesInHistory.join(', ')}`);
      const longest = Math.max(0, ...chats.map((c) => c.history.length));
      record('B1', 'Снежа: в history — только прежние реплики клиента и ответы сервера, без подсказок приложения с именами',
        chats.length >= 4 && longest >= 6 && issues.length === 0 && Boolean(greeting),
        [`запросов к Снеже: ${chats.length}, самая длинная history: ${longest}; приветствие приложения: «${greeting}»`,
          `сообщения: ${chats.map((c) => `«${c.message}»`).join(', ')}`, ...issues].join('\n'));
    }

    record('G1', 'Веб-версия за входом стенда (эмуляция auth_request из nginx.conf): без входа — страница входа, после входа на сайт — без пароля в приложении',
      gate.ok, gate.details);

    const cspMismatch = servedPages.filter((p) => p.csp !== NGINX_CSP.replaceAll('$request_id', p.nonce) || !p.nonceInPage);
    const nonces = new Set(servedPages.map((p) => p.nonce));
    record('C1', 'CSP из nginx.conf (одноразовый nonce на страницу) — нарушений CSP за прогон нет',
      rec.csp.length === 0 && cspMismatch.length === 0 && nonces.size === servedPages.length && servedPages.length > 0,
      `страниц /app/ отдано: ${servedPages.length}, разных nonce: ${nonces.size}; нарушений CSP: ${rec.csp.length}`
        + (rec.csp.length ? `\n${rec.csp.slice(0, 10).join('\n')}` : ''));

    record('X1', 'Ни одного запроса за пределы 127.0.0.1', rec.external.length === 0,
      rec.external.map((r) => `${r.method} ${r.url}`).join('\n') + (rec.workers.length ? `\nворкеры: ${rec.workers.join(', ')}` : ''));

    fs.writeFileSync(path.join(OUT, 'report.json'), JSON.stringify({
      results, chat: rec.chat, apiCalls, servedPages: servedPages.length, workers: rec.workers,
      requests: rec.requests.map((r) => ({ phase: r.phase, method: r.method, url: r.url, body: containsSecret(r.body, password) ? '<пароль скрыт>' : r.body.slice(0, 2000) })),
    }, null, 1));
  } finally {
    await procs.browser?.close().catch(() => {});
    for (const s of procs.servers) s.close();
    if (procs.backend) {
      procs.backend.kill();
      if (process.platform === 'win32') spawnSync('taskkill', ['/pid', String(procs.backend.pid), '/t', '/f'], { stdio: 'ignore' });
    }
    try {
      fs.rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 500 });
    } catch {
      console.error(`C65: не удалось удалить профиль браузера ${profile}`);
    }
  }

  const failed = results.filter((r) => r.status === 'FAIL');
  const unchecked = results.filter((r) => r.status === 'НЕ ПРОВЕРЕНО');
  console.log(`\nC65: PASS ${results.length - failed.length - unchecked.length}, FAIL ${failed.length}, не проверено ${unchecked.length}. Отчёт: ${path.join(OUT, 'report.json')}`);
  process.exit(failed.length ? 1 : unchecked.length ? 2 : 0);
}

main().catch((e) => {
  console.error(e);
  process.exit(2);
});
