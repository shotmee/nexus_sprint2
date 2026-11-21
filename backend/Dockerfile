FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    EASYOCR_MODULE_PATH=/opt/easyocr \
    AUDIT_PATH=/var/lib/start-audit/audit.jsonl
WORKDIR /srv
# Исправления безопасности базового образа и свежие pip/setuptools/wheel (Trivy, Б7: были HIGH в zlib, wheel, jaraco.context)
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir -U pip setuptools wheel
COPY requirements.txt requirements-ocr.txt ./
RUN pip install --no-cache-dir -r requirements.txt
# Распознавание скриншотов в Щите (≈1 ГБ): docker compose build --build-arg WITH_OCR=1 backend
ARG WITH_OCR=0
RUN if [ "$WITH_OCR" = "1" ]; then pip install --no-cache-dir -r requirements-ocr.txt \
    && python -c "import easyocr; easyocr.Reader(['ru','en'], gpu=False, verbose=False)"; fi
COPY app ./app
COPY tests ./tests
# Процесс приложения — не root (docs/security/claims.md, C36): системный пользователь без shell, код и модели
# только для чтения. Каталоги EasyOCR создаём заранее — без root он не сможет создать их при старте
RUN useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin app \
    && mkdir -p /opt/easyocr/model /opt/easyocr/user_network \
    && chown -R root:root /srv /opt/easyocr && chmod -R a+rX /srv /opt/easyocr \
    && mkdir -p /var/lib/start-audit && chown app /var/lib/start-audit && chmod 700 /var/lib/start-audit
# Журнал действий (Б6, C32): единственный каталог, куда процесс может писать; в prod — отдельный том
USER app
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
