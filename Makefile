.PHONY: help install run test lint format docker clean

help:
	@echo "Available targets:"
	@echo "  make install  - Install dependencies using uv"
	@echo "  make run      - Run OrderLens FastAPI server on http://localhost:8000"
	@echo "  make test     - Run pytest unit and evaluation test suite"
	@echo "  make lint     - Run ruff linter and mypy type checker"
	@echo "  make format   - Format code using ruff"
	@echo "  make docker   - Build production Docker image"
	@echo "  make clean    - Remove build artifacts and caches"

install:
	uv sync --extra dev

run:
	uv run uvicorn orderlens.main:app --host 127.0.0.1 --port 8000 --reload

test:
	uv run pytest -v -s

lint:
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy src

format:
	uv run ruff check --fix .
	uv run ruff format .

docker:
	docker build -t orderlens:latest .

clean:
	rm -rf .pytest_cache .ruff_cache .mypy_cache build dist *.egg-info orderlens.db
