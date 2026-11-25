"""Собирает frontend/nginx.conf: структура закрытого стенда + заголовки команды (C36e) дословно в каждом location.

В nginx add_header внутри location отменяет все add_header уровня server, поэтому набор повторяется буквально
(include разборщик тестов C36e не понимает). Набор — в HEADERS ниже; правится здесь, файл пересобирается.
"""
from pathlib import Path

# style-src: свои файлы и <style> с одноразовым nonce ответа ($request_id) — их создаёт react-native-web в веб-версии
# приложения (/app/, mobile/public/nonce.js). unsafe-inline нет ни для скриптов, ни для стилей.
CSP = ("default-src 'self'; script-src 'self' 'sha256-Oi1UemRXi4JF6MKhWo4Wu2F4Ie45H3BbQlQxFYMWjUo='; "
       "style-src 'self' 'nonce-$request_id'; "
       "img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'; "
       "form-action 'self'; frame-ancestors 'none'")
HEADERS = [
    ("Content-Security-Policy", CSP),
    ("X-Content-Type-Options", "nosniff"),
    ("Referrer-Policy", "no-referrer"),
    ("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=()"),
    ("X-Frame-Options", "DENY"),
    ("Cross-Origin-Opener-Policy", "same-origin"),
    ("Cross-Origin-Resource-Policy", "same-origin"),
    # По HTTP браузеры HSTS игнорируют; за Caddy с сертификатом — закрепляют HTTPS на год
    ("Strict-Transport-Security", "max-age=31536000"),
]


def headers(indent: str) -> str:
    return "\n".join(f'{indent}add_header {name} "{value}" always;' for name, value in HEADERS)


CONF = f'''# Продакшен-стенд. Образ nginx-unprivileged: процесс не от root, слушаем 8080 (Dockerfile.prod).
# Файл собирается скриптом frontend/gen_nginx.py (python frontend/gen_nginx.py) — правьте заголовки там.
#
# Весь сайт закрыт входом: перед каждой страницей и файлом статики nginx спрашивает бэкенд
# (/api/auth/check, auth_request). Без входа открыты только страница входа и её файлы.
# API бэкенд проверяет сам (app/main.py), поэтому /api/ проксируется без auth_request.
#
# Заголовки безопасности (docs/security/claims.md, C36). Внешних доменов нет: шрифты — в сборке (C39).
# script-src: хеш — это встроенный скрипт темы в index.html. Изменили скрипт — пересчитайте хеш:
#   python3 -c "import re,hashlib,base64;h=open('dist/index.html').read();[print('sha256-'+base64.b64encode(hashlib.sha256(m.encode()).digest()).decode()) for m in re.findall(r'<script>(.*?)</script>',h,re.S)]"
# Набор повторён в каждом location со своим add_header: add_header внутри location отменяет заголовки уровня server.

# Грубые лимиты частоты по IP; точные, по видам запросов, — в бэкенде (C31)
limit_req_zone $binary_remote_addr zone=login:10m rate=10r/m;
limit_req_zone $binary_remote_addr zone=api:10m rate=30r/s;
limit_req_status 429;

server {{
    listen 8080;
    server_name _;
    root /usr/share/nginx/html;
    server_tokens off;  # не раскрывать версию nginx
    # Редиректы относительные: иначе nginx подставит свой внутренний порт 8080, а за Caddy адрес другой
    absolute_redirect off;
    client_max_body_size 10m;  # скриншоты для Щита и «Безопасного выхода»

    # Настоящий IP клиента, если перед стендом стоит Caddy на этом же сервере (docs/deploy.md).
    # Верим заголовку только от адресов Docker и localhost — снаружи его подделать нельзя.
    set_real_ip_from 127.0.0.1;
    set_real_ip_from 172.16.0.0/12;
    set_real_ip_from 192.168.0.0/16;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

{headers("    ")}

    # Host — только имя или IPv4 и порт. «x?» или «x#» ломают разбор адреса во фреймворке бэкенда,
    # а Host уходит туда как есть ($http_host нужен бэкенду для сверки Origin) — поэтому отсекаем здесь (C60)
    if ($http_host !~ "^[A-Za-z0-9.-]+(:[0-9]{{1,5}})?$") {{
        return 400;
    }}

    # ---------- Проверка входа (внутренний запрос) ----------
    location = /_auth {{
        internal;
        proxy_pass http://backend:8000/api/auth/check;
        proxy_pass_request_body off;
        proxy_set_header Content-Length "";
        proxy_set_header X-Real-IP $remote_addr;
    }}

    location @login {{
        # $request_uri — сырой, без раскодирования: в Location не попадут переводы строк
        return 302 /login.html?next=$request_uri;
    }}

    # ---------- Открыто без входа: только страница входа ----------
    location ~ ^/(login\\.html|login\\.js|login\\.css|login-snezha\\.webp|login-snezha\\.png|theme-init\\.js|favicon\\.svg)$ {{
        add_header Cache-Control "no-cache" always;
{headers("        ")}
        try_files $uri =404;
    }}

    # ---------- API: вход проверяет бэкенд ----------
    location = /api/auth/login {{
        limit_req zone=login burst=5 nodelay;
        proxy_pass http://backend:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $http_host;
        proxy_set_header X-Real-IP $remote_addr;
    }}

    # API и SSE сценариев — на бэкенд; буферизацию выключаем, чтобы события демо приходили сразу
    location /api/ {{
        limit_req zone=api burst=60 nodelay;
        proxy_pass http://backend:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $http_host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_buffering off;
        proxy_read_timeout 1h;
    }}

    # ---------- Всё остальное — только после входа ----------
    location /assets/ {{
        auth_request /_auth;
        error_page 401 = @login;
        add_header Cache-Control "private, max-age=2592000, immutable" always;
{headers("        ")}
    }}

    # ---------- Веб-версия мобильного приложения (/app/, PWA для iPhone) — только после входа ----------
    # Собирается из mobile/ в frontend/Dockerfile.prod. Файлы с хешем в имени кэшируются надолго.
    location = /app {{
        auth_request /_auth;
        error_page 401 = @login;
        return 301 /app/;
    }}

    location ~ ^/app/(_expo|assets)/ {{
        auth_request /_auth;
        error_page 401 = @login;
        add_header Cache-Control "private, max-age=2592000, immutable" always;
{headers("        ")}
    }}

    location /app/ {{
        auth_request /_auth;
        error_page 401 = @login;
        add_header Cache-Control "no-store" always;
{headers("        ")}
        # Одноразовый nonce этого ответа — в <meta name="csp-nonce"> страницы; тот же $request_id стоит в CSP
        sub_filter '__CSP_NONCE__' '$request_id';
        sub_filter_once on;
        try_files $uri /app/index.html;
    }}

    # SPA: /u/artem и другие маршруты отдаёт index.html
    location / {{
        auth_request /_auth;
        error_page 401 = @login;
        add_header Cache-Control "no-store" always;
{headers("        ")}
        try_files $uri /index.html;
    }}
}}
'''

if __name__ == "__main__":
    import sys

    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "nginx.conf"
    target.write_text(CONF, encoding="utf-8", newline="\n")
    print("ok", target)
