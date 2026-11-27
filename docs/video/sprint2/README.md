# Видео Спринта 2 (П9): запись стенда и монтаж

Итог — `docs/video/demo_sprint2.mp4` (1920×1080, 3:10, субтитры вшиты; звук — только приветствие Снежи на 0:14).

Что внутри (версия 25.11, стенд на коммите f0b536a — тот же код, историю переписали при переносе в shotmee/nexus_sprint2): приветствие Снежи — видео со звуком `docs/brand/mascot/snezha_greeting.mp4` и карточки «Снежа ведёт подростка»; тур Снежи по кабинету; субтитры с иконкой Снежи там, где действует она. Дальше — сайт-стенд (лендинг с комиксом про Снежу, сценарий Артёма с перехватом, «Перевод отменён», «Безопасный выход»), панель «Что видит банк» со стоимостью кейса, приложение в рамках телефонов (Android — APK, iPhone — веб-версия `/app/`; записано в браузере в размере телефона, нативные сборки не снимались), защита данных: четыре схемы из `docs/security/schemes/` (по воркшопу Академии «Защита данных», 20.11) с плашками статей законов и итоги проверок.

## Как пересобрать

Нужны Python 3.9+, `pip install playwright imageio-ffmpeg pillow`, ffmpeg; браузер — установленный Microsoft Edge (`channel="msedge"` в скриптах; без Edge — убрать channel и `python -m playwright install chromium`). Рабочая папка `W` — вне репозитория (там будут кадры и cookie входа).

```bash
export EVIDENCE=$(pwd)/docs/video/chat_evidence.png   # «скриншот переписки» для «Безопасного выхода»
cp docs/video/sprint2/*.py $W/ && cp -r docs/video/sprint2/comp $W/
# шрифты и знак — из сборки фронтенда
mkdir -p $W/comp/fonts && cp frontend/dist/assets/{manrope,unbounded}-{cyrillic,latin}-*-normal-*.woff2 $W/comp/fonts/
mkdir -p $W/comp/schemes && cp docs/security/schemes/*.png $W/comp/schemes/   # схемы воркшопа «Защита данных»
cp frontend/public/favicon.svg $W/comp/mark.svg && cp frontend/public/brand/nexus-horizontal-on-dark.png $W/comp/nexus.png
cd $W
python login.py $W/state.json                   # окно браузера: человек сам входит на стенд, сохраняется только cookie
# запись идёт под отдельным логином: перед записью прогресс Артёма у него сбрасывается, тур Снежи показывается заново
python rec_site.py $W $W/raw_site               # сайт: лендинг + сценарий Артёма (журнал событий — в meta.json)
python rec_app.py $W scenario $W/raw_app_scenario
python rec_app.py $W shield $W/raw_app_shield
python rec_bank.py $W $W/raw_bank && cp raw_bank/details.png comp/bank.png
python render.py $W stills $W/stills 20,52,80   # пробные кадры
# кадры приветствия Снежи (30 к/с) + meta.json для монтажа
mkdir -p $W/raw_greet/frames && ffmpeg -i <репо>/docs/brand/mascot/snezha_greeting.mp4 -vf fps=30 -q:v 3 $W/raw_greet/frames/%06d.jpg
python -c "import json,os;fs=sorted(os.listdir('raw_greet/frames'));json.dump({'frames':[[i/30,'frames/'+f] for i,f in enumerate(fs)],'events':[]},open('raw_greet/meta.json','w'))"
mkdir -p $W/comp/mascot && cp frontend/src/assets/mascot/*.png frontend/src/assets/snezha-icon.webp $W/comp/mascot/
python render.py $W video $W/demo_silent.mp4    # полный рендер без звука, ~8–15 мин
# звук приветствия: начало = window.GREET_AT в comp/index.html (сейчас 14,35 с)
ffmpeg -i $W/demo_silent.mp4 -i <репо>/docs/brand/mascot/snezha_greeting.mp4 -filter_complex "[1:a]adelay=14350|14350,apad[a]" -map 0:v -map "[a]" -c:v copy -c:a aac -b:a 128k -shortest $W/demo_sprint2.mp4
rm $W/state.json                                # cookie стенда не храним
```

Монтаж — `comp/index.html`: функция `render(t)` рисует кадр в момент `t`, `render.py` снимает кадры через CDP и отдаёт их ffmpeg. Тайминги склеек (`SITE_SCN`, `APP_A`…), зумы на окна (`ZOOMS`) и тексты субтитров (`SUBS`) — в начале скрипта страницы; времена окон берутся из `meta.json` записи. Если сценарий на стенде изменится — перезаписать клипы и сверить тайминги по журналу событий.

Статьи законов в кадре — по `docs/security/legal.md`: 161-ФЗ ч. 3.6 ст. 8, 115-ФЗ ст. 7 п. 6, 152-ФЗ ч. 3 ст. 6, ч. 1 ст. 9, ч. 3.1 ст. 21; ст. 187 УК РФ (с 16 лет) — по `content/legal.json`.

Числа в кадре: 411 тестов и 52 утверждения — `docs/sprint2/progress.md`; 10 603 ₽ / 150 ₽ — N-C10, N-C11 в `docs/business/numbers.md`.

Расхождение: в кадре «52 утверждения: 42 проверены тестом, 10 — мера в контуре банка» — подсчёт из первого монтажа 22.11, до C66; при пересъёмке 25.11 карточку не обновили. В реестре [`claims.md`](../../security/claims.md) сейчас 53: 43 ✅ и 10 🏦 (`progress.md`); кадр не переснимали.
