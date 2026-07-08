# People's Priorities

**AI-Powered Constituency Development Ranking Platform**

---

### 🌐 Live Platform & Testing Links

| Component | Link | Description |
| :--- | :--- | :--- |
| 📊 **Admin Web Dashboard** | [Live Site](https://peoples-priorities-135654230689.us-central1.run.app) | Real-time map, prioritizations, AI justifications, and dynamic weight-tuner. |
| 📢 **Citizen Grievance Channel** | [Join Telegram Channel](https://t.me/+VKhF9DgMNigzOTQ1) | Open channel for citizens to post text, photos, or voice notes (the bot replies in thread). |

---

People's Priorities is an AI-powered Constituency Development Ranking Platform designed to aggregate, translate, cluster, and prioritize multilingual citizen complaints for MPs and administrative staff using the power of `gemini-3.1-flash-lite`.

## Installation

Make sure you have `uv` installed, then run:

```bash
uv sync
```

## Running the Web Admin Dashboard Locally

To run the interactive web admin dashboard:

```bash
uv run uvicorn src.main:app --reload
```

## Running the Telegram Bot locally (Polling Mode)

To launch the intake bot:

```bash
uv run python src/bot.py
```

## Seeding Mock Grievances

To seed the database with mock South Delhi district data (using SQLite by default):

```bash
uv run python scripts/load_data.py
```
