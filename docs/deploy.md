# Деплой закрытого стенда

Стенд стоит на нашем сервере, и смотреть его могут только те, кому команда выдала логин: жюри и мы сами. Весь сайт закрыт входом. Без него nginx не отдаёт ни страниц, ни статики, ни API, открыта только страница входа. Что именно защищено и чем это проверено — [`docs/security/claims.md`](security/claims.md).

`docker compose -f docker-compose.prod.yml up -d --build` поднимает базу, бэкенд и nginx. Наружу открыт только nginx. Без `.env` с паролем базы, пользователями и ключом подписи стенд не стартует — так и задумано.

## Что нужно
- VPS у российского провайдера (Selectel, Timeweb Cloud, Yandex Cloud, VK Cloud): **2 vCPU, 4 ГБ RAM, 20 ГБ диска**, Ubuntu 22.04/24.04.
  С распознаванием скриншотов (`WITH_OCR=1`) — 4 ГБ RAM минимум и ещё ~2 ГБ диска.
- **Домен — нужен.** Пароль на вход идёт по сети, поэтому стенду нужен HTTPS, а сертификат выдаётся на домен. Подойдёт любой дешёвый домен или поддомен, у которого A-запись указывает на IP сервера.

## Шаги

```bash
# 1. Docker и Caddy (Caddy сам получит и будет продлевать сертификат)
curl -fsSL https://get.docker.com | sh
sudo apt install -y caddy

# 2. Код — ровно тот тег, который сдаём (менять стенд после дедлайна нельзя, п. 5.9.2 Правил).
#    Если репозиторий приватный — на сервер deploy key только на чтение (GitHub → Settings → Deploy keys).
#    Наш стенд выложен архивом без .git в /opt/start — как его обновлять, см. «Обновить стенд» ниже
git clone https://github.com/shotmee/nexus_sprint2.git start && cd start
git checkout sprint-2          # или нужная ветка, пока тега нет

# 3. Секреты — в .env (в git он не попадает)
cp .env.example .env
docker build -t start-backend backend
#    Логины — не словарные: не просто jury, а jury-<случайный суффикс> (строчные латинские буквы, цифры, «-», «_», «.»).
#    После 30 неудачных входов в один логин со всех IP за 15 минут вход в него закрывается на 30 минут даже с верным паролем (C57),
#    поэтому угадываемый логин посторонний может заблокировать.
docker run --rm -it start-backend python -m app.security.users add jury-<суффикс> --generate
#   → в консоли пароль (покажется один раз — сразу передайте жюри) и строка jury-<суффикс>=scrypt:...
docker run --rm -it start-backend python -m app.security.users add <логин> --generate  # по логину на каждого из команды
docker run --rm start-backend python -m app.security.users secret                   # AUTH_SECRET=...
docker run --rm start-backend python -m app.security.users secret                   # ещё раз — значение для AUDIT_KEY
openssl rand -hex 24                                                                  # пароль базы
nano .env
#   POSTGRES_PASSWORD=<openssl rand -hex 24>
#   SITE_USERS=jury-<суффикс>=scrypt:...,<логин1>=scrypt:...,<логин2>=scrypt:...
#   AUTH_SECRET=<из команды secret>
#   AUDIT_KEY=<из второго запуска secret — ключ журнала действий, C32>
#   BIND=127.0.0.1
#   PORT=8080
chmod 600 .env
# по желанию, только для демо на синтетике: LLM_PROVIDER=gigachat и GIGACHAT_CREDENTIALS=<ключ> — облачный API,
# не для контура банка (там — LLM_PROVIDER=ollama или без LLM), см. docs/security/claims.md, C22
# без LLM всё работает на шаблонах

# 4. Запуск: nginx слушает только localhost:8080, наружу — HTTPS через Caddy
docker compose -f docker-compose.prod.yml up -d --build
# header -Server: наружу не видно, на чём работает стенд (Caddy и nginx)
printf 'start.example.ru {
	header -Server
	reverse_proxy localhost:8080 {
		header_down -Server
	}
}
' | sudo tee /etc/caddy/Caddyfile
sudo systemctl reload caddy

# 5. Файрвол: снаружи только SSH и HTTPS (и 80 — Caddy нужен для выпуска сертификата)
sudo ufw allow OpenSSH && sudo ufw allow 80,443/tcp && sudo ufw enable

# 6. SSH — только по ключу: пароли root подбирают боты (на нашем стенде — 37 попыток за первые сутки)
printf 'PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin prohibit-password
MaxAuthTries 3
' \n  | sudo tee /etc/ssh/sshd_config.d/00-hardening.conf && sudo sshd -t && sudo systemctl reload ssh
```

Сайт: `https://start.example.ru/` → страница входа → после входа — демо.

### Проверка после запуска
```bash
curl -s https://start.example.ru/api/health                   # {"status":"ok"} — открыто, для мониторинга
curl -s -o /dev/null -w "%{http_code}\n" https://start.example.ru/         # 302 — на страницу входа
curl -s -o /dev/null -w "%{http_code}\n" https://start.example.ru/api/personas   # 401 — без входа данных нет
curl -sI https://start.example.ru/login.html | grep -i content-security-policy  # заголовки безопасности на месте
docker compose -f docker-compose.prod.yml exec backend python -m app.services.audit verify   # «OK: N записей, цепочка цела»
```
И руками: открыть сайт в режиме инкогнито и с телефона, войти логином жюри, пройти все 5 сценариев.

### Если домена нет совсем
Только для короткой проверки, не для жюри: в `.env` поставить `COOKIE_SECURE=false`, `BIND=0.0.0.0`, `PORT=80` и открыть `http://<IP>/`. Пароль в этом режиме идёт открытым текстом.

## Пользователи
- **У каждого свой логин**: один для жюри и по одному на каждого из команды. Общий логин не заводим: с ним нельзя понять, кто входил, и нельзя забрать доступ у одного человека.
- Добавить: `docker run --rm -it start-backend python -m app.security.users add <логин> --generate`, дописать строку в `SITE_USERS` через запятую, затем `docker compose -f docker-compose.prod.yml up -d`.
- Забрать доступ или сменить пароль: убрать или заменить строку в `SITE_USERS` и перезапустить бэкенд. Все выданные этому логину входы сразу перестают работать.
- Вход живёт 12 часов (`AUTH_TTL_HOURS`). Подбор пароля: после 10 ошибок с одного IP (или 30 в один логин со всех IP) за 15 минут вход закрывается на 30 минут от последней ошибки, даже с верным паролем — как требует ГОСТ Р 57580.1, РД.11 (C57). Срок — `LOGIN_LOCKOUT_MINUTES`, по умолчанию 30; блокировки живут в памяти бэкенда, и перезапуск их снимает — так можно открыть вход жюри, если его заблокировали по ошибке.
- Пароль жюри передаём в той же форме, где сдаём ссылку на стенд, а не в публичном README.

## Обслуживание
- Логи: `docker compose -f docker-compose.prod.yml logs -f backend`. Номера карт, телефоны и другие ПДн в логах маскируются (C50). Хранится не больше 3 файлов по 10 МБ на сервис, старые удаляются (C62).
- Журнал действий (C32): `audit.jsonl` в томе `audit`. Только тип события, герой, уровень риска и код действия, без текста, имён и сумм; каждая строка подписана HMAC вместе с подписью предыдущей. Проверка — `docker compose -f docker-compose.prod.yml exec backend python -m app.services.audit verify`. Ключ `AUDIT_KEY` не меняем, пока журнал нужен: со старым ключом записи после смены не проверятся.
- Резервных копий нет: на стенде только синтетика, после сброса или пересоздания базы она заново собирается из `content/`.
- Обновить — раздел [«Обновить стенд»](#обновить-стенд) ниже.
- Веб-версия мобильного приложения для iPhone (`/app/`) собирается вместе с фронтендом из `mobile/` — нужен Docker
  Compose 2.17+ (`additional_contexts`); проверить версию: `docker compose version`. Первая сборка дольше на несколько
  минут: `npm ci` и `expo export`. Открывается по `https://<стенд>/app/` после входа; на iPhone — «Поделиться» →
  «На экран „Домой“» (`mobile/README.md`).
- Состояние банка (операции, XP, цели) хранится в PostgreSQL и переживает перезапуск. Шаг сценария, сессии героев и счётчики лимитов живут в памяти: после перезапуска фронт сам откроет сессию героя заново, а вход на стенд сохраняется (cookie подписана `AUTH_SECRET`).
- Один процесс бэкенда (`--workers 1`) — намеренно: аккаунты, сессии и лимиты держатся в памяти процесса, SSE сценариев тоже.

## Обновить стенд

На нашем стенде (`nexus-start.ru`) код лежит в `/opt/start` **архивом, а не git-клоном**: `git pull` там не работает. Какой коммит выложен — в файле `/opt/start/DEPLOYED_COMMIT` («ветка коммит дата»). Каталог должен остаться `/opt/start`: от его имени Compose берёт имя проекта `start`, а к нему привязаны тома `start_pgdata` (база) и `start_audit` (журнал действий, C32). Вход на сервер — `ssh root@<IP сервера>`, только по ключу.

**1. Локально, из клона репозитория** — архив нужного коммита. Перед сдачей вместо `origin/main` — тег `sprint-2`. Папку `apk/` не берём: стенду она не нужна, а архив без неё вдвое меньше.

```bash
git fetch origin
REF=origin/main                               # или sprint-2
C=$(git rev-parse --short "$REF^{commit}")
git archive --format=tar.gz -o start-$C.tar.gz "$REF" -- . ':(exclude)apk'
scp start-$C.tar.gz root@<IP сервера>:/root/
```

**2. На сервере** — новый каталог рядом со старым, `.env` из старого (в архиве и в git его нет), старый каталог остаётся для отката.

```bash
C=<тот же коммит>
mkdir /opt/start.new && tar xzf /root/start-$C.tar.gz -C /opt/start.new
cp -p /opt/start/.env /opt/start.new/.env     # -p сохраняет права 600
echo "main $C $(date +%F)" > /opt/start.new/DEPLOYED_COMMIT
OLD=$(awk '{print $2}' /opt/start/DEPLOYED_COMMIT)
mv /opt/start /opt/start.prev-$OLD && mv /opt/start.new /opt/start
cd /opt/start
nohup sh -c 'docker compose -f docker-compose.prod.yml build \
  && docker compose -f docker-compose.prod.yml up -d && echo "=== DONE"' > /root/deploy-$C.log 2>&1 < /dev/null &
tail -f /root/deploy-$C.log                   # ждать «=== DONE»; Ctrl+C сборку не останавливает
```

- **Почему `nohup`.** Сервер рвёт долгие SSH-сессии, а сборка долгая: если поменялись `backend/requirements.txt` или кэш сборки очищен, `pip install` качает пакеты заново (на сервере ~150 КБ/с, 22.11 сборка шла 30 минут). Под `nohup` сборка переживает обрыв соединения — лог можно открыть заново.
- **Простой — секунды.** Пока идёт `build`, работают старые контейнеры; `up -d` пересоздаёт бэкенд и фронт примерно за 15 секунд. Входы на стенд сохраняются (cookie подписана `AUTH_SECRET`), сессии героев и счётчики лимитов сбрасываются — фронт откроет сессию героя заново сам.
- **После обновления** — команды из [«Проверка после запуска»](#проверка-после-запуска) и вход логином жюри руками. Архив удалить: `rm /root/start-$C.tar.gz`.
- **Откат**, если новая версия не работает:
  ```bash
  mv /opt/start /opt/start.bad && mv /opt/start.prev-<старый коммит> /opt/start
  cd /opt/start && docker compose -f docker-compose.prod.yml up -d --build
  ```
  Старые `/opt/start.prev-*` удаляем, когда новая версия проверена: на диске сервера 14 ГБ.

## Что защищено (кратко)
| Слой | Что | Где |
|---|---|---|
| Вход | Логин и пароль (хэш scrypt), cookie HttpOnly + Secure + SameSite=Strict с подписью, защита от подбора | `backend/app/security/auth.py` |
| nginx | Без входа — только страница входа; CSP без внешних доменов, запрет фреймов, HSTS и др.; лимит частоты по IP; процесс не от root | `frontend/nginx.conf` (собирается `frontend/gen_nginx.py`) |
| Данные героя | Только с сессией этого героя; чужой герой — отказ | `backend/app/security/access.py` |
| Вход в API | Лимиты длины текста, картинок и сумм; 413 на огромные запросы; без Swagger в prod | `backend/app/schemas.py`, `backend/app/main.py` |
| LLM | ПДн маскируются до отправки; ответ с чужими контактами, успокаиванием, выдуманными числами и законами отбрасывается | `backend/app/services/pii.py`, `llm_guard.py` |
| Контейнеры | Не от root, без лишних привилегий; база и бэкенд не видны снаружи | `docker-compose.prod.yml`, Dockerfile |
| Журнал действий | Цепочка HMAC: правку, удаление, вставку и перестановку строк видно; без текста, имён и сумм | `backend/app/services/audit.py`, тесты S18–S20 |

## Перед сдачей
- [ ] Стенд открывается по HTTPS-ссылке в режиме инкогнито и с телефона; без входа видна только страница входа
- [ ] Логин жюри работает, все 5 сценариев проходят до конца
- [ ] На сервере — тот же коммит, что в теге `sprint-2`: `cat /opt/start/DEPLOYED_COMMIT` и `git rev-parse --short 'sprint-2^{commit}'` совпадают
- [ ] `.env` только на сервере, права 600; пароль жюри — только в форме сдачи
- [ ] Стенд не трогаем после дедлайна до конца оценки
- [ ] Владелец стенда — Даша: принимает сигнал о проблеме, может остановить стенд, после оценки отзывает логин жюри и удаляет стенд ([`security/schemes.md`](security/schemes.md), раздел 13)

## После оценки
Временный доступ заканчивается вместе с задачей, а не «когда вспомним» ([`security/schemes.md`](security/schemes.md), раздел 11, случай 3).
1. Убрать логин жюри из `SITE_USERS` и перезапустить бэкенд: все входы жюри сразу перестают работать (C56).
2. Когда стенд больше не нужен: `docker compose -f docker-compose.prod.yml down -v` (контейнеры и том базы), удалить `.env` и сам сервер у провайдера; если домен больше не нужен — убрать A-запись.
3. Отозвать deploy key в настройках репозитория, если он выдавался.
