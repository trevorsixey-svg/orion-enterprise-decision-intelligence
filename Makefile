install:
	python -m pip install -r requirements-dev.txt

run:
	streamlit run app.py

api:
	uvicorn orion.api:app --host 127.0.0.1 --port 8000

test:
	python -m pytest -q

lint:
	ruff check .

check: test lint
