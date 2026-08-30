# AI Video Platform — convenience tasks
# Override with e.g. `make PORT=9000 run`

PYTHON ?= python3
VENV ?= .venv
PY := $(VENV)/bin/python
PIP := $(VENV)/bin/pip
PORT ?= 8000

.PHONY: setup dev test prod cleanup db-init

setup: ## Create venv + install deps + prepare .env
	$(PYTHON) -m venv $(VENV)
	$(PIP) install -U pip
	$(PIP) install -r requirements.txt
	@if [ ! -f .env ]; then cp .env.example .env; echo "Created .env"; fi

dev: ## Run the Flask dev server
	FLASK_ENV=development FLASK_DEBUG=1 APP_HOST=0.0.0.0 APP_PORT=$(PORT) $(PY) run.py

prod: ## Run gunicorn (production)
	APP_HOST=0.0.0.0 APP_PORT=$(PORT) $(VENV)/bin/gunicorn -c gunicorn.conf.py wsgi:app

test: ## Run pytest
	$(PY) -m pytest -v

db-init: ## Create PostgreSQL role/database
	bash scripts/init_db.sh

cleanup: ## Remove venv + logs (local only)
	rm -rf $(VENV) logs instance
