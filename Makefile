# AudioForge — commandes de développement (Linux / macOS / WSL ; voir README pour Windows)

.DEFAULT_GOAL := help
PYTHON ?= python3
VENV    = backend/.venv
BIN     = $(VENV)/bin

.PHONY: help install install-backend install-frontend voices dev dev-backend dev-frontend \
        test lint format docker-up clean

help: ## Affiche cette aide
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'

install: install-backend install-frontend ## Installe backend + frontend

install-backend: ## Crée le venv Python et installe les dépendances
	cd backend && $(PYTHON) -m venv .venv
	$(BIN)/pip install --upgrade pip
	cd backend && .venv/bin/pip install -e ".[dev]"

install-frontend: ## Installe les dépendances Node
	cd frontend && npm install

voices: ## Télécharge les voix Piper par défaut (fr_FR-siwis-medium, en_US-lessac-medium)
	$(BIN)/python backend/scripts/download_voices.py

dev: ## Démarre backend (:8000) + frontend (:3000) ensemble
	$(MAKE) -j2 dev-backend dev-frontend

dev-backend: ## Démarre l'API FastAPI en mode reload
	cd backend && .venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

dev-frontend: ## Démarre Next.js en mode dev
	cd frontend && npm run dev

test: ## Lance les tests backend (pytest, sans modèles réels)
	cd backend && .venv/bin/pytest

lint: ## Lint backend (ruff) + frontend (eslint)
	cd backend && .venv/bin/ruff check app tests scripts && .venv/bin/ruff format --check app tests scripts
	cd frontend && npm run lint

format: ## Formate le code (ruff format + prettier)
	cd backend && .venv/bin/ruff format app tests scripts && .venv/bin/ruff check --fix app tests scripts
	cd frontend && npm run format

docker-up: ## Build + démarre via Docker Compose
	docker compose up --build

clean: ## Supprime les artefacts générés (audio, caches)
	rm -rf storage backend/.pytest_cache backend/.ruff_cache frontend/.next
