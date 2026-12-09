.PHONY: test check version clean

PY ?= python

test:
	$(PY) -m unittest discover -s tests -v

check:
	$(PY) -m boarddoctor doctor

version:
	$(PY) -m boarddoctor --version

clean:
	$(PY) -c "import shutil,pathlib;[shutil.rmtree(p,ignore_errors=True) for p in pathlib.Path('.').rglob('__pycache__')]"
