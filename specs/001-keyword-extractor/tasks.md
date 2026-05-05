# Tasks: Python Keyword Extractor (Google Ads API)

**Input**: Design documents from `/specs/001-keyword-extractor/`
**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/

**Tests**: Unit tests for URL normalization and credential loading; integration tests with mocked HTTP and API client (per plan.md test strategy).

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3, US4)
- Include exact file paths in descriptions

## Path Conventions

- **Single project**: `src/`, `tests/` at repository root
- Paths reference the project structure from plan.md

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization and basic structure

- [x] T001 Create directory structure: src/, tests/unit/, tests/integration/, tests/fixtures/html/, tests/fixtures/api_responses/, tests/fixtures/credentials/
- [x] T002 Create requirements.txt with pinned dependencies (google-ads, requests, beautifulsoup4, pandas, tenacity, lxml, pytest, pytest-mock, responses)
- [x] T003 [P] Create .gitignore excluding secret.json, refresh.json, *.csv, __pycache__/, .pytest_cache/, *.pyc
- [x] T004 [P] Create src/__init__.py with package metadata
- [x] T005 Create keyword_extractor.py entry script skeleton with main() function

**Checkpoint**: Project structure ready, dependencies defined

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core infrastructure that MUST be complete before ANY user story can be implemented

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

### URL Utilities (Pure Functions)

- [x] T006 [P] Implement normalize_url() in src/url_utils.py - lowercase scheme/host, strip query/fragment/trailing slash
- [x] T007 [P] Implement is_same_domain() in src/url_utils.py - exact hostname comparison
- [x] T008 [P] Implement resolve_relative_url() in src/url_utils.py - convert relative to absolute using urljoin
- [x] T009 Write unit tests for URL utilities in tests/unit/test_url_utils.py

### Credential Loading

- [x] T010 [P] Implement load_credentials() in src/credentials.py - read secret.json + refresh.json
- [x] T011 [P] Implement credential validation in src/credentials.py - required fields check, no whitespace-only values
- [x] T012 [P] Implement build_client_config() in src/credentials.py - build dict for GoogleAdsClient.load_from_dict()
- [x] T013 [P] Implement secure error messages in src/credentials.py - no credential values in errors
- [x] T014 Write unit tests for credential loading in tests/unit/test_credentials.py

### CLI and Configuration

- [x] T015 Implement argparse CLI in src/cli.py with all arguments per FR-001 to FR-013
- [x] T016 [P] Implement environment variable fallback for customer_id in src/config.py
- [x] T017 [P] Implement CrawlConfig dataclass in src/config.py with all fields from data-model.md
- [x] T018 Implement structured logging setup in src/cli.py with --log-level support
- [x] T019 Implement configuration validation in src/config.py - fail fast on invalid args

### Test Fixtures (Shared)

- [x] T020 [P] Create HTML fixtures in tests/fixtures/html/ - index.html, page1.html, page2.html with various link patterns
- [x] T021 [P] Create test credential files in tests/fixtures/credentials/ - valid_secret.json, valid_refresh.json, invalid samples
- [x] T022 [P] Create API response fixtures in tests/fixtures/api_responses/ - success.json, empty.json, error.json

**Checkpoint**: Foundation ready - URL utils tested, credentials load securely, CLI parses all args

---

## Phase 3: User Story 1 - Basic Keyword Extraction Run (Priority: P1) 🎯 MVP

**Goal**: Provide a domain URL and receive a CSV file with keyword opportunities from each crawled page

**Independent Test**: Run tool against mocked domain (5-10 pages), verify CSV contains valid keyword data with all required columns

### Tests for User Story 1

- [x] T023 [P] [US1] Write unit tests for exporter in tests/unit/test_exporter.py - DataFrame building, sorting, CSV format
- [x] T024 [P] [US1] Write integration test for crawler in tests/integration/test_crawler.py with mocked HTTP responses
- [x] T025 [P] [US1] Write integration test for keyword_fetcher in tests/integration/test_keyword_fetcher.py with mocked API client

### Crawler Implementation for US1

- [x] T026 [US1] Create requests Session with configurable User-Agent in src/crawler.py
- [x] T027 [US1] Implement timeout and retry logic (3 retries, 5s delay) in src/crawler.py
- [x] T028 [US1] Implement Content-Type checking (skip non-HTML) in src/crawler.py
- [x] T029 [US1] Implement BeautifulSoup link extraction from <a href> in src/crawler.py
- [x] T030 [US1] Implement relative-to-absolute URL conversion in src/crawler.py using url_utils
- [x] T031 [US1] Implement domain filtering (same hostname only) in src/crawler.py using url_utils
- [x] T032 [US1] Implement BFS queue with depth tracking in src/crawler.py
- [x] T033 [US1] Implement URL deduplication (set of normalized URLs) in src/crawler.py

### Google Ads API Implementation for US1

- [x] T034 [US1] Initialize GoogleAdsClient with load_from_dict() in src/keyword_fetcher.py
- [x] T035 [US1] Build generate_keyword_ideas request with url_seed in src/keyword_fetcher.py
- [x] T036 [US1] Configure geo_target_constants and language in src/keyword_fetcher.py
- [x] T037 [US1] Set keyword_plan_network to GOOGLE_SEARCH in src/keyword_fetcher.py
- [x] T038 [US1] Extract keyword text, avg_monthly_searches from response in src/keyword_fetcher.py
- [x] T039 [US1] Extract competition level (enum to string) in src/keyword_fetcher.py
- [x] T040 [US1] Extract bid values and convert from micros (÷1,000,000) in src/keyword_fetcher.py
- [x] T041 [US1] Build normalized KeywordIdea records in src/keyword_fetcher.py

### Output & Export for US1

- [x] T042 [US1] Collect keyword ideas into list of dicts in src/exporter.py
- [x] T043 [US1] Build Pandas DataFrame with exact column order in src/exporter.py
- [x] T044 [US1] Handle missing values (empty string for text, 0 for numeric) in src/exporter.py
- [x] T045 [US1] Sort by Source URL ascending, then Avg Monthly Searches descending in src/exporter.py
- [x] T046 [US1] Export to CSV with UTF-8 encoding and header in src/exporter.py

### Main Orchestration for US1

- [x] T047 [US1] Wire crawler, fetcher, exporter in keyword_extractor.py main()
- [x] T048 [US1] Implement basic progress logging in keyword_extractor.py

**Checkpoint**: MVP complete - tool crawls domain, fetches keywords, exports CSV

---

## Phase 4: User Story 2 - Controlled Crawl Scope (Priority: P2)

**Goal**: Limit crawl scope by page count and depth

**Independent Test**: Run against site with 100+ pages using --max-pages 10 --max-depth 2, verify exactly 10 or fewer pages processed

### Implementation for User Story 2

- [x] T049 [US2] Implement --max-pages limit enforcement in src/crawler.py
- [x] T050 [US2] Implement --max-depth limit enforcement in src/crawler.py
- [x] T051 [US2] Implement crawl delay (--sleep between requests) in src/crawler.py
- [x] T052 [US2] Add integration test for max-pages/max-depth in tests/integration/test_crawler.py

**Checkpoint**: Crawl scope controls work - page limit and depth limit enforced

---

## Phase 5: User Story 3 - Resilient Operation (Priority: P3)

**Goal**: Handle errors gracefully and continue processing when individual pages or API calls fail

**Independent Test**: Include known 404 URLs in test crawl, verify tool logs errors but continues processing

### Rate Limiter Implementation

- [x] T053 [P] [US3] Implement token bucket rate limiter in src/rate_limiter.py for --requests-per-minute
- [x] T054 [P] [US3] Implement sleep enforcement between API calls in src/rate_limiter.py
- [x] T055 [P] [US3] Write unit tests for rate limiter in tests/unit/test_rate_limiter.py

### Retry Logic Implementation

- [x] T056 [US3] Implement exponential backoff with jitter for 429 errors using tenacity in src/keyword_fetcher.py
- [x] T057 [US3] Implement retry for 5xx errors (max 3 attempts) in src/keyword_fetcher.py
- [x] T058 [US3] Implement skip-and-continue for non-retryable errors in src/keyword_fetcher.py
- [x] T059 [US3] Implement error collection for summary report in src/keyword_fetcher.py

### Quota Exhaustion Handling

- [x] T060 [US3] Detect quota exhaustion from API response in src/keyword_fetcher.py
- [x] T061 [US3] Trigger partial save on quota exhaustion in keyword_extractor.py
- [x] T062 [US3] Exit gracefully with clear message on quota exhaustion in keyword_extractor.py

### HTTP Error Handling

- [x] T063 [US3] Log and skip URLs returning HTTP 404 in src/crawler.py
- [x] T064 [US3] Implement redirect loop detection (max 5 redirects) in src/crawler.py

### Error Summary

- [x] T065 [US3] Implement error summary report at end of run in keyword_extractor.py

**Checkpoint**: Resilient operation - errors handled, retries work, partial save on quota

---

## Phase 6: User Story 4 - Resume Interrupted Runs (Priority: P4)

**Goal**: Resume an interrupted extraction run without re-processing URLs

**Independent Test**: Interrupt a run mid-execution, restart with --cache-file, verify previously processed URLs are skipped

### Cache Management Implementation

- [x] T066 [US4] Implement cache file format (JSON with processed URLs + keywords) in src/cache.py
- [x] T067 [US4] Implement cache loading on startup (--cache-file) in src/cache.py
- [x] T068 [US4] Implement cache saving after each URL processed in src/cache.py
- [x] T069 [US4] Report skipped URLs count on resume in keyword_extractor.py
- [x] T070 [US4] Integrate cache with main orchestration in keyword_extractor.py

**Checkpoint**: Resume capability works - interrupted runs resume correctly

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Improvements that affect multiple user stories

- [x] T071 Write end-to-end integration test in tests/integration/test_end_to_end.py with mocked HTTP and API
- [x] T072 Verify CSV output matches expected format in end-to-end test
- [x] T073 Verify resume works correctly in end-to-end test
- [x] T074 Add usage docstring to keyword_extractor.py header
- [x] T075 Verify requirements.txt installs cleanly in fresh venv
- [x] T076 Implement progress logging every 10 URLs or 30 seconds in keyword_extractor.py
- [x] T077 Run quickstart.md validation - test all examples work

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies - can start immediately
- **Foundational (Phase 2)**: Depends on Setup completion - BLOCKS all user stories
- **User Story 1 (Phase 3)**: Depends on Foundational phase - MVP
- **User Story 2 (Phase 4)**: Depends on User Story 1 (extends crawler)
- **User Story 3 (Phase 5)**: Depends on User Story 1 (adds resilience to fetcher)
- **User Story 4 (Phase 6)**: Depends on User Story 1 (adds cache layer)
- **Polish (Phase 7)**: Depends on all user stories

### User Story Dependencies

- **User Story 1 (P1)**: Can start after Foundational (Phase 2) - No dependencies on other stories
- **User Story 2 (P2)**: Extends US1 crawler - can start after US1 checkpoint
- **User Story 3 (P3)**: Extends US1 fetcher - can start after US1 checkpoint
- **User Story 4 (P4)**: Extends US1 orchestration - can start after US1 checkpoint

### Within Each User Story

- Tests FIRST (T023-T025 for US1) - ensure they FAIL before implementation
- Crawler tasks before fetcher tasks
- Fetcher tasks before exporter tasks
- Exporter tasks before orchestration
- Story complete before moving to next priority

### Parallel Opportunities

- All Setup tasks T003-T004 can run in parallel
- All Foundational tasks T006-T014 and T020-T022 can run in parallel
- US1 tests T023-T025 can run in parallel
- US3 rate limiter tasks T053-T055 can run in parallel
- Different user stories US2/US3/US4 can start in parallel after US1 MVP

---

## Parallel Example: Foundational Phase

```bash
# Launch all URL utilities in parallel:
Task: "Implement normalize_url() in src/url_utils.py"
Task: "Implement is_same_domain() in src/url_utils.py"
Task: "Implement resolve_relative_url() in src/url_utils.py"

# Launch all credential tasks in parallel:
Task: "Implement load_credentials() in src/credentials.py"
Task: "Implement credential validation in src/credentials.py"
Task: "Implement build_client_config() in src/credentials.py"

# Launch all fixture creation in parallel:
Task: "Create HTML fixtures in tests/fixtures/html/"
Task: "Create test credential files in tests/fixtures/credentials/"
Task: "Create API response fixtures in tests/fixtures/api_responses/"
```

---

## Parallel Example: User Story 1 Tests

```bash
# Launch all US1 tests in parallel:
Task: "Write unit tests for exporter in tests/unit/test_exporter.py"
Task: "Write integration test for crawler in tests/integration/test_crawler.py"
Task: "Write integration test for keyword_fetcher in tests/integration/test_keyword_fetcher.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational (CRITICAL - blocks all stories)
3. Complete Phase 3: User Story 1
4. **STOP and VALIDATE**: Test User Story 1 independently
5. Tool crawls domain, fetches keywords, exports CSV

### Incremental Delivery

1. Complete Setup + Foundational → Foundation ready
2. Add User Story 1 → Test independently → MVP!
3. Add User Story 2 → Crawl scope controls
4. Add User Story 3 → Resilience and error handling
5. Add User Story 4 → Resume capability
6. Polish phase → End-to-end tests, documentation

### Parallel Team Strategy

With multiple developers after US1 MVP:

1. Team completes Setup + Foundational + US1 together
2. Once US1 is done:
   - Developer A: User Story 2 (crawl scope)
   - Developer B: User Story 3 (resilience)
   - Developer C: User Story 4 (resume)
3. Stories integrate independently

---

## Notes

- [P] tasks = different files, no dependencies
- [Story] label maps task to specific user story for traceability
- Each user story should be independently completable and testable
- Tests written first, verify they fail, then implement
- Commit after each task or logical group
- Stop at any checkpoint to validate story independently
- Total tasks: 77
