# People's Priorities

People's Priorities is an AI-powered Constituency Development Ranking Platform designed to aggregate, translate, cluster, and prioritize multilingual citizen complaints for MPs and administrative staff.

## Installation

Make sure you have `uv` installed, then run:

```bash
uv sync
```

## Running the Web Admin Dashboard

To run the interactive web admin dashboard:

```bash
uv run uvicorn src.main:app --reload
```

## Running the Telegram Bot

To launch the intake bot:

```bash
uv run python src/bot.py
```

## Seeding Mock Grievances

To seed the database with mock Varanasi district data:

```bash
uv run python scripts/load_data.py
```
