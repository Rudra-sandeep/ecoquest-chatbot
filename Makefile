.PHONY: dev backend frontend test build clean

dev:
	./scripts/dev.sh

backend:
	cd ecoquest/backend && uvicorn app.main:app --reload --port 8000 --host 0.0.0.0

frontend:
	cd ecoquest/frontend-react && npm run dev -- --host 0.0.0.0 --port 5173

test:
	cd ecoquest/backend && python3 -m unittest discover -s tests -p 'test_*.py'

build:
	cd ecoquest/frontend-react && npm run build

clean:
	rm -rf ecoquest/backend/.venv ecoquest/backend/venv ecoquest/backend/__pycache__ ecoquest/backend/app/__pycache__ ecoquest/backend/tests/__pycache__ ecoquest/backend/utils/__pycache__ ecoquest/frontend-react/dist
