PYTHON ?= python3

.PHONY: help test doctor web

help:
	@echo "Targets: test doctor web"

test:
	PYTHONPATH=src $(PYTHON) -m unittest discover -s tests -v
	cd core-rs && cargo test --quiet

doctor:
	PYTHONPATH=src $(PYTHON) -m braille_media.cli doctor

web:
	cd web && $(PYTHON) -m http.server 8080
