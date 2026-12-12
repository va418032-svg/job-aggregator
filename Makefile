.PHONY: install init parse run worker test lint format

install:
	uv sync

init:
	uv run python -m app.cli init-db

parse:
	uv run python -m app.cli parse

run:
	uv run uvicorn app.main:app --reload

worker:
	uv run python -m app.worker

test:
	uv run pytest -q

lint:
	uv run ruff check .
	uv run ruff format --check .

format:
	uv run ruff check . --fix
	uv run ruff format .
