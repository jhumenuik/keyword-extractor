# Swarm Code Review Report

Date: 2026-03-03  
Repository: `E:/Python Projects/SEO Features/keyword_extractor`

## Executive Summary

This codebase is a Python CLI pipeline for crawling a domain, fetching Google Ads keyword ideas, and exporting results.  
The architecture is mostly understandable and modular, but there is contract drift between code, tests, and docs that currently produces failing tests and weak change safety.

- Current runtime status (executed locally): `84` tests collected, `74` passed, `10` failed.
- Biggest risks:
  1. Output-path behavior no longer matches tests/docs.
  2. Credential loading mixes pure validation with interactive OAuth flow.
  3. No CI/lint/type/coverage gates to catch drift early.

---

## 1) Repo Cartographer

### 1.1 System map (text diagram)

`keyword_extractor.py`  
→ `src.cli.run_cli`  
→ `src.config.build_config_from_args` + `src.credentials.load_credentials`  
→ `src.orchestrator.run_extraction`  
→ `src.crawler.Crawler.crawl` + `src.keyword_fetcher.KeywordFetcher.fetch_keywords` + `src.cache.CacheManager`  
→ `src.exporter.export_records`  
→ CSV/JSON output on disk

### 1.2 Entrypoints and key runtime files

- Entrypoint script: `keyword_extractor.py` (`main`)
- CLI runtime: `src/cli.py` (`run_cli`, `create_parser`)
- Orchestration: `src/orchestrator.py` (`run_extraction`, `run_extraction_async`)
- Dependencies: `requirements.txt`, `requirements-dev.txt`
- Docs/specs: `README.md`, `CONTRIBUTING.md`, `docs/API_REFERENCE.md`, `specs/001-keyword-extractor/*`

### 1.3 First-pass operational map

- If I had to run this:
  - `.\.venv\Scripts\python.exe keyword_extractor.py --domain https://example.com --customer-id 1234567890`
- If I had to modify crawl behavior:
  - `src/crawler.py`, `src/url_utils.py`, `tests/integration/test_crawler.py`
- If I had to modify API fetch behavior:
  - `src/keyword_fetcher.py`, `tests/integration/test_keyword_fetcher.py`
- If I had to modify end-to-end behavior:
  - `src/orchestrator.py`, `src/cache.py`, `src/exporter.py`, `tests/integration/test_end_to_end.py`

### 1.4 Top central modules (practical)

1. `src/orchestrator.py`
2. `src/config.py`
3. `src/cli.py`
4. `src/crawler.py`
5. `src/credentials.py`
6. `src/keyword_fetcher.py`
7. `src/exporter.py`
8. `src/url_utils.py`
9. `src/cache.py`
10. `tests/integration/test_end_to_end.py`

---

## 2) Behavior Analyst

### 2.1 Happy-path execution narrative

1. CLI parses args (`src/cli.py:create_parser`).
2. Config is built and validated (`src/config.py:build_config_from_args`, `CrawlConfig.__post_init__`).
3. Customer ID is normalized (`src/credentials.py:validate_customer_id`).
4. Credentials are loaded and transformed for Google Ads (`src/credentials.py:load_credentials`, `build_client_config`).
5. Orchestrator runs pipeline (`src/orchestrator.py:run_extraction_async`):
   - crawl URLs
   - fetch keywords
   - export records
6. Summary printed in CLI.

### 2.2 Core entities and mutation points

- `CrawlConfig` (constructed/validated in `src/config.py`, then mutated in orchestrator).
- `ExtractionResult` (aggregated status in `src/orchestrator.py`).
- `CacheData/CacheEntry` (persistent processed URL state in `src/cache.py`).
- `KeywordIdea` (API-normalized record in `src/keyword_fetcher.py`).
- `KeywordRecord` (export record in `src/exporter.py`).

### 2.3 External boundaries

- HTTP crawl target (`requests` in `src/crawler.py`)
- Google Ads API (`google-ads` in `src/keyword_fetcher.py`)
- Local filesystem:
  - credential read/write (`src/credentials.py`)
  - cache read/write (`src/cache.py`)
  - output write (`src/exporter.py`)

---

## 3) Standards Auditor

### 3.1 Enforced vs missing

| Standard | Current state | Evidence | Recommendation |
|---|---|---|---|
| Tests | Partially enforced manually | `pytest` runs; 10 failing tests | Make test pass required in CI |
| Linting | Missing | No `pyproject.toml`/`ruff.toml`; `ruff` not installed | Add `ruff` config + gate |
| Typing | Missing | No `mypy.ini`/mypy config | Add mypy baseline on `src` |
| Coverage | Missing in practice | `CONTRIBUTING.md` suggests `--cov`, but `pytest-cov` absent | Add `pytest-cov` + threshold |
| CI | Missing | No `.github/workflows` | Add required CI workflow |
| Secret scanning | Missing automation | `.gitignore` exists but no scanner | Add pre-commit + CI secret scan |
| Docs consistency | Drift | Placeholders and behavior mismatch | Align docs with runtime |

### 3.2 Findings (format-required)

#### Finding 1
**Finding:** Lint/type gates are not enforced automatically.  
**Evidence:** Missing config files (`pyproject.toml`, `ruff.toml`, `mypy.ini`); `CLAUDE.md` references `ruff` command without installed tooling.  
**Impact:** Style and typing regressions can land undetected.  
**Recommendation:** Add `pyproject.toml` with `ruff` + `mypy` settings and enforce in CI.  
**Acceptance criteria:** `ruff check .` and `mypy src` run and pass in CI.

#### Finding 2
**Finding:** Coverage command in docs is non-functional in current dev setup.  
**Evidence:** `CONTRIBUTING.md` includes `pytest --cov=src`; `requirements-dev.txt` lacks `pytest-cov`; local command fails with unrecognized `--cov`.  
**Impact:** No measurable refactor safety baseline.  
**Recommendation:** Add `pytest-cov` to dev dependencies and set minimum threshold.  
**Acceptance criteria:** `pytest --cov=src --cov-report=term` succeeds locally and in CI.

#### Finding 3
**Finding:** User-facing docs contain unresolved placeholders.  
**Evidence:** `README.md` still contains `<repository-url>`, `[Specify your license here]`, and `[Contribution guidelines here]`.  
**Impact:** Reduces trust and onboarding clarity.  
**Recommendation:** Replace placeholders with concrete values/links.  
**Acceptance criteria:** No placeholder markers remain in README/CONTRIBUTING.

---

## 4) Architecture Reviewer

### 4.1 Boundary and layering observations

- `src/orchestrator.py` is both coordinator and policy owner (pathing, cache defaults, concurrency, error classification, export).
- `CrawlConfig` is validated then mutated downstream.
- `src/credentials.py` combines pure parsing, interactive OAuth, env mutation, and persistence.

### 4.2 Findings (format-required)

#### Finding 1
**Finding:** `orchestrator` is a god module with mixed responsibilities.  
**Evidence:** `src/orchestrator.py` contains path resolution (`_resolve_output_paths`), concurrency (`ThreadPoolExecutor`, `Semaphore`), error-policy helpers (`_is_quota_error`, etc.), and export orchestration.  
**Impact:** High change amplification and lower cohesion.  
**Recommendation:** Split into focused modules (`path_policy`, `error_policy`, `pipeline`) while preserving external API.  
**Acceptance criteria:** `run_extraction` delegates to smaller modules; behavior remains unchanged.

#### Finding 2
**Finding:** Input config is mutated after validation.  
**Evidence:** `src/orchestrator.py` assigns `config.output` and `config.cache_file` after initial config build.  
**Impact:** Hidden side effects and contract ambiguity for callers/tests.  
**Recommendation:** Keep config immutable at runtime; derive resolved paths as local values.  
**Acceptance criteria:** No writes to `config.*` in orchestrator flow.

#### Finding 3
**Finding:** Credentials module has low cohesion and side effects.  
**Evidence:** `src/credentials.py` includes OAuth browser flow (`run_local_server`), file parsing, env mutation context manager, and token persistence.  
**Impact:** Hard to test and reason about boundaries.  
**Recommendation:** Separate pure credential validation/loading from interactive auth flow.  
**Acceptance criteria:** Unit tests for credential loader pass without browser/network interactions.

---

## 5) Risk & Debt Assessor

### 5.1 Complexity hotspots

- Largest source file: `src/orchestrator.py` (~401 lines).
- Next largest: `src/credentials.py` (~340), `src/keyword_fetcher.py` (~278), `src/cli.py` (~268), `src/crawler.py` (~250).

### 5.2 Ranked top debt items

1. Output path override breaks contract/tests (`src/orchestrator.py`, `tests/integration/test_end_to_end.py`).
2. Credential flow/test drift causes 6 unit test failures (`src/credentials.py`, `tests/unit/test_credentials.py`).
3. Test baseline currently red (10 failures total).
4. Timeout retry gap in crawler (`src/crawler.py`).
5. Invalid hostname accepted by config validation (`src/config.py`).
6. No CI workflow.
7. Slow integration tests from retry waits.
8. Lint/coverage docs and tooling mismatch.
9. Global env mutation during auth handling.
10. Core files currently largely untracked in git status baseline.

---

## 6) Test & Reliability Reviewer

### 6.1 First-run checklist (executed)

- Install steps:
  - `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`
  - `.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt`
- Run steps:
  - `.\.venv\Scripts\python.exe keyword_extractor.py --help` (success)
- Test steps:
  - `.\.venv\Scripts\python.exe -m pytest tests/ -v` (10 failed, 74 passed)

### 6.2 Baseline debt from executed tests

- Failed suites:
  - `tests/unit/test_credentials.py` (6 failures)
  - `tests/integration/test_end_to_end.py` (4 failures)
- Slowest tests (from durations):
  - `test_deduplicates_urls` ~22s
  - `test_respects_max_pages` ~5s

### 6.3 Findings (format-required)

#### Finding 1
**Finding:** End-to-end tests fail because output path behavior changed from expected contract.  
**Evidence:** `tests/integration/test_end_to_end.py` expects exact `output_path`; orchestrator rewrites path under `output/<host>/<timestamp>/`.  
**Impact:** Safety net is broken for user-visible behavior.  
**Recommendation:** Respect explicit output path by default.  
**Acceptance criteria:** All `test_end_to_end.py` tests pass unchanged.

#### Finding 2
**Finding:** Credential unit tests are coupled to interactive OAuth expectations.  
**Evidence:** `load_credentials` reaches OAuth flow with fixture secret files in `tests/unit/test_credentials.py`.  
**Impact:** Unit tests are non-deterministic in principle and currently red.  
**Recommendation:** Keep credential field validation/load path pure; gate interactive OAuth behind explicit step.  
**Acceptance criteria:** Credential unit tests pass without browser/network.

---

## 7) Security & Safety Reviewer

### Findings (format-required)

#### Finding 1
**Finding:** Secret handling relies on ignore rules but lacks active scanning enforcement.  
**Evidence:** `.gitignore` excludes `secret.json` and `refresh.json`, but no pre-commit/CI secret scanner is configured.  
**Impact:** Accidental secret commit remains possible with forced add.  
**Recommendation:** Add `detect-secrets` or equivalent scanner in pre-commit and CI.  
**Acceptance criteria:** Secret-like patterns are blocked before merge.

#### Finding 2
**Finding:** Refresh token is persisted in plaintext JSON.  
**Evidence:** `src/credentials.py` writes token payload to `refresh.json`.  
**Impact:** Local credential compromise risk if machine/user profile is exposed.  
**Recommendation:** Restrict file permissions and optionally support OS keyring.  
**Acceptance criteria:** Token file has restrictive permissions; keyring mode documented.

#### Finding 3
**Finding:** Interactive OAuth can be triggered implicitly.  
**Evidence:** `OAuthClient.get_credentials()` falls through to `_authenticate()` when refresh data is unavailable/invalid.  
**Impact:** Unexpected browser/server behavior in non-interactive environments.  
**Recommendation:** Require explicit initialization mode for interactive auth bootstrap.  
**Acceptance criteria:** Standard run path never opens browser unless user opts in.

---

## 8) Refactor Planner

### Phase 0: Guardrails

1. Add `pyproject.toml` for `ruff`, `mypy`, `pytest`.
2. Add `.github/workflows/ci.yml` with required checks.
3. Add `pytest-cov` and baseline threshold.
4. Add secret scan hook + CI step.

### Phase 1: Stabilize

1. Fix orchestrator output/cache contract behavior.
2. Refactor credentials into pure validation + optional auth bootstrap.
3. Add hostname validation in config.
4. Add timeout retry coverage in crawler.

### Phase 2: Modularize

1. Split `src/orchestrator.py` into policy + pipeline components.
2. Move error classification helpers into dedicated module.
3. Replace thread-local fetcher pattern with explicit factory/context.

### Phase 3: Maintain

1. Add standards doc and align README/CONTRIBUTING/spec defaults.
2. Add CODEOWNERS and PR template.
3. Add ADR folder for architectural decisions.

---

## 9) Coordinator Deliverables

### 9.1 Maintainability scorecard

| Dimension | Current | Target | Why |
|---|---:|---:|---|
| Structure | 3/5 | 4/5 | Good modules, overloaded orchestrator |
| Boundaries | 2/5 | 4/5 | Config mutation and mixed responsibilities |
| Tests | 3/5 | 4/5 | Good breadth, current failures |
| Reliability determinism | 2/5 | 4/5 | Slow retry-driven tests, time-based assertions |
| Typing discipline | 3/5 | 4/5 | Hints present, checker not enforced |
| Observability | 3/5 | 4/5 | Logging present, not standardized |
| Security controls | 2/5 | 4/5 | Basic isolation, missing scanners/audit |
| Docs quality | 2/5 | 4/5 | Placeholders and drift |
| CI automation | 1/5 | 4/5 | Missing pipelines |
| Dependency hygiene | 2/5 | 4/5 | No lock/audit process |

### 9.2 Prioritized action plan (PR-sized)

1. **Fix output path contract**
   - Scope: `src/orchestrator.py`, `tests/integration/test_end_to_end.py`
   - Risk: Low
   - Payoff: High
   - Acceptance: end-to-end tests pass unchanged.

2. **Stabilize credential loading**
   - Scope: `src/credentials.py`, `tests/unit/test_credentials.py`
   - Risk: Medium
   - Payoff: High
   - Acceptance: all credential unit tests green without interactive auth.

3. **Add CI gates**
   - Scope: `.github/workflows/ci.yml`
   - Risk: Low
   - Payoff: High
   - Acceptance: lint/type/test required checks active.

4. **Add lint/type config**
   - Scope: `pyproject.toml`
   - Risk: Low
   - Payoff: High
   - Acceptance: `ruff check .` + `mypy src` pass in CI.

5. **Enable coverage workflow**
   - Scope: `requirements-dev.txt`, pytest config
   - Risk: Low
   - Payoff: Medium
   - Acceptance: `pytest --cov=src` works and enforces threshold.

6. **Validate domain hostname**
   - Scope: `src/config.py`, new unit test
   - Risk: Low
   - Payoff: Medium
   - Acceptance: malformed host URLs raise `ConfigError`.

7. **Retry timeout errors**
   - Scope: `src/crawler.py`, integration/unit tests
   - Risk: Low
   - Payoff: Medium
   - Acceptance: timeout retries up to 3 attempts.

8. **Reduce integration test runtime**
   - Scope: crawler tests, retry waits injection/mocking
   - Risk: Low
   - Payoff: Medium
   - Acceptance: slowest test < 3s.

9. **Modularize orchestrator policies**
   - Scope: `src/orchestrator.py` + new modules
   - Risk: Medium
   - Payoff: Medium
   - Acceptance: reduced file complexity; behavior unchanged.

10. **Add secret scanning**
    - Scope: pre-commit config + CI
    - Risk: Low
    - Payoff: Medium
    - Acceptance: secret-pattern commits are blocked.

11. **Align docs/contracts**
    - Scope: `README.md`, `CONTRIBUTING.md`, `specs/*`, `.specify/memory/constitution.md`
    - Risk: Low
    - Payoff: Medium
    - Acceptance: defaults and behavior documented consistently.

12. **Add ownership/process templates**
    - Scope: `.github/CODEOWNERS`, PR template
    - Risk: Low
    - Payoff: Medium
    - Acceptance: reviewer ownership and checklist are visible in PR flow.

---

## 10) Proposed Standards Baseline (drop-in section)

```markdown
## Engineering Standards Baseline

### Tooling Gates (Required)
- `ruff format .`
- `ruff check .`
- `mypy src`
- `pytest -q --cov=src --cov-report=term-missing`
- CI must enforce all gates before merge.

### Dependency Policy
- Use pinned lock files for runtime and dev dependencies.
- Run dependency vulnerability scan (e.g., `pip-audit`) on schedule.

### Architecture Rules
- `src/url_utils.py` and `src/config.py` remain side-effect-light core modules.
- Orchestrator composes services but must not mutate input config objects.
- Credential parsing/validation stays pure and testable; interactive auth is explicit.

### Error Handling
- Prefer typed exceptions per boundary.
- Avoid broad `except Exception` unless rewrapping with context.
- Retry policies must be explicit and covered by tests.

### Logging
- Use structured key-value style (`event`, `url`, `count`, `error_type`).
- Never log secrets or token material.

### Testing
- Unit tests: no network/browser dependencies.
- Integration tests: mock all external I/O.
- Regression tests required for each production bug fix.

### Documentation
- README/CONTRIBUTING commands must be executable in a fresh venv.
- CLI defaults in docs/specs must match runtime behavior exactly.
```

