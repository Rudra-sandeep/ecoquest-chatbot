# EcoQuest Architecture

## Stack
- Backend: FastAPI + SQLAlchemy (SQLite by default)
- Frontend: React + Vite + Tailwind
- AI: LLM-first orchestration with deterministic fallback paths

## Backend Layout
- `ecoquest/backend/app/main.py`: FastAPI app bootstrap and middleware
- `ecoquest/backend/app/routes.py`: API route definitions (`/api/v1/*`)
- `ecoquest/backend/app/chat_service.py`: orchestration/business-logic engine
- `ecoquest/backend/app/schemas.py`: request contracts
- `ecoquest/backend/main.py`: compatibility shim (`from app.main import app`)
- `ecoquest/backend/utils/`: persistence, intent, LLM, and config helpers
- `ecoquest/backend/tests/`: business-logic tests

## Core API
- `POST /api/v1/chat/message`: single orchestration endpoint for commands, quiz flow, and coaching
- `GET /api/v1/progress/{topic}`: user/topic state
- `POST /api/v1/progress/reset`: module/track resets
- `GET /api/v1/topics`: supported topic list from knowledge base

## State and Business Logic
- Deterministic state transitions are enforced server-side.
- Advancement only occurs when answer evaluation is correct.
- Revision queue is lesson-scoped (`module:lesson`) and must clear before final completion.
