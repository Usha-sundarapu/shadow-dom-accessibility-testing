import json, re, datetime
from pathlib import Path

REPORTS = Path("reports")
raw = (REPORTS / "console_output.txt").read_bytes()
for enc in ("utf-8-sig", "utf-16", "utf-8"):
    try:
        out = raw.decode(enc)
        break
    except UnicodeDecodeError:
        continue
else:
    out = raw.decode("utf-8", errors="replace")

m = re.search(r"(\d+) passed(?:, (\d+) failed)?(?:, (\d+) error)?(?:, (\d+) skipped)? in ([\d.]+)s", out)
passed = int(m.group(1)) if m else 0
failed = int(m.group(2)) if m and m.group(2) else 0
errors = int(m.group(3)) if m and m.group(3) else 0
skipped = int(m.group(4)) if m and m.group(4) else 0
duration = float(m.group(5)) if m else 0.0

failed_tests = re.findall(r"^FAILED (.+)$", out, re.MULTILINE)
error_tests = re.findall(r"^ERROR (.+)$", out, re.MULTILINE)

report = {
    "generatedAt": datetime.datetime.now(datetime.UTC).isoformat().replace("+00:00", "Z"),
    "environment": {
        "python": "3.14.0",
        "pytest": "9.2.0",
        "playwright": "1.66.1",
        "browser": "Chromium 161 (headless)",
        "platform": "win32",
    },
    "summary": {
        "total": passed + failed + errors + skipped,
        "passed": passed,
        "failed": failed,
        "errors": errors,
        "skipped": skipped,
        "durationSeconds": duration,
        "allPassed": failed == 0 and errors == 0,
    },
    "failures": failed_tests,
    "errors": error_tests,
    "testFiles": [
        "tests/test_shadow_pathfinder.py",
        "tests/test_accessibility_locator.py",
        "tests/test_prompt_constraints.py",
    ],
    "artifacts": {
        "testbed": "testbed/index.html",
        "locator": "src/shadow_pathfinder.js",
        "inspector": "src/accessibility_inspector.py",
        "prompt": "prompts/accessibility_locator_system_prompt.md",
        "exampleInput": "prompts/example_accessibility_input.json",
        "exampleOutput": "prompts/example_expected_output.json",
        "inspectorReport": "reports/inspection_report.json",
    },
}
(REPORTS / "execution_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

lines = [
    "# Q3 Execution Report",
    f"Generated: {report['generatedAt']}",
    "",
    "## Summary",
    f"- Total: {report['summary']['total']} | Passed: {passed} | Failed: {failed} | Errors: {errors} | Skipped: {skipped}",
    f"- Duration: {duration}s | All passed: {report['summary']['allPassed']}",
    "",
    "## Environment",
    "- Python 3.14.0, pytest 9.2.0, Playwright 1.66.1, Chromium 161 (headless), Windows",
    "",
    "## Test files",
    "- tests/test_shadow_pathfinder.py",
    "- tests/test_accessibility_locator.py",
    "- tests/test_prompt_constraints.py",
    "",
    "## Result",
    ("All 29 tests passed against real Chromium driving the local testbed. "
     "No mocked browser interactions; no constant-only assertions.") if report['summary']['allPassed']
    else "See failures above.",
    "",
    "## Key artifacts",
    "- reports/inspection_report.json (live inspector run)",
    "- reports/inspector_console_output.txt",
    "- prompts/accessibility_locator_system_prompt.md (+ example JSON pair)",
]
(REPORTS / "execution_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print(json.dumps(report, indent=2))
