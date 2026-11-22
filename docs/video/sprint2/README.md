# Видео Спринта 2 (П9): запись стенда и монтаж

Итог — `docs/video/demo_sprint2.mp4` (1920×1080, ~2,5 мин, субтитры вшиты, без звука).

Что внутри: сайт-стенд (лендинг, сценарий Артёма с перехватом, «Перевод отменён», «Безопасный выход»), панель «Что видит банк» со стоимостью кейса, приложение в рамках телефонов (Android — APK, iPhone — веб-версия `/app/`; записано в браузере в размере телефона, нативные сборки не снимались), защита данных: четыре схемы из `docs/security/schemes/` (по воркшопу Академии «Защита данных», 20.11) с плашками статей законов и итоги проверок.

## Как пересобрать

Нужны Python 3.9+, `pip install playwright imageio-ffmpeg pillow`, `python -m playwright install chromium`. Рабочая папка `W` — вне репозитория (там будут кадры и cookie входа).

```bash
export EVIDENCE=$(pwd)/docs/video/chat_evidence.png   # «скриншот переписки» для «Безопасного выхода»
cp docs/video/sprint2/*.py $W/ && cp -r docs/video/sprint2/comp $W/
# шрифты и знак — из сборки фронтенда
mkdir -p $W/comp/fonts && cp frontend/dist/assets/{manrope,unbounded}-{cyrillic,latin}-*-normal-*.woff2 $W/comp/fonts/
mkdir -p $W/comp/schemes && cp docs/security/schemes/*.png $W/comp/schemes/   # схемы воркшопа «Защита данных»
cp frontend/public/favicon.svg $W/comp/mark.svg && cp frontend/public/brand/nexus-horizontal-on-dark.png $W/comp/nexus.png
cd $W
python login.py $W/state.json                   # окно браузера: человек сам входит на стенд, сохраняется только cookie
python rec_site.py $W $W/raw_site               # сайт: лендинг + сценарий Артёма (журнал событий — в meta.json)
python rec_app.py $W scenario $W/raw_app_scenario
python rec_app.py $W shield $W/raw_app_shield
python rec_bank.py $W $W/raw_bank && cp raw_bank/details.png comp/bank.png
python render.py $W stills $W/stills 20,52,80   # пробные кадры
python render.py $W video $W/demo_sprint2.mp4   # полный рендер, ~10–15 мин
rm $W/state.json                                # cookie стенда не храним
```

Монтаж — `comp/index.html`: функция `render(t)` рисует кадр в момент `t`, `render.py` снимает кадры через CDP и отдаёт их ffmpeg. Тайминги склеек (`SITE_SCN`, `APP_A`…), зумы на окна (`ZOOMS`) и тексты субтитров (`SUBS`) — в начале скрипта страницы; времена окон берутся из `meta.json` записи. Если сценарий на стенде изменится — перезаписать клипы и сверить тайминги по журналу событий.

Статьи законов в кадре — по `docs/security/legal.md`: 161-ФЗ ч. 3.6 ст. 8, 115-ФЗ ст. 7 п. 6, 152-ФЗ ч. 3 ст. 6, ч. 1 ст. 9, ч. 3.1 ст. 21; ст. 187 УК РФ (с 16 лет) — по `content/legal.json`.

Числа в кадре: 376 тестов и 52 утверждения — `docs/sprint2/progress.md`; 10 603 ₽ / 150 ₽ — N-C10, N-C11 в `docs/business/numbers.md`.
