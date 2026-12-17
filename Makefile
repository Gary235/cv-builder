PY=.venv/bin/python
install:
	python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
run:
	$(PY) -m uvicorn app.main:app --reload --port 8000
test:
	$(PY) -m pytest -q
eval:
	$(PY) -m eval.run_eval
