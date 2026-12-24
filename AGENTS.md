# AGENTS.md

Guidance for coding agents and people working in this repository.

## What this is

Pure-Python Project Haystack 4 library (`haystack_sdk`): Zinc, Trio and JSON parsers and renderers,
filter expressions, tag vocabulary packs, and Brick 1.4 export. Services pin a git tag, so a change
alters what they accept from users and what they export.

## Before you change anything

Read `REVIEWER.md`: it holds the rules a reviewer applies here. Treat every `INV-n` as a
constraint.

## Commands

- `uv sync --extra dev` installs dependencies.
- `uv run pytest tests/test_round_trip.py` one focused file; `uv run pytest tests/` runs everything.
- `uv run ruff check .` lints; `uv run mypy haystack_sdk` type checks in strict mode.
- `uv run python scripts/generate_vocabulary.py --check` proves the vocabulary modules match their
  JSON sources.

## Delivery workflow

- Read `REVIEWER.md` before changing anything: it holds the rules a reviewer applies here.
- Every pull request body has three sections: Summary (what changed and why), Evidence (output
  from running something, not reasoning) and Merge danger (can it be undone by reverting, and
  who is affected if it is wrong).
- This repository is public. Put no customer name, host name, internal repository name or
  internal reasoning in code, commits, issues or pull requests.
- Automated agents never merge, enable auto-merge, push to the default branch or create
  release tags.

## Traps

- The pack modules in `haystack_sdk/vocabulary/` are generated. Edit the JSON in
  `haystack_sdk/vocabulary/data/`, then run `scripts/generate_vocabulary.py`.
- `haystack_sdk/brick/data/brick_classes.json` is generated too;
  `haystack_sdk/brick/data/brick_mappings.json` is edited by hand.
- Runtime dependencies stay empty. The Brick validation packages are dev or optional extras only.
- `TagDef.kind` is an integer code that services store. Never renumber the codes.
- Bad input raises `ValueError` or its subclass `ParseError`; callers rely on that type.
