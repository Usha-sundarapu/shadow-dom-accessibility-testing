"""Tests for the Shadow DOM pathfinder (open/closed roots, class regeneration resilience)."""
import json
import math
from pathlib import Path

import pytest

CRITERIA_DEEP = {
    "testid": "deep-target",
    "role": "button",
    "name": "Approve transfer request",
}


def _inject(page):
    """Reload-safe script injection (fixture wrappers are not directly callable)."""
    js = ""
    for name in ["diagnostics.js", "shadow_pathfinder.js", "accessibility_locator.js"]:
        js += (Path(__file__).resolve().parent.parent / "src" / name).read_text(encoding="utf-8") + "\n"
    page.add_script_tag(content=js)


def _find(page, criteria, timeout_ms=8000, max_levels=None):
    args = {"criteria": criteria, "timeoutMs": timeout_ms}
    if max_levels is not None:
        args["maxLevels"] = max_levels
    return page.evaluate(
        "(args) => window.shadowPathfinder.findTarget(document, args.criteria, args)",
        args,
    )


def _host_classes(page):
    return page.evaluate(
        "() => Array.from(document.querySelectorAll('x-app-shell, x-closed-vault, x-alert-host')).map(h => ({tag: h.localName, class: h.className, shadowRoot: Boolean(h.shadowRoot)}))"
    )


class TestOpenShadowTraversal:
    def test_basic_open_shadow_traversal_finds_target(self, page, inject_locator):
        result = _find(page, CRITERIA_DEEP)
        assert result["status"] == "found", result
        assert result["target"]["testid"] == "deep-target"
        assert result["target"]["role"] == "button"
        assert result["target"]["ariaLabel"] == "Approve transfer request"
        assert result["confidence"] in ("high", "medium")
        assert result["elapsedMs"] >= 0

    def test_deep_nested_open_root_traversal(self, page, inject_locator):
        result = _find(page, CRITERIA_DEEP)
        boundaries = result["boundaries"]
        open_boundaries = [b for b in boundaries if b.get("mode") == "open"]
        # Three nested open roots: x-app-shell > x-nav-section > x-item-card
        assert len(open_boundaries) >= 3, boundaries
        assert all(b.get("pierceable") is True for b in open_boundaries)
        assert result["target"]["isConnected"] is True

    def test_traversal_path_contains_boundary_information(self, page, inject_locator):
        result = _find(page, CRITERIA_DEEP)
        path = result["traversalPath"]
        assert len(path) >= 1
        modes = {p.get("shadowBoundary") for p in path}
        assert "open" in modes, path


class TestClosedShadowRoot:
    def test_ordinary_page_js_cannot_pierce_closed_root(self, page, inject_locator):
        probe = page.evaluate(
            "() => { const h = document.querySelector('x-closed-vault'); return { localName: h.localName, shadowRoot: Boolean(h.shadowRoot), attachedShadow: typeof h.attachShadow === 'function' }; }"
        )
        assert probe["shadowRoot"] is False, probe
        assert probe["attachedShadow"] is True

    def test_closed_root_target_not_found_by_open_traversal(self, page, inject_locator):
        result = _find(page, {"testid": "closed-target", "role": "button", "name": "Reveal secret"})
        assert result["status"] == "not-found", result
        assert result["target"] is None
        assert isinstance(result["diagnostics"], list)
        # Closed host detected as inaccessible in diagnostics.
        closed = [d for d in result["diagnostics"] if "inaccessible" in str(d.get("message", "")).lower() or "closed" in str(d.get("message", "")).lower()]
        assert len(closed) >= 1, result["diagnostics"]

    def test_structured_result_and_diagnostic_output(self, page, inject_locator):
        result = _find(page, CRITERIA_DEEP)
        required = ["status", "target", "traversalPath", "boundaries", "confidence", "diagnostics", "errors", "elapsedMs"]
        for key in required:
            assert key in result, result
        assert isinstance(result["diagnostics"], list)
        assert isinstance(result["errors"], list)
        assert result["status"] in ("found", "not-found", "timeout", "error")


class TestClassRegenerationResilience:
    def test_classes_regenerate_on_reload(self, page, inject_locator):
        before = _host_classes(page)
        page.reload(wait_until="networkidle")
        after = _host_classes(page)
        changed = [b for b in after if b not in before]
        assert len(changed) >= 1, f"classes did not regenerate: before={before} after={after}"

    def test_target_found_after_class_regeneration(self, page, inject_locator):
        _find(page, CRITERIA_DEEP)
        page.reload(wait_until="networkidle")
        _inject(page)
        result = _find(page, CRITERIA_DEEP)
        assert result["status"] == "found", result
        assert result["target"]["testid"] == "deep-target"

    def test_locator_independent_of_generated_class_strings(self, page, inject_locator):
        result = _find(page, CRITERIA_DEEP)
        assert result["status"] == "found"
        # Criteria contain no class/id/text selectors; confirmation that resolution used
        # semantic attributes only is implicit in matchReasons.
        reasons = result["target"].get("matchReasons", [])
        assert any("data-testid" in r for r in reasons), reasons


class TestMissingTargetAndFailures:
    def test_missing_target_returns_not_found_safely(self, page, inject_locator):
        result = _find(page, {"testid": "does-not-exist", "role": "button", "name": "Nope"})
        assert result["status"] == "not-found", result
        assert result["target"] is None
        assert result["errors"] or len(result["diagnostics"]) >= 1

    def test_timeout_handling(self, page, inject_locator):
        result = _find(page, CRITERIA_DEEP, timeout_ms=50, max_levels=2)
        assert result["status"] in ("not-found", "timeout"), result

    def test_detached_node_skipped_without_crash(self, page, inject_locator):
        page.evaluate("document.querySelector('x-app-shell').remove()")
        result = _find(page, CRITERIA_DEEP)
        assert result["status"] in ("not-found", "error"), result

    def test_reproducible_across_consecutive_runs(self, page, inject_locator):
        r1 = _find(page, CRITERIA_DEEP)
        r2 = _find(page, CRITERIA_DEEP)
        assert r1["status"] == r2["status"] == "found"
        assert r1["target"]["testid"] == r2["target"]["testid"]
