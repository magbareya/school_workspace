SHELL := /bin/bash

.PHONY: help all pdf printable sols ipynb md cs tex empty_sols index clean sclean dclean wb wbsols basics_book

.DEFAULT_GOAL := help

# -----------------------
# Sources
# -----------------------

SOURCE_GOALS := all pdf printable sols ipynb md tex cs wb wbsols

ifneq ($(filter $(SOURCE_GOALS),$(MAKECMDGOALS)),)

# Find all ipynb, md, tex under src
NB  := $(shell find src -name "*.ipynb")
MD  := $(shell find src -name "*.md" -not -path "*/lessons/*")
TEX := $(shell find src -name "*.tex")
CS_SRC := $(shell find src -name "*.cs")

# Remove the leading src/ so that out/... mirrors structure inside src
NB_REL  := $(patsubst src/%,%,$(NB))
MD_REL  := $(patsubst src/%,%,$(MD))
TEX_REL := $(patsubst src/%,%,$(TEX))
CS_REL  := $(patsubst src/%,%,$(CS_SRC))

# Map input paths to outputs
IPYNB := $(patsubst %.ipynb,out/%.pdf,$(NB_REL))
MDS   := $(patsubst %.md,out/%.pdf,$(MD_REL))
TEXS  := $(patsubst %.tex,out/%.pdf,$(TEX_REL))
CS_OUT := $(patsubst %,out/%,$(CS_REL))

PDF_SRC := $(shell find src -name "*.pdf")
PDF_REL := $(patsubst src/%,%,$(PDF_SRC))
PDF_OUT := $(patsubst %,out/%,$(PDF_REL))

PRINTABLE_NB  := $(patsubst %.ipynb,out/%_printable.pdf,$(NB_REL))

# Find TEX files that contain the string 'ifdetailed' and remove the src/ prefix
TEX_WITH_DETAILS := $(shell for f in $(TEX); do \
	if grep -q 'ifdetailed' $$f; then \
		echo $$(echo $$f | sed 's/^src\///'); \
	fi; \
done)

PRINTABLE_TEX := $(patsubst %.tex,out/%_printable.pdf,$(foreach f,$(TEX_WITH_DETAILS),$(if $(findstring /lessons/,$(f)),,$(f))))

# Find TEX files that contain the string 'ifwithsols' OR 'bagrut_questions' and remove the src/ prefix
TEX_WITH_SOLS := $(shell for f in $(TEX); do \
    if grep -q 'ifwithsols' $$f || grep -q 'bagrut_questions' $$f; then \
        echo $$(echo $$f | sed 's/^src\///'); \
    fi; \
done)
SOLS_TEX := $(patsubst %.tex,out/%_sols.pdf,$(TEX_WITH_SOLS))

WB_TEX := $(patsubst %.tex,out/%_wb.pdf,$(TEX_REL))
WBSOLS_TEX := $(patsubst %.tex,out/%_wb_sols.pdf,$(TEX_WITH_SOLS))

CSFILES := $(patsubst %.ipynb,out/%.cs,$(NB_REL))

endif

export TEXMF_OUTPUT_DIRECTORY=.

# Basics book: the master file basics_book.tex \input{}s the chapters and appendices, and each
# chapter/appendix also compiles on its own. Everything is rebuilt only when it is out of date:
# the whole book when any of its files or preambles change, a chapter when its own file changes.
BOOK_PREAMBLES := scripts/book_preamble.tex scripts/common_preamble.tex
BOOK_TEX := $(wildcard src/basics/book/*.tex)
BOOK_PARTS := $(filter-out src/basics/book/basics_book.tex,$(BOOK_TEX))
BOOK_PARTS_WITH_SOLS := $(shell grep -l ifwithsols $(BOOK_PARTS))
BOOK_PDFS := out/basics/book/basics_book.pdf out/basics/book/basics_book_printable.pdf out/basics/book/basics_book_sols.pdf
BOOK_PART_PDFS := $(patsubst src/%.tex,out/%.pdf,$(BOOK_PARTS)) $(patsubst src/%.tex,out/%_sols.pdf,$(BOOK_PARTS_WITH_SOLS))
BOOK_JOBS ?= 6
# Indirect on purpose: a literal $(MAKE) in the recipe makes "make -n" crash in GnuWin32 make 3.81.
BOOK_MAKE = $(MAKE)

# book_rule: $(1)=output pdf, $(2)=source tex, $(3)=detailed (true/false), $(4)=withsols (true/false),
# $(5)=extra prerequisites. Unlike the generic rules below, it:
#   - repeats xelatex until the .aux/.toc files stop changing (at most 5 passes), so the table of
#     contents and cross-references are always final;
#   - gives every PDF its own minted cache folder, so several PDFs can be built in parallel;
#   - never waits for keyboard input: on a LaTeX error it prints the error lines and stops.
define book_rule
$(1): $(2) $(5) $(BOOK_PREAMBLES)
	@mkdir -p $(dir $(1))
	@base=$(basename $(1)); old=$$$$(cat $$$$base.aux $$$$base.toc 2>/dev/null | md5sum); \
	for pass in 1 2 3 4 5; do \
		echo "[$(notdir $(1))] xelatex pass $$$$pass"; \
		TEXMF_OUTPUT_DIRECTORY=$(dir $(1)) xelatex -shell-escape -interaction=nonstopmode -halt-on-error -output-directory=$(dir $(1)) -jobname=$(basename $(notdir $(1))) "\PassOptionsToPackage{cachedir=_minted_$(basename $(notdir $(1)))}{minted} \def\setdetailed{\detailed$(3)} \def\setwithsols{\withsols$(4)} \input{$(2)}" < /dev/null > /dev/null \
			|| { echo "[$(notdir $(1))] FAILED - see $$$$base.log:"; grep -A6 "^!" $$$$base.log; rm -f $(1); exit 1; }; \
		new=$$$$(cat $$$$base.aux $$$$base.toc 2>/dev/null | md5sum); \
		if [ "$$$$new" = "$$$$old" ]; then break; fi; \
		old=$$$$new; \
	done; \
	echo "[$(notdir $(1))] done"
endef

$(eval $(call book_rule,out/basics/book/basics_book.pdf,src/basics/book/basics_book.tex,true,false,$(BOOK_PARTS)))
$(eval $(call book_rule,out/basics/book/basics_book_printable.pdf,src/basics/book/basics_book.tex,false,false,$(BOOK_PARTS)))
$(eval $(call book_rule,out/basics/book/basics_book_sols.pdf,src/basics/book/basics_book.tex,true,true,$(BOOK_PARTS)))
$(foreach f,$(BOOK_PARTS),$(eval $(call book_rule,$(patsubst src/%.tex,out/%.pdf,$(f)),$(f),true,false,)))
$(foreach f,$(BOOK_PARTS_WITH_SOLS),$(eval $(call book_rule,$(patsubst src/%.tex,out/%_sols.pdf,$(f)),$(f),true,true,)))

# Lessons (src/<subject>/lessons/<name>/, made with the lesson-maker skill) use the same rule, so all
# PDFs of a lesson can be built in parallel: make -j6 out/<subject>/lessons/<name>/{guide,worksheet,...}.pdf
# The slides are HTML and are built by the skill (lesson.py), and lessons have no _printable version.
LESSON_PREAMBLES := scripts/tex_preamble.tex
LESSON_TEX := $(wildcard src/*/lessons/*/*.tex src/*/*/lessons/*/*.tex)
$(foreach f,$(LESSON_TEX),$(eval $(call book_rule,$(patsubst src/%.tex,out/%.pdf,$(f)),$(f),true,false,$(LESSON_PREAMBLES))))
$(foreach f,$(LESSON_TEX),$(eval $(call book_rule,$(patsubst src/%.tex,out/%_sols.pdf,$(f)),$(f),true,true,$(LESSON_PREAMBLES))))

# -----------------------
# Targets
# -----------------------

help: ## List all available targets
	@awk 'BEGIN {FS = ":.*##"; printf "Available targets:\n\n"} /^[a-zA-Z0-9_.-]+:.*##/ {printf "  %-12s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

all: pdf printable sols sclean ## Build regular, printable, and solutions PDFs
pdf: ipynb md tex $(PDF_OUT) sclean ## Build all regular PDFs
printable: $(PRINTABLE_NB) $(PRINTABLE_TEX) ## Build printable PDFs
sols: $(SOLS_TEX) $(CS_OUT) ## Build solutions PDFs and copy C# solutions
wb: $(WB_TEX) ## Build white-black PDFs
wbsols: $(WBSOLS_TEX) ## Build white-black solutions PDFs

ipynb: $(IPYNB) ## Build PDFs from Jupyter notebooks
md: $(MDS) ## Build PDFs from Markdown files
tex: $(TEXS) ## Build PDFs from LaTeX files
cs: $(CSFILES) ## Export C# files from Jupyter notebooks
basics_book: ## Build the basics book and its chapters in parallel (only what is out of date; BOOK_JOBS=n sets the number of parallel builds)
	@"$(BOOK_MAKE)" --no-print-directory -j$(BOOK_JOBS) $(BOOK_PART_PDFS) && \
	"$(BOOK_MAKE)" --no-print-directory -j$(BOOK_JOBS) $(BOOK_PDFS)

all: pdf printable sols sclean

pdf: ipynb md tex $(PDF_OUT) sclean
printable: $(PRINTABLE_NB) $(PRINTABLE_TEX)
sols: $(SOLS_TEX) $(CS_OUT)
wb: $(WB_TEX)
wbsols: $(WBSOLS_TEX)

ipynb: $(IPYNB)
md: $(MDS)
tex: $(TEXS)
cs: $(CSFILES)


# -----------------------
# Rules
# -----------------------

empty_sols: ## Create empty solution files for Bagrut questions
	python scripts/bagrut_questions/create_empty_sol.py

index: ## Create the Bagrut questions index and build its PDFs
	python scripts/bagrut_questions/create_questions_index.py --build

# Jupyter notebooks → printable pdf (only markdown cells)
out/%_printable.pdf: src/%.ipynb
	@mkdir -p $(dir $@)
	jupyter nbconvert $< \
		--to webpdf \
		--template lab \
		--embed-images \
		--HTMLExporter.exclude_input=True \
		--HTMLExporter.exclude_output=True \
		--HTMLExporter.sanitize_html=False \
		--TemplateExporter.exclude_input_prompt=True \
		--output-dir $(dir $@) \
		--output $(basename $(notdir $<))_printable

# Jupyter notebooks → C# source file (only code cells)
out/%.cs: src/%.ipynb
	@mkdir -p $(dir $@)
	python3 scripts/export_cs.py $< $@

# ipynb → pdf
out/%.pdf: src/%.ipynb
	@mkdir -p $(dir $@)
	jupyter nbconvert $< \
		--to webpdf \
		--template lab \
		--embed-images \
		--HTMLExporter.sanitize_html=False \
		--TemplateExporter.exclude_input_prompt=True \
		--output-dir $(dir $@) \
		--output $(basename $(notdir $<))

# md → pdf
out/%.pdf: src/%.md
	@mkdir -p $(dir $@)
	pandoc $< \
		--pdf-engine=xelatex \
		--number-sections \
		--toc --toc-depth=2 \
		-V papersize:A4 \
		-V geometry:margin=2.5cm \
		-V mainfont="Amiri" \
		-V lang=ar \
		-V footer-center="\thepage" \
		-o $@

# tex → pdf with code
out/%.pdf: src/%.tex
	@echo "Building regular PDF for $< -> $@"
	@mkdir -p $(dir $@)
	TEXMF_OUTPUT_DIRECTORY=$(dir $@) xelatex -shell-escape -output-directory=$(dir $@) -jobname=$(basename $(notdir $@)) "\def\setdetailed{\detailedtrue} \def\setwithsols{\withsolsfalse} \input{$<}"
	TEXMF_OUTPUT_DIRECTORY=$(dir $@) xelatex -shell-escape -output-directory=$(dir $@) -jobname=$(basename $(notdir $@)) "\def\setdetailed{\detailedtrue} \def\setwithsols{\withsolsfalse} \input{$<}"

# tex → printable pdf without code
out/%_printable.pdf: src/%.tex
	@echo "Building printable PDF for $< -> $@"
	@mkdir -p $(dir $@)
	TEXMF_OUTPUT_DIRECTORY=$(dir $@) xelatex -shell-escape -output-directory=$(dir $@) -jobname=$(basename $(notdir $@)) "\def\setdetailed{\detailedfalse} \def\setwithsols{\withsolsfalse} \input{$<}"
	TEXMF_OUTPUT_DIRECTORY=$(dir $@) xelatex -shell-escape -output-directory=$(dir $@) -jobname=$(basename $(notdir $@)) "\def\setdetailed{\detailedfalse} \def\setwithsols{\withsolsfalse} \input{$<}"

# tex → sols pdf (detailed + withsols)
out/%_sols.pdf: src/%.tex
	@echo "Building solutions PDF for $< -> $@"
	@mkdir -p $(dir $@)
	TEXMF_OUTPUT_DIRECTORY=$(dir $@) xelatex -shell-escape -output-directory=$(dir $@) -jobname=$(basename $(notdir $@)) "\def\setdetailed{\detailedtrue} \def\setwithsols{\withsolstrue} \input{$<}"
	TEXMF_OUTPUT_DIRECTORY=$(dir $@) xelatex -shell-escape -output-directory=$(dir $@) -jobname=$(basename $(notdir $@)) "\def\setdetailed{\detailedtrue} \def\setwithsols{\withsolstrue} \input{$<}"

# tex → wb pdf
out/%_wb.pdf: src/%.tex
	@echo "Building whiteblack PDF for $< -> $@"
	@mkdir -p $(dir $@)
	TEXMF_OUTPUT_DIRECTORY=$(dir $@) xelatex -shell-escape -output-directory=$(dir $@) -jobname=$(basename $(notdir $@)) "\def\setdetailed{\detailedtrue} \def\setwithsols{\withsolsfalse} \def\setwhiteblack{\whiteblacktrue} \input{$<}"
	TEXMF_OUTPUT_DIRECTORY=$(dir $@) xelatex -shell-escape -output-directory=$(dir $@) -jobname=$(basename $(notdir $@)) "\def\setdetailed{\detailedtrue} \def\setwithsols{\withsolsfalse} \def\setwhiteblack{\whiteblacktrue} \input{$<}"

# tex → wbsols pdf
out/%_wb_sols.pdf: src/%.tex
	@echo "Building whiteblack solutions PDF for $< -> $@"
	@mkdir -p $(dir $@)
	TEXMF_OUTPUT_DIRECTORY=$(dir $@) xelatex -shell-escape -output-directory=$(dir $@) -jobname=$(basename $(notdir $@)) "\def\setdetailed{\detailedtrue} \def\setwithsols{\withsolstrue} \def\setwhiteblack{\whiteblacktrue} \input{$<}"
	TEXMF_OUTPUT_DIRECTORY=$(dir $@) xelatex -shell-escape -output-directory=$(dir $@) -jobname=$(basename $(notdir $@)) "\def\setdetailed{\detailedtrue} \def\setwithsols{\withsolstrue} \def\setwhiteblack{\whiteblacktrue} \input{$<}"

out/%.pdf: src/%.pdf
	@mkdir -p $(dir $@)
	cp $< $@

out/%.cs: src/%.cs
	@mkdir -p $(dir $@)
	cp $< $@

# -----------------------
# Cleaning
# -----------------------

clean: ## Remove all generated output and LaTeX build artifacts
	rm -rf out
	find . -type d -name "_minted*" -exec rm -rf {} +

CLEAN_EXTS := log aux toc fls fdb_latexmk out minted pyg vrb nav snm gz pyc pyo pyd
sclean: ## Remove temporary, empty, and cache files
	-find out -type f -empty -delete
	-find . -type d -name "__pycache__" -exec rm -rf {} +
	@for ext in $(CLEAN_EXTS); do \
		find . -type f -name "*.$$ext" -delete || true; \
	done
	-find . -type d -name "_minted*" -exec rm -rf {} +

dclean: ## Clean generated files using the cleanup script
	python3 scripts/clean.py out

