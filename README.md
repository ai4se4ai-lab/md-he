# MD-AHE: Model-Driven Agent Harness Evolution

Research prototype and study materials: a programmer harness for SWE-CI maintenance,
represented as a four-view model (Behaviour, Information, Capability, Operations), evolved by
typed graph rewrites and checked statically before execution.

## Quick start
```bash
uv venv --python 3.11 .venv && uv pip install -e '.[dev,upstream]'
.venv/bin/python -m pytest -q                    # unit, property, differential, integration tests
.venv/bin/python -m mdahe doctor                 # host, docker, models, credentials (presence only)
.venv/bin/python -m mdahe check --all-models --all-rules
.venv/bin/python -m mdahe matrix --views 4 --verify-all
.venv/bin/python -m mdahe matrix --components 10 --verify-all
.venv/bin/python -m mdahe demo --case regression-memory   # fixture, scripted model
.venv/bin/python -m mdahe run --profile smoke             # live, local Ollama model, SWE-CI adapted
make -C paper draft
```

## Layout
| Path | Content |
|---|---|
| `src/mdahe/` | metamodel, DSL compiler, OCL subset, rewrite engine, verifier, runtime, evolution, SWE-CI adapter |
| `languages/` | Lark grammars of the four view languages |
| `rules/` | primitive and composite rewrite rules (YAML) |
| `harnesses/programmer/H0/` | initial harness in the four DSLs |
| `metamodel/` | generated Ecore, OCL constraints, XMI examples |
| `experiments/study.yaml` | profiles, arms, conditions |
| `docs/` | protocol, deviations |
| `literature/` | reproducible Scopus/IEEE search (credentials from environment only) |
| `paper/` | EMSE manuscript (LaTeX), generated exhibits, audit |
| `STUDY_STATUS.md` | ledger of what has been run, with commands |

Results from the arm64 environment rebuild are labelled "SWE-CI adapted" (see docs/deviations.md).
