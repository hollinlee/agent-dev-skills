MAIN ?= main
ENGINE ?= xelatex

.PHONY: all pdf clean clean_all

all: pdf

pdf:
	@if command -v latexmk >/dev/null 2>&1; then \
		latexmk -$(ENGINE) -interaction=nonstopmode -halt-on-error $(MAIN).tex; \
	else \
		$(ENGINE) -interaction=nonstopmode -halt-on-error $(MAIN).tex && \
		$(ENGINE) -interaction=nonstopmode -halt-on-error $(MAIN).tex; \
	fi

clean:
	rm -f *.aux *.log *.toc *.ind *.inx *.gls *.glo *.idx *.ilg *.out *.bak *.bbl *.brf *.blg *.dvi *.ps *.gz *.nav *.snm *.fls *.fdb_latexmk *.vrb *.synctex.gz

clean_all: clean
	rm -f $(MAIN).pdf
