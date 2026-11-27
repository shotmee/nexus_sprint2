# Сборка презентации Спринта 2

Три версии одной деки в `docs/pitch/`: `Старт_презентация.pptx`, `.pdf` и `.html`. Источник — только pptx, его собирает
скрипт; PDF и HTML делаются из него. После любого изменения деки пересобираем все три файла и прогоняем сверку чисел.

| Файл | Что делает |
|---|---|
| `build_sprint2.py` | pptx на шаблоне организаторов: `template_sprint1.pptx` в этой папке — дека Спринта 1, до 27.11 лежала в корне репозитория. Порядок слайдов — `sprint2_outline.md`, тексты — `sprint2_slides.md`, фразы для выступления — в заметках слайдов. Слайд 20 читает `docs/security/check_report.md` |
| `export_pdf.ps1` | PDF через PowerPoint (COM), шрифты Inter — встроенные в шаблон |
| `pptx2html.py` + `deck_template.html` | Один HTML-файл: те же слайды 1:1, анимации, прогресс по слайдам, таймер с котиком Артёма; шрифты и картинки встроены, интернет не нужен. Только в HTML — Снежа (`SNEZHA` в скрипте): 2D-иконка помощницы на титуле и на слайде «Попробуйте сами», и слайд 2 — видео-приветствие `docs/brand/mascot/snezha_greeting.mp4` на весь слайд, играет со звуком, пока слайд открыт. Поэтому в HTML слайдов на один больше, чем в pptx и PDF |
| `make_qr.py` | QR-код на стенд с иконкой nexus в центре → `docs/pitch/qr_nexus-start.png` (слайд 25 и отдельный файл); сам проверяет, что код читается (OpenCV). Нужны `qrcode[pil]` и `opencv-python-headless` |
| `fetch_fonts.py` | Скачивает Inter с Google Fonts в `fonts.css` для HTML (один раз; файл в репозиторий не кладём) |

Скрипты перенесены из `docs/pitch/deck_build/` Спринта 1 (keshaptisa/vtb). Изменения: у `pptx2html.py` слайд-комикс
с Артёмом необязателен (четвёртый аргумент), `fetch_fonts.py` берёт только Inter.

```bash
pip install python-pptx lxml
python docs/pitch/deck_build/build_sprint2.py                       # → docs/pitch/Старт_презентация.pptx
python docs/business/scripts/check_numbers.py                       # П7: должно быть «Находок: 0»

# PDF (Windows, нужен PowerPoint; пути — полные)
powershell -File docs/pitch/deck_build/export_pdf.ps1 -In <...>\docs\pitch\Старт_презентация.pptx -Out <...>\docs\pitch\Старт_презентация.pdf

# HTML
python docs/pitch/deck_build/fetch_fonts.py fonts.css               # один раз (нет интернета — @font-face можно вырезать из прежнего .html)
python docs/pitch/deck_build/pptx2html.py docs/pitch/Старт_презентация.pptx docs/pitch/Старт_презентация.html fonts.css
```

Если PowerPoint открыт, COM подключается к нему же: экспорт может упасть с 0x80048240 — закройте PowerPoint и повторите.

Перед загрузкой 28.11: прогнать `make security-check` на коммите тега `sprint-2`, пересобрать деку (слайд 20 возьмёт
новые итоги), PDF и HTML, затем `check_numbers.py`.

## HTML: управление

Стрелки, пробел, PageUp/PageDown, Home/End, клик по слайду; F — полный экран; T — старт и пауза таймера; R — сброс;
H — спрятать нижнюю панель (тогда на слайдах видны их номера); ? — подсказка. В адресе: `#5` — открыть 5-й слайд,
`?min=7` — таймер на 7 минут (по умолчанию 6), `?static` — без анимаций.
