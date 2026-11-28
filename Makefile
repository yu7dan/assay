.PHONY: install test probe conformance fidelity consensus rate track all clean live assets

install:
	uv venv --python 3.12 2>/dev/null || true
	. .venv/bin/activate && uv pip install -e ".[chain,dev]"

test:
	. .venv/bin/activate && python -m pytest -q

probe:
	@. .venv/bin/activate && \
	for m in naive_flat quality_only hardened winner_take_all; do \
	  echo ""; echo "=============== $$m ==============="; \
	  assay run examples/$$m.py --no-color || true; \
	done

conformance:
	. .venv/bin/activate && assay conformance

# validator-side: consensus, stake capture, concentration
consensus:
	@. .venv/bin/activate && \
	for m in hardened winner_take_all; do \
	  echo ""; echo "=============== $$m ==============="; \
	  assay consensus examples/$$m.py --no-color || true; \
	done

# structural score across the largest subnets
rate:
	. .venv/bin/activate && assay rate --top 12 --no-color

# record today's observation, then read the trend back
track:
	@. .venv/bin/activate && assay history --record --top 24
	@. .venv/bin/activate && assay history --all --no-color

# verify the weights-into-rewards model against the chain
fidelity:
	. .venv/bin/activate && assay fidelity --netuid 64

# what CI runs
all: test conformance
	@. .venv/bin/activate && assay run examples/hardened.py -f json -o assay.json \
	  && echo "gate: hardened mechanism still holds"

# live replay needs network + the chain extra
live:
	@. .venv/bin/activate && \
	for n in 1 4 8 64; do assay live --netuid $$n --no-color || true; done

# regenerate the README images from real output
assets:
	. .venv/bin/activate && python tools/render_terminal_svg.py

clean:
	rm -rf .pytest_cache assay.json
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
