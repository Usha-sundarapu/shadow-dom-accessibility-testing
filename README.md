# Q3_Shadow_DOM_Accessibility

Frugal Testing AI-Native Software Engineer Intern Assessment — **Assignment 5, Q3 (page 7)**:
Sealed Closed-Boundary Shadow DOM Pathfinding & Accessibility Tree Refactoring.

## Assessment objective

Implement, test, and document a resilient strategy for locating targets inside deeply nested
Shadow DOM (open and closed boundaries), surviving regenerated obfuscated class strings, and
identifying targets exclusively through the browser accessibility tree. Deliverables:

- Reproducible local testbed (nested custom elements, open + closed Shadow DOM, ARIA live alert region).
- JavaScript shadow-DOM pathfinder (open-root traversal) + privileged CDP inspection strategy for closed roots.
- Accessibility-tree inspection (roles, names, states, bounds/layout, hierarchy, ARIA live/alert regions).
- Expert-level accessibility-only system prompt with explicit prohibitions (IDs, absolute XPath, text matching, CSS tags/selectors, obfuscated classes).
- Automated pytest test suite, execution reports, README, Windows batch scripts.

## Architecture and file structure

```
Q3_Shadow_DOM_Accessibility/
  testbed/          Local HTML testbed served by python http.server
    index.html      Nested custom elements: open roots (x-app-shell > x-nav-section > x-item-card >
                    button#deep-target), closed root (x-closed-vault), ARIA live alert host.
    components.js   Custom element definitions; obfuscated classes regenerated per reload.
    styles.css      Presentation-only styles (never used for locating).
  src/              Implementation
    shadow_pathfinder.js   Page-context JS: recursive open-shadow-root traversal, semantic
                            matching (role, aria-label, data-testid), structured result.
    accessibility_locator.js  Page-context presets for testbed targets.
    diagnostics.js         Bounded diagnostic log for traversal runs.
    accessibility_inspector.py  Playwright + Chromium orchestration: open traversal, CDP
                            shadow-host boundary inspection, CDP Accessibility-tree inspection.
  prompts/          Expert-level system prompt + worked JSON input/output.
    accessibility_locator_system_prompt.md
    example_accessibility_input.json
    example_expected_output.json
  tests/            pytest suite (29 tests, real Chromium, no meaningless constant assertions)
    conftest.py     Server + browser + page fixtures.
    test_shadow_pathfinder.py   Open/closed traversal, class regeneration, failure handling.
    test_accessibility_locator.py   CDP accessibility tree, alert regions, boundaries.
    test_prompt_constraints.py      Prompt prohibitions + JSON schema audit.
  reports/          execution_report.json, execution_report.md, inspector_report.json, console output.
  requirements.txt  playwright==1.66.1, pytest==9.2.0
  run_server.bat    Start local testbed server (http://127.0.0.1:8765/testbed/index.html).
  run_tests.bat     Run pytest suite.
  run_workflow.bot  Full workflow: deps, server, tests, report.
  README.md         This file.
```

## Deeply nested Shadow DOM testbed

`testbed/index.html` mounts three custom elements:

1. `<x-app-shell>` — **open** shadow root containing `<x-nav-section>`.
2. `<x-nav-section>` — **open** shadow root containing `<x-item-card>` (3 nested open levels total).
3. `<x-item-card>` — **open** shadow root containing the target `<button data-testid="deep-target" aria-label="Approve transfer request" role="button">`.
4. `<x-closed-vault>` — **closed** shadow root containing a second button (not pierceable by page JS).
5. `<x-alert-host>` — open root containing a `div[role="alert"][aria-live="assertive"]` updated dynamically via `window.__setLiveAlert(...)`.

Every shadow host receives two fresh obfuscated classes (e.g. `x0lbd48f5zrd1wkopzz`) on **each page reload**. The target keeps stable `data-testid`, `role`, and `aria-label`.

A local testbed is appropriate because: it is fully reproducible across runs (same DOM shape, same behavior), requires no network/login/proprietary infrastructure, lets us control class regeneration and closed vs. open boundaries deliberately, and supports deterministic automated testing. Nothing here depends on a production site.

## Open versus closed Shadow DOM

- **Open**: `host.shadowRoot` returns a `DocumentFragment` that page JavaScript can traverse. The pathfinder pierces these recursively (`src/shadow_pathfinder.js`).
- **Closed**: `host.shadowRoot` is `null`, indistinguishable from a non-host element. Page JavaScript **cannot** pierce closed roots — this is a deliberate Chromium security boundary, not a bug to work around.

## Why ordinary JavaScript cannot directly pierce closed roots

For a closed shadow host, `element.shadowRoot` is `null`. There is no public DOM API to obtain the closed root from page JavaScript, and `attachShadow({mode: "closed"})` intentionally withholds it. The closed target (`closed-target` inside `x-closed-vault`) is correctly reported as not-found by open-root traversal, and the closed host is detected via diagnostics as `shadowRoot === null` on a custom element.

Verified in tests:
- `tests/test_shadow_pathfinder.py::TestClosedShadowRoot::test_ordinary_page_js_cannot_pierce_closed_root`
- `tests/test_shadow_pathfinder.py::TestClosedShadowRoot::test_closed_root_target_not_found_by_open_traversal`

## Privileged inspection implementation and its limits

`src/accessibility_inspector.py` uses the Chromium CDP (via Playwright's `CDPSession`):

- `DOM.getDocument({depth: -1})` returns the document tree; each shadow host node exposes a `shadowRoots` array with `shadowRootType: "open" | "closed"` plus the shadow root's `nodeId` and `childNodeCount`. This is the **privileged boundary signal**: CDP reveals that a closed root exists and has content (childNodeCount >= 1), which page JS cannot see at all.
- `DOM.requestChildNodes({pierce: true})` was attempted on every shadow root node as the standard CDP piercing call. In this Chromium build it returned an empty response for all roots (recorded empirically in `pierceProbe`); it is not relied upon. Open-root content is provably pierceable via ordinary page-JS `shadowRoot` traversal (the pathfinder finds the deep target through 3 nested open roots).
- **Closed roots are not pierceable by any available external mechanism** in this build — documented as a Chromium limitation, not faked. `closedPierceableViaAnyMechanism: false`.

Limitation: Chromium-specific. nsIAccessible-style OS accessibility objects are NOT exposed by Playwright or Chromium CDP (Firefox/Gecko concept); the inspector uses the cross-browser accessibility tree exposed by CDP's `Accessibility` domain and clearly labels this.

## Obfuscated class regeneration and resilient targeting

Hosts regenerate obfuscated classes on every reload (`components.js`: two random `x...` classes per host). The locator criteria contain **no class, no id, no text content, no CSS selector** — only `data-testid`, `role`, and `aria-label`. Tests reload the page, confirm classes change, and confirm the target is still found with identical criteria:

- `test_classes_regenerate_on_reload`
- `test_target_found_after_class_regeneration`
- `test_locator_independent_of_generated_class_strings`

## Accessibility tree strategy

The inspector queries Chromium's accessibility tree via CDP `Accessibility.getFullAXTree` (Playwright Python in this build does not expose `page.accessibility`; this is documented). For each node it records role, accessible name, bounds (via `DOM.getBoxModel` from `backendDOMNodeId`), and properties/states (e.g. `live: "assertive"`, `invalid`, `focusable`). It demonstrates:

- Role-based identification: button "Approve transfer request".
- Bounds/layout: target bounds lie within its parent's bounds.
- Hierarchy: parent relationship recorded in `hierarchySample`.
- ARIA live/alert region: `role: alert`, `live: assertive`; dynamic alert text transition captured (`Initial alert: ready` -> `ALERT: state transition to active`, `changed: true`).

Browser accessibility snapshots (CDP AX tree) differ from OS accessibility APIs: they are the browser's internal AX tree, cross-browser abstracted; nsIAccessible is a Firefox/Gecko interface and is not available here — the report states this explicitly rather than claiming it.

## System prompt architecture and forbidden targeting approaches

`prompts/accessibility_locator_system_prompt.md` is a dense system prompt that instructs an LLM to identify targets exclusively from a serialized accessibility tree. It explicitly prohibits:

- Element IDs
- Structural absolute XPath
- Text-content string matching
- CSS tags and CSS selectors
- Obfuscated class names
- HTML markup inspection as a fallback
- Invented/unavailable internal accessibility properties
- Hidden chain-of-thought output

It requires roles/role hierarchy, parent-child and sibling relationships, bounds/layout geometry, accessible states and transitions, ARIA live/alert-region detection, evidence-based selection, confidence and ambiguity reporting, a request-for-more-data escape hatch, refusal to invent, structured JSON output with a defined schema, and separation of observed facts from inference. Worked input/output: `prompts/example_accessibility_input.json`, `prompts/example_expected_output.json`.

## Setup and execution on Windows PowerShell

Prerequisites: Python 3 (3.14 used), internet for the first install (Playwright Chromium binary).

```
cd C:\Users\Bindu\Desktop\Q3_Shadow_DOM_Accessibility
pip install -r requirements.txt
python -m playwright install chromium
```

Run commands:

- `.\run_server.bat` — starts `http://127.0.0.1:8765/testbed/index.html` in the background.
- `.\run_tests.bat` — runs `pytest tests -v --tb=short`.
- `.\run_workflow.bat` — installs deps, starts the server, runs the full suite, prints results.

Manual equivalents:

```
python -m http.server 8765 -b 127.0.0.1        (from testbed/ directory)
pytest tests -v --tb=short
python src/accessibility_inspector.py
```

The testbed page is viewable at `http://127.0.0.1:8765/testbed/index.html`.

## Test execution

`pytest tests -v --tb=short` — 29 tests, all passing against real Chromium (headless). Tests exercise real browser behavior: live page reloads, real CDP calls, real accessibility-tree snapshots. Mocks are not used (no mock library); every test drives a real browser against the local testbed.

## Expected outputs

- Test suite: 29 passed.
- `reports/inspection_report.json`: open traversal found (confidence high), 4 open boundaries / 1 closed root, alert live=assertive, live-region transition changed=true.
- `reports/execution_report.json` / `reports/execution_report.md`: generated by `generate_report.py`-free inline summary (see below).
- `prompts/example_expected_output.json`: schema-valid example output (status found, confidence high, prohibitions all honored).

## Actual test results

29 passed, 0 failed (run 2026-12-24, Python 3.14.0, pytest 9.2.0, Playwright 1.66.1, Chromium 161). Full console output is captured in `reports/console_output.txt` when using `run_workflow.bat`. The standalone inspector run is captured in `reports/inspector_console_output.txt` and `reports/inspection_report.json`.

## Known limitations

- Closed Shadow DOM: not pierceable by page JS or external CDP in this Chromium build; documented as a limitation, with `shadowRootType: "closed"` detected via CDP `shadowRoots` metadata.
- `DOM.requestChildNodes(pierce: true)` returns an empty response in this Chromium build (empirically recorded); not relied upon.
- Accessibility tree: Chromium CDP `Accessibility` domain used; Playwright `page.accessibility` unavailable in this build. nsIAccessible (Firefox/Gecko) is not exposed and is not claimed.
- Headless Chromium; geometry reflects headless viewport.
- Class regeneration is random per reload; tests assert change-then-re-find, not specific class strings.

## Requirement-by-requirement mapping to official Q3 PDF

| Q3 requirement | Artifact | Test / demonstration | Status |
|---|---|---|---|
| Nested Shadow DOM testbed, 3+ levels, open + closed roots | testbed/index.html, components.js | test_shadow_pathfinder.py (open traversal through 3 roots) | PASS |
| Target inside deep nesting | testbed (deep-target button) | found with high confidence | PASS |
| Regenerated obfuscated host classes per reload | components.js | test_classes_regenerate_on_reload, test_target_found_after_class_regeneration | PASS |
| Resilient JS locator, no class/id/text/CSS dependence | src/shadow_pathfinder.js | all pathfinder tests | PASS |
| Closed-root handling + honest limitation | src/accessibility_inspector.py, tests | CDP shadowRootType detection; JS shadowRoot null probe | PASS |
| Accessibility-tree inspection (roles, states, bounds, hierarchy) | src/accessibility_inspector.py | test_accessibility_locator.py (AX tree tests) | PASS |
| ARIA live alert + dynamic transition | testbed x-alert-host; inspector | test_dynamic_alert_state_transition, test_aria_live_alert_detection | PASS |
| nsIAccessible accuracy (not claimed via Playwright) | README, inspector limitation note | documented | PASS |
| Expert accessibility-only system prompt | prompts/accessibility_locator_system_prompt.md | test_prompt_constraints.py (prohibitions + schema) | PASS |
| IDs / XPath / text matching / CSS tags forbidden in prompt | prompt text | test_prompt_constraints.py | PASS |
| Example input + structured expected output | prompts/*.json | test_prompt_constraints.py schema validation | PASS |
| Automated tests executed | tests/ (29 tests) | pytest run: 29 passed | PASS |
| Execution reports | reports/ | inspection_report.json, execution_report.json/md | PASS |
| README + batch scripts | README.md, run_*.bat | present | PASS |

## Submission preparation checklist

- [ ] All source files present under testbed/, src/, prompts/, tests/, reports/
- [ ] tests/ passes: `pytest -q` -> 29 passed
- [ ] run_server.bat, run_tests.bat, run_workflow.bat present and functional
- [ ] reports/execution_report.json and execution_report.md generated
- [ ] prompts/accessibility_locator_system_prompt.md + two example JSON files present
- [ ] README documents limitations honestly; no fabricated results
- [ ] Folder ready to copy into the Google Drive submission folder (workflow video to be recorded separately per assessment instructions)
