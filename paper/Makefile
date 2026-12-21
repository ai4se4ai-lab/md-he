PY ?= ../.venv/bin/python
.PHONY: exhibits draft release audit verify-sources literature clean
exhibits:
	$(PY) scripts/gen_exhibits.py
	$(PY) scripts/gen_figures.py
draft: exhibits
	rm -f release.flag; latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex
release: exhibits audit
	touch release.flag; latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex; rm -f release.flag
audit:
	$(PY) scripts/audit.py
verify-sources:
	$(PY) scripts/audit.py --sources
literature:
	$(PY) ../literature/search.py run --out ../literature/results
clean:
	latexmk -C; rm -f release.flag
