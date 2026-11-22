# Команды проекта «Старт». Без make (Windows) — те же команды напрямую, они указаны рядом.
PYTHON ?= python
ARGS ?=

.PHONY: help security-check test numbers

help:
	@echo "make security-check  — проверки защиты данных и отчёт docs/security/check_report.md (Б9)"
	@echo "make test            — все тесты бэкенда"
	@echo "make numbers         — сверка чисел в README, форме и слайдах с реестром (П7)"

# python backend/scripts/security_check.py
# Журнал стенда: AUDIT_KEY=... make security-check ARGS="--journal /var/lib/start-audit/audit.jsonl"
security-check:
	$(PYTHON) backend/scripts/security_check.py $(ARGS)

# cd backend && python -m pytest -q
test:
	cd backend && $(PYTHON) -m pytest -q

# python docs/business/scripts/check_numbers.py
numbers:
	$(PYTHON) docs/business/scripts/check_numbers.py $(ARGS)
