.PHONY: dev test demo backend frontend

ifeq ($(OS),Windows_NT)
  PYTHON := $(CURDIR)/.venv/Scripts/python.exe
  NPM := npm
  SHELL := cmd
  .SHELLFLAGS := /C
else
  PYTHON := $(CURDIR)/.venv/bin/python
  NPM := npm
endif

backend:
	cd backend && "$(PYTHON)" -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

frontend:
	cd frontend && $(NPM) run dev

dev:
	@echo Starting ATLAS backend (:8000) and frontend (:5173)
	$(MAKE) -j2 backend frontend

test:
	cd backend && "$(PYTHON)" -m pytest -q

demo:
	cd backend && "$(PYTHON)" -m app.services.export import ../fixtures/demo_dataset.json
