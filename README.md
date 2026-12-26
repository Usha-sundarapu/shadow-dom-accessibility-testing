# Sealed Closed-Boundary Shadow DOM Pathfinding & Accessibility Tree Refactoring

**Frugal Testing — AI-Native Software Engineer Intern Assessment | Assignment 5, Q3**

A reproducible browser-testing project demonstrating resilient target discovery across deeply nested Shadow DOM, accessibility-tree inspection, and strict accessibility-only locator generation.

![System Architecture](arc.png)

## Project Overview

Modern web applications often use nested Web Components, Shadow DOM boundaries, and dynamically generated class names. These implementation details can make conventional locators fragile.

This project builds a controlled local testbed and validates a locator strategy that relies on stable semantic attributes and browser accessibility information rather than generated CSS classes or brittle page structure.

### Objectives

- Build a reproducible testbed containing nested open Shadow DOM, a closed Shadow DOM boundary, and an ARIA live-alert region.
- Traverse open Shadow DOM recursively and locate a deeply nested target using semantic attributes.
- Inspect closed-root boundary metadata through Chromium DevTools Protocol (CDP), while accurately documenting access limitations.
- Inspect the browser accessibility tree for roles, accessible names, states, bounds, hierarchy, and live-region information.
- Define an accessibility-only locator system prompt with explicit prohibited targeting methods.
- Validate behavior with automated pytest tests and structured execution reports.

## System Architecture

The workflow is organized into five stages:

1. **Local HTML Testbed** — Reproducible custom elements, nested Shadow DOM, regenerated obfuscated classes, and a dynamic ARIA alert.
2. **JavaScript Shadow DOM Pathfinder** — Recursive traversal through open roots and semantic matching using role, accessible label, and `data-testid`.
3. **Playwright + Chromium CDP Inspector** — Browser orchestration, Shadow DOM boundary metadata, and accessibility-tree retrieval.
4. **Accessibility Tree Analysis** — Role, accessible name, state, bounds/layout, hierarchy, and live-alert transition inspection.
5. **Accessibility-Only Locator Prompt** — Produces structured locator results using accessibility-tree evidence and avoids prohibited selector-based approaches.

## Repository Structure

```text
Q3_Shadow_DOM_Accessibility/
├── testbed/
│   ├── index.html
│   ├── components.js
│   └── styles.css
├── src/
│   ├── shadow_pathfinder.js
│   ├── accessibility_locator.js
│   ├── diagnostics.js
│   └── accessibility_inspector.py
├── prompts/
│   ├── accessibility_locator_system_prompt.md
│   ├── example_accessibility_input.json
│   └── example_expected_output.json
├── tests/
│   ├── conftest.py
│   ├── test_shadow_pathfinder.py
│   ├── test_accessibility_locator.py
│   └── test_prompt_constraints.py
├── reports/
│   ├── execution_report.json
│   ├── execution_report.md
│   ├── inspection_report.json
│   ├── console_output.txt
│   ├── inspector_console_output.txt
│   └── generate_report.py
├── requirements.txt
├── run_server.bat
├── run_tests.bat
├── run_workflow.bat
├── arc.png
└── README.md
```

## Testbed Scenarios

The local testbed includes:

- `x-app-shell` → `x-nav-section` → `x-item-card`: three nested open Shadow DOM levels leading to a target button.
- `x-closed-vault`: a closed Shadow DOM host containing a separate button.
- `x-alert-host`: an open-root ARIA alert region with `role="alert"` and `aria-live="assertive"`.
- Regenerated obfuscated host classes on each page reload.

The primary target is a button identified through stable semantic information such as its role, accessible label, and `data-testid`.

## Implementation

### Open Shadow DOM Traversal

The JavaScript pathfinder recursively traverses accessible open Shadow DOM roots and applies semantic matching. It is designed to remain stable when generated class strings change between reloads.

### Closed Shadow DOM Boundary Handling

Ordinary page JavaScript cannot access a closed root through `host.shadowRoot`; the property returns `null` by design. The inspector uses Chromium CDP metadata to identify closed-root boundaries and report their presence.

**The project does not claim to pierce closed Shadow DOM when the browser does not expose its contents.** This limitation is tested and documented rather than bypassed or simulated.

### Accessibility Tree Inspection

The inspector uses Chromium's CDP Accessibility domain to retrieve the browser accessibility tree and records relevant information, including:

- Roles and accessible names
- Accessibility states and properties
- Element bounds and layout information
- Parent-child hierarchy
- ARIA live and alert-region properties
- Dynamic alert-state transitions

The report distinguishes Chromium's browser accessibility tree from platform-specific APIs such as Firefox/Gecko `nsIAccessible`.

### Accessibility-Only Locator Prompt

The system prompt requires evidence-based locator selection from serialized accessibility-tree data. It prohibits reliance on:

- Element IDs
- Absolute XPath
- Visible-text matching
- CSS tags or selectors
- Obfuscated or dynamically generated classes
- HTML inspection as a fallback
- Invented accessibility properties

It also requires structured JSON output, confidence and ambiguity reporting, separation of observed facts from inference, and a request-for-more-data path when evidence is insufficient.

## Requirements

- Python 3
- Playwright
- pytest
- Chromium installed through Playwright

Dependencies are pinned in `requirements.txt`.

## Run on Windows

Open PowerShell in the project directory:

```powershell
pip install -r requirements.txt
python -m playwright install chromium
```

### Start the Testbed

```powershell
.\run_server.bat
```

The testbed is available at:

`http://127.0.0.1:8765/testbed/index.html`

### Run the Tests

```powershell
.\run_tests.bat
```

Or run pytest directly:

```powershell
pytest tests -v --tb=short
```

### Run the Full Workflow

```powershell
.\run_workflow.bat
```

### Run the Browser Inspector

```powershell
python src/accessibility_inspector.py
```

## Test Results

**Recorded result: 29 tests passed, 0 failed.**

The suite exercises real headless Chromium behavior through Playwright, including:

- Recursive traversal through nested open Shadow DOM
- Closed-root boundary handling and honest not-found behavior for page-JavaScript traversal
- Resilience to regenerated obfuscated classes
- Accessibility-tree inspection and alert-region detection
- Prompt prohibitions and structured-output validation

Captured outputs are stored under `reports/`.

## Reports and Evidence

- `reports/execution_report.json` — Machine-readable test execution summary
- `reports/execution_report.md` — Human-readable execution report
- `reports/inspection_report.json` — Browser inspection findings
- `reports/console_output.txt` — Test workflow console output
- `reports/inspector_console_output.txt` — Inspector console output

## Known Limitations

- Closed Shadow DOM content is not directly accessible through ordinary page JavaScript.
- In the tested Chromium build, CDP exposes closed-root boundary metadata, but the attempted child-node piercing call did not reveal closed-root contents.
- The accessibility tree is Chromium's CDP browser accessibility representation; it is not an OS-level accessibility API.
- Tests run in headless Chromium, so reported geometry reflects the configured headless viewport.
- Generated class values are random; tests validate that they change and that semantic targeting remains stable.

## Requirement Coverage

| Assessment requirement | Implementation / evidence |
|---|---|
| Reproducible nested testbed with open and closed roots | `testbed/` |
| Deep target discovery through open Shadow DOM | `src/shadow_pathfinder.js`, pathfinder tests |
| Regenerated obfuscated classes | `testbed/components.js`, reload-resilience tests |
| Closed-root boundary handling | CDP inspector and boundary tests |
| Accessibility-tree roles, names, states, bounds, hierarchy | `src/accessibility_inspector.py`, accessibility tests |
| ARIA live-alert detection and transition | Testbed alert host, inspector, tests |
| Accessibility-only prompt and explicit prohibitions | `prompts/`, prompt-constraint tests |
| Automated tests and execution reports | `tests/`, `reports/` |
| Windows execution scripts and documentation | `run_*.bat`, this README |

## Reproducibility and Scope

This project uses a controlled local testbed. It does not claim production-site monitoring, universal closed-root access, or capabilities that are unavailable in the tested browser environment.

---
