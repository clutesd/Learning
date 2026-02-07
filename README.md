# Belief Drift Lab

Belief Drift Lab is a local-first Streamlit app for tracking how beliefs and confidence shift over time. It schedules daily prompts, captures ratings, and visualizes drift, volatility, and calibration insights — all stored locally in SQLite.

## Features
- Daily prompts with rotating framings (neutral, authoritative, emotional, skeptical)
- Belief and confidence sliders plus optional notes
- Experiment builder with scheduling and framing plans
- Insights dashboard: drift, volatility, calibration gap, CSV export
- Local-only storage with SQLite
- Seed data loader

## Project Structure
```
app.py
belief_drift/
  __init__.py
  db.py
  models.py
  scheduler.py
  framings.py
  analysis.py
  charts.py
data/
  seed_experiments.json
```

## Setup
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Usage
1. Open the app and create or load seed experiments.
2. Add claims or use the starter set.
3. Visit the Home tab daily to submit responses.
4. Review drift and volatility in the Insights tab.

## Screenshots
- Home / Today view: _(add screenshot)_
- Insights view: _(add screenshot)_

## Notes
- Data is stored locally in `belief_drift.db`.
- No external services are used.
