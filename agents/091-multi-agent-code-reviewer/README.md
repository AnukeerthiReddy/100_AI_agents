# Agent #91 — Multi-Agent Code Reviewer

**Industry:** DevTools, Security & Data · **Framework:** LangGraph · **Model:** open-source first (`qwen2.5-coder:7b` via Ollama, optional)

Three specialist reviewer agents — **security**, **correctness**, and **style/maintainability** — review a Python file as nodes in a graph, and a **coordinator** agent dedupes, ranks by severity, and issues a merge verdict. Deterministic AST checks do the heavy lifting (no API key, no model, CI-safe); an optional local open-source LLM adds comments for issues static analysis misses.

## Problem

Single-pass LLM code review is non-deterministic, hallucinates line numbers, and can't gate CI. Pure linters miss context. This agent splits the difference: **deterministic checks for what must never slip** (secrets, injection, unsafe deserialization) with exact line numbers and a pass/fail exit code, **specialist agents per concern** so each prompt/check-set stays focused, and an **optional LLM reviewer** layered on top — never as the only line of defense.

**Non-goals:** auto-fixing code, reviewing non-Python files (yet), replacing human review or a full SAST suite (Bandit/Semgrep/CodeQL).

## Architecture

```mermaid
flowchart LR
    A[parse node<br/>AST, syntax errors] --> B[security_reviewer<br/>SEC001–SEC008]
    B --> C[correctness_reviewer<br/>BUG001–BUG004]
    C --> D[style_reviewer<br/>STY001–STY004]
    D --> E{--ollama?}
    E -- yes --> F[llm_reviewer<br/>qwen2.5-coder:7b local]
    E -- no --> G[coordinator<br/>dedupe · rank · verdict]
    F --> G
    G --> H[markdown report]
    G --> I[JSON report]
    G --> J[CI exit code]
```

Every node is a plain `state -> state` function over a shared `ReviewState`. That gives two interchangeable runners:

| Runner | Command | Dependencies |
|---|---|---|
| Dependency-free graph runner (default, CI/mock mode) | `python -m code_reviewer.cli file.py` | **none — stdlib only** |
| Real LangGraph `StateGraph` | `python -m code_reviewer.cli file.py --langgraph` | `pip install langgraph` |

Honest note: the core is intentionally dependency-free so tests run anywhere with no installs and no keys; `src/code_reviewer/langgraph_adapter.py` wires the *identical* node functions into a real LangGraph `StateGraph` (verified — same 20 findings on the demo file). This is the production pattern: framework at the orchestration layer, portable logic in the nodes.

## Quickstart

Mock mode (no key, no model, no installs — Python 3.10+):

```bash
cd agents/091-multi-agent-code-reviewer
PYTHONPATH=src python3 -m code_reviewer.cli samples/vulnerable_app.py
PYTHONPATH=src python3 -m code_reviewer.cli samples/clean_app.py        # APPROVE, exit 0
PYTHONPATH=src python3 -m code_reviewer.cli samples/vulnerable_app.py --format json -o report.json
```

Exit code is `1` when any finding is at/above `--fail-on` (default `high`) — drop it straight into CI.

With LangGraph:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
PYTHONPATH=src .venv/bin/python -m code_reviewer.cli samples/vulnerable_app.py --langgraph
```

With a local open-source model (optional LLM comments):

```bash
ollama pull qwen2.5-coder:7b
PYTHONPATH=src python3 -m code_reviewer.cli samples/vulnerable_app.py --ollama
# configure via .env / environment: OLLAMA_HOST, OLLAMA_MODEL (see .env.example)
```

If Ollama isn't running, the run still succeeds and the report says exactly why the LLM step was skipped.

## Demo output (actually generated, committed in `demo/`)

`samples/vulnerable_app.py` is a synthetic, intentionally vulnerable file (all secrets fake). Running the CLI on it produces **20 findings — 4 critical, 3 high, 4 medium, 2 low, 7 info — verdict: REQUEST CHANGES**, exit code 1:

```markdown
# Code review: `samples/vulnerable_app.py`

**Verdict:** REQUEST CHANGES — critical/high findings must be fixed before merge

**Agents run:** parse → security_reviewer → correctness_reviewer → style_reviewer → coordinator
**LLM reviewer:** skipped (mock mode)

### 🔴 [CRITICAL] Hardcoded secret — line 9 (`SEC001`, security, via security_reviewer)
`API_KEY` is assigned a literal value in source. Secrets in code leak via repos, logs, and artifacts.
**Fix:** Load it from an environment variable or secret manager, and rotate the exposed value.

### 🔴 [CRITICAL] SQL built by string formatting — line 15 (`SEC007`, security, via security_reviewer)
Interpolating values into SQL enables SQL injection.
**Fix:** Use parameterized queries: execute(sql, (params,)).
```

Full outputs: [`demo/demo_report.md`](demo/demo_report.md) · [`demo/demo_report.json`](demo/demo_report.json) · clean-file approval: [`demo/clean_report.md`](demo/clean_report.md). Secret values are redacted in report snippets.

### Checks

| Agent | Rules |
|---|---|
| security_reviewer | SEC001 hardcoded secrets · SEC002 `eval`/`exec` · SEC003 pickle/marshal · SEC004 `yaml.load` w/o SafeLoader · SEC005 md5/sha1 · SEC006 `shell=True`/`os.system` · SEC007 SQL string formatting (incl. taint-tracked variables) · SEC008 `verify=False` |
| correctness_reviewer | BUG000 syntax error · BUG001 bare `except:` · BUG002 mutable default args · BUG003 `== None` · BUG004 `open()` without `with` |
| style_reviewer | STY001 TODO/FIXME · STY002 lines >120 chars · STY003 functions >50 lines · STY004 missing docstrings |

## Tests & evaluation

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v   # 22 tests, stdlib only (pytest-compatible)
```

| # | Eval case | Expected |
|---|---|---|
| E01 | `api_key = "sk-..."` literal | SEC001 critical, REQUEST CHANGES |
| E02 | `api_key = os.environ["K"]` | no finding, APPROVE |
| E03 | `eval(user_input)` | SEC002 critical |
| E04 | `execute(f"SELECT ... {name}")` | SEC007 critical |
| E05 | `execute("SELECT ... ?", (name,))` | no finding |
| E06 | `pickle.loads` + `shell=True` | SEC003 + SEC006 high |
| E07 | `yaml.load(data)` w/o SafeLoader | SEC004 high |
| E08 | mutable default + bare `except:` | BUG002 + BUG001 |
| E09 | TODO/FIXME + 130-char line | STY001 + STY002 |
| E10 | 55-line function | STY003 |
| E11 | syntax error + hardcoded password | BUG000 + SEC001 (regex layer still runs) |
| E12 | `samples/clean_app.py` | 0 findings, APPROVE, exit 0 |
| E13 | `samples/vulnerable_app.py` | ≥10 findings incl. SEC001/2/3/5/6/7, BUG001/2; exit 1 |
| E14 | `--ollama` with no server | graceful skip, deterministic findings unchanged |

Machine-readable version: [`evals/eval_cases.json`](evals/eval_cases.json).

## Guardrails & failure modes

- **No code execution:** the reviewer only parses (AST) — reviewing hostile code is safe.
- **Secret redaction:** secret values never appear in reports (snippets are redacted).
- **LLM is advisory only:** it cannot remove or downgrade deterministic findings; absent/broken Ollama degrades to a clear skip message, never a crash.
- **False positives:** placeholder secrets (`changeme`, etc.) and env-loaded secrets are exempt; AST checks don't fire on comments/strings mentioning `eval`. Known limits: taint tracking is single-assignment and intra-file; dynamic dispatch and cross-file flows are out of scope.
- **False negatives:** obfuscated secrets, non-Python files, and logic bugs need the LLM layer + human review.
- **Human-in-the-loop:** verdicts are advisory (`REQUEST CHANGES`); merging remains a human decision. `--fail-on` lets teams choose their own gate.

## What this demonstrates (AI Engineer portfolio)

Multi-agent orchestration with LangGraph (specialist nodes + coordinator over shared typed state) · deterministic-first agent design with an LLM as an enhancement, not a crutch · open-source model integration via Ollama with graceful degradation · AST/static-analysis tooling · structured outputs (JSON + markdown) · CI gating via exit codes · eval cases + unit tests that run with zero dependencies · honest guardrails and failure-mode documentation.

## Layout

```
src/code_reviewer/  models · checks (AST rules) · reviewers (agent nodes) ·
                    graph (stdlib runner) · langgraph_adapter · ollama_client ·
                    report · cli
samples/            vulnerable_app.py · clean_app.py (synthetic)
demo/               generated reports (markdown + JSON)
tests/              22 unittest cases
evals/              eval_cases.json
```
