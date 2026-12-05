.PHONY: status status-check adapters adapters-check conflict-check provenance-check prereg-site prereg-site-check pre-registration-check rule-changes rule-changes-check rule-changes-baseline rule-changes-baseline-dry site-facts findings findings-check share share-check studio-samples daily publish-reports install test probe conformance fidelity consensus rate track real check all clean live assets video-captures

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

# scan a subnet repo for its scoring rule and run the suite against it
# usage: make check REPO=/path/to/subnet
check:
	@test -n "$(REPO)" || (echo "usage: make check REPO=/path/to/subnet"; exit 2)
	. .venv/bin/activate && assay check "$(REPO)"

# scoring rules reproduced from real subnets
real:
	@. .venv/bin/activate && \
	for m in subnet_template ranked_reward sn22_paid_volume; do \
	  echo ""; echo "=============== $$m ==============="; \
	  assay run examples/real/$$m.py --no-color || true; \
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

# capture real stdout for the demo film — the film reads these files, so this
# must run before rendering and after any change to the CLI output format
video-captures:
	@mkdir -p /tmp/vid
	. .venv/bin/activate && assay run examples/winner_take_all.py --no-color > /tmp/vid/wta.txt 2>&1 || true
	. .venv/bin/activate && assay run examples/hardened.py --no-color > /tmp/vid/hardened.txt 2>&1
	. .venv/bin/activate && assay scan --top 8 --no-color > /tmp/vid/scan.txt 2>&1
	. .venv/bin/activate && assay rate --top 8 --no-color > /tmp/vid/rate.txt 2>&1
	. .venv/bin/activate && assay consensus examples/winner_take_all.py --no-color > /tmp/vid/consensus.txt 2>&1 || true
	@echo "captured 5 files into /tmp/vid"

# docs/STATUS.md is generated: version, test count, commands and the three-tier
# table all come from the tree and from real runs. Run this before any release.
status:
	. .venv/bin/activate && python tools/gen_status.py

# The site's home-page numbers, the cross-section every page reads, and the three
# package numbers the site quotes (version, tests, commands — it said 721 while
# this tree said 736, because a script a person ran had stopped being run).
# Written from the newest health + scan + registry snapshots and from the same
# functions STATUS.md is rendered from. Refuses to publish a snapshot older than
# three days, or a cross-section that would put one day's scan columns under
# another day's health rows.
site-facts:
	. .venv/bin/activate && python tools/gen_site_facts.py

# The provenance page names the adapter bytes behind each reproduced rule. It is
# written from `adapters/registry.json`, and the generator re-hashes every
# adapter before writing: a registry hash that no longer matches the file is a
# refusal, not a page with a fresh digest beside a stale claim.
adapters:
	. .venv/bin/activate && python tools/gen_adapters.py

adapters-check:
	. .venv/bin/activate && python tools/gen_adapters.py --check

# A rebase conflicted on the generated pages and the markers were committed. A
# marker inside a `<!-- gen:... -->` block is invisible to `gen_status --check`
# (it only rewrites markers it recognises), so the page still "matches the tree"
# while a reader meets `<<<<<<< HEAD` in prose. This catches it before a push.
# The rule-change log's registry is refreshed by a person, not by CI: fetching
# GitHub in a test would make a green build depend on the network. `--dry-run`
# prints what a refresh would write; `--confirm-transcription` is the human
# assertion that each adapter still expresses the fetched source.
rule-changes-baseline:
	. .venv/bin/activate && python tools/rule_changes_baseline.py --confirm-transcription

rule-changes-baseline-dry:
	. .venv/bin/activate && python tools/rule_changes_baseline.py --dry-run

# Publish the rule-change log. `rule-changes` fetches (a person runs it);
# `rule-changes-check` derives from the committed JSONL and never touches the
# network, so CI can fail on a stale page.
rule-changes:
	. .venv/bin/activate && python tools/gen_rule_changes.py

rule-changes-check:
	. .venv/bin/activate && python tools/gen_rule_changes.py --check

# Claims committed before their window closed, with a hash and a commit.
pre-registration-check:
	. .venv/bin/activate && python tools/pre_registration.py --check

# The registry's source repository against the chain's own github_repo.
provenance-check:
	. .venv/bin/activate && python tools/provenance_check.py --check

# The site payload for the Pre-registered tests page, derived from prereg/.
prereg-site:
	. .venv/bin/activate && python tools/gen_prereg.py

prereg-site-check:
	. .venv/bin/activate && python tools/gen_prereg.py --check

conflict-check:
	@if git grep -nE '^(<<<<<<<|=======|>>>>>>>)' -- .; then \
	  echo "conflict markers are committed — resolve them before pushing" >&2; \
	  exit 1; \
	fi
	@echo "no conflict markers"

status-check: conflict-check provenance-check rule-changes-check pre-registration-check prereg-site-check
	. .venv/bin/activate && python tools/gen_status.py --check
	. .venv/bin/activate && python tools/gen_adapters.py --check
	. .venv/bin/activate && python tools/gen_site_facts.py --check
	. .venv/bin/activate && python tools/gen_findings.py --check
	. .venv/bin/activate && python tools/gen_studio_samples.py --check
	. .venv/bin/activate && python tools/gen_share.py --check

# The findings page is generated from runs, never typed: every measured value on
# it comes out of `assay run -f json` for the adapter beside it, and every hash is
# that adapter's bytes. A hand-copied verdict is what 0.9.20 and 0.9.22 both were.
findings:
	. .venv/bin/activate && python tools/gen_findings.py
	. .venv/bin/activate && python tools/gen_findings.py --json

findings-check:
	. .venv/bin/activate && python tools/gen_findings.py --check

# The share page is a `Record` rendered through one template engine, and the
# record is a run. `share-check` re-runs the adapter and re-renders, so a page
# that no longer matches the run fails here instead of on the site. The HTML is
# committed: it is the artefact the site copies, and a diff of it is a diff of
# what a reader will see.
share:
	. .venv/bin/activate && python tools/gen_share.py

share-check:
	. .venv/bin/activate && python tools/gen_share.py --check

# The Audit Studio's six terminal samples (`conformance`, `health`, `init`,
# `report`, `fidelity`, `diff`) are the output of the commands themselves, written
# into the site's `lib/studio-samples.json`, plus the two runs `--diff` compares
# and the board `health --snapshot` renders, written to `docs/evidence/`. They
# were typed into the component and drifted from the commands they claimed to
# show; `status-check` fails when the committed files stop matching a fresh run,
# so a page that shows a command cannot show yesterday's answer.
studio-samples:
	. .venv/bin/activate && python tools/gen_studio_samples.py

# The whole daily export in one command, for the recorder to call and for a
# person to reproduce: today's page and its markdown twin, the series CSV and
# the column dictionary, then the copy into the site that serves them, then the
# check that each page still hashes to the CSV beside it.
# `~/.local/bin/assay-record-history` runs this right after its pass.
daily:
	. .venv/bin/activate && python tools/daily_export.py

# Just the copy. A report is not published until it is in ../site/reports/,
# because the site deploys `site/` alone. This copies the artefacts and refuses
# a partial set — a page whose CSV did not travel with it links to a 404 — and a
# page whose cited sha256 is not the bytes of the CSV published beside it.
publish-reports:
	. .venv/bin/activate && python tools/publish_reports.py

# Regenerate the README previews. Each one is drawn from the live output of the
# command it shows — run this after changing a verdict, a criterion or the
# ranking, and the picture in the README follows.
#
#   assay-run    assay run examples/quality_only.py    (5 of 7 broke)
#   assay-pass   assay run examples/hardened.py        (7 of 7 held)
#   assay-check  assay check .                         (the shortlist)
#
# The packer needs sharp, which lives in ../site/node_modules; the outputs are
# committed, so contributors never run this.
assets:
	. .venv/bin/activate && python tools/render_terminal_svg.py
	cd ../site && node scripts/build-readme-assets.mjs run
	cd ../site && node scripts/build-readme-assets.mjs pass
	cd ../site && node scripts/build-readme-assets.mjs check
	cd ../site && node scripts/build-readme-assets.mjs network

clean:
	rm -rf .pytest_cache assay.json
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
