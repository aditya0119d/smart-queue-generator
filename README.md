# Smart Queue & Token Generator

A full-stack queue management application for hospitals, clinics, banks, government
offices, and service counters. It provides token generation, operator controls,
public queue displays, service history, analytics, and CSV exports.

## Features

- Generate categorized daily tokens
- Show estimated queue position and wait time on customer tickets, operator
  dashboard, and public display. Time estimates use today's service average,
  falling back to the last 30 days; they remain unavailable until service data exists.
- Call the next waiting customer
- Mark tokens served, skipped, or cancelled
- View the currently serving token and upcoming queue
- Auto-refreshing public display
- Date-filtered, day-grouped service history
- Daily, category, and hourly analytics
- Average service-time tracking
- Reuse PostgreSQL connections and batch queue/analytics polling queries
- CSV export
- `/health` endpoint reports database connectivity

## Setup

1. Create a PostgreSQL database.
2. Copy `.env.example` to `.env`.
3. Set `DATABASE_URL` and `SECRET_KEY`.
4. Install dependencies:

   ```powershell
   python -m pip install -r requirements.txt
   ```

5. Start the Flask application:

   ```powershell
   python app.py
   ```

Open `http://localhost:5000`.

## Deploy on Vercel

The Flask application is compatible with Vercel Python serverless functions.

1. Push the project to GitHub.
2. Import the repository in Vercel.
3. Add `DATABASE_URL` and `SECRET_KEY` in **Project Settings > Environment Variables**.
4. Use the PostgreSQL connection string from a hosted PostgreSQL provider.
5. Deploy. Vercel uses [vercel.json](vercel.json) and [app.py](app.py).