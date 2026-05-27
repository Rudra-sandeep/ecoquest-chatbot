# EcoQuest Beta

EcoQuest is an LLM-first educational chatbot for renewable energy learning tracks.
The current beta emphasizes production-style business logic:
- deterministic progression rules,
- strict answer-based advancement,
- module revision queues,
- recap and hint coaching commands,
- user-scoped session progress.

## Project Structure

```text
ecoquest/
  backend/
    app/                 # FastAPI app entrypoint and orchestrated chat API
    utils/               # DB, intent, LLM, and config helpers
    tests/               # business-logic test suite
  frontend-react/        # React + Vite client
  knowledge_base/        # course JSON content
  data/                  # SQLite runtime data
  legacy/frontend-streamlit/  # deprecated Streamlit UI (archived)
docs/
  ARCHITECTURE.md
scripts/
  dev.sh
```

## Quick Start

### Option A: Local Dev (recommended)

```bash
make dev
```

### Option B: Manual Local Dev

Backend:
```bash
cd ecoquest/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Frontend:
```bash
cd ecoquest/frontend-react
npm install
VITE_API_URL=http://localhost:8000 npm run dev -- --host 0.0.0.0 --port 5173
```

### Option C: Docker Compose

```bash
docker-compose up --build -d
docker-compose logs -f
```

## Beta Chat Commands

- `start solar`
- `start wind`
- `start hydro`
- `switch <topic>`
- `recap`
- `hint`
- `retry`
- `reset module`
- `reset track`

## Quality Commands

```bash
make test
make build
```

## API (Core)

- `POST /api/v1/chat/message` - single orchestration endpoint
- `GET /api/v1/topics` - supported topics
- `GET /api/v1/progress/{topic}` - user progress snapshot
- `POST /api/v1/progress/reset` - module/track reset

