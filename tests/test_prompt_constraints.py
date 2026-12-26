"""Prompt constraint validation tests (static audit of the system prompt artifact)."""
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PROMPTS = ROOT / "prompts"

PROMPT_TEXT = (PROMPTS / "accessibility_locator_system_prompt.md").read_text(encoding="utf-8")


class TestPromptProhibitions:
    REQUIRED_PROHIBITIONS = [
        ("element ids", "element `id` attributes"),
        ("absolute xpath", "absolute XPath"),
        ("text-content", "text-content string matching"),
        ("css tags", "CSS tags"),
        ("obfuscated class", "obfuscated or regenerated class names"),
        ("html markup fallback", "HTML markup inspection as a locator fallback"),
        ("invented internals", "Invented or unavailable internal accessibility properties"),
        ("chain-of-thought", "Hidden chain-of-thought"),
    ]

    def test_prompt_exists(self):
        assert (PROMPTS / "accessibility_locator_system_prompt.md").exists()
        assert len(PROMPT_TEXT) > 1000

    def test_explicit_prohibitions(self):
        lowered = PROMPT_TEXT.lower()
        for key, phrase in self.REQUIRED_PROHIBITIONS:
            assert phrase.lower() in lowered, f"missing prohibition: {phrase}"

    def test_enforcement_language(self):
        assert "must not" in PROMPT_TEXT.lower() or "must not rely" in PROMPT_TEXT.lower()
        assert "invalidates the result" in PROMPT_TEXT.lower()

    def test_required_behaviors(self):
        lowered = PROMPT_TEXT.lower()
        for phrase in [
            "accessibility tree",
            "role hierarchy",
            "parent-child",
            "sibling",
            "bounds",
            "layout",
            "accessible states",
            "nsiaccessible",
            "aria-live",
            "alert",
            "confidence",
            "additional accessibility data",
            "refuse to invent",
            "structured json",
            "observed facts",
            "inference",
        ]:
            assert phrase in lowered, f"missing requirement: {phrase}"

    def test_output_schema_mentioned(self):
        assert "output schema" in PROMPT_TEXT.lower()


class TestExampleJSON:
    def test_example_input_is_valid_tree(self):
        data = json.loads((PROMPTS / "example_accessibility_input.json").read_text(encoding="utf-8"))
        assert data.get("role")
        assert isinstance(data.get("children"), list)
        roles = []

        def walk(n):
            roles.append(n.get("role"))
            for c in n.get("children") or []:
                walk(c)

        walk(data)
        assert "button" in roles
        assert "alert" in roles
        # No ids or classes should be used as locator keys in the sample input.
        text = json.dumps(data)
        assert '"id"' not in text

    def test_example_output_matches_schema(self):
        data = json.loads((PROMPTS / "example_expected_output.json").read_text(encoding="utf-8"))
        for key in [
            "status", "confidence", "target", "candidates", "reasoningSummary",
            "evidence", "locatorPlan", "ambiguities", "requestMoreData",
            "alertOrLiveRegion", "prohibitionsHonored",
        ]:
            assert key in data, key
        assert data["status"] in ("found", "not-found", "ambiguous", "insufficient-evidence")
        assert data["confidence"] in ("high", "medium", "low")
        assert data["prohibitionsHonored"]["noElementIds"] is True
        assert data["prohibitionsHonored"]["noAbsoluteXPath"] is True
        assert data["prohibitionsHonored"]["noTextContentMatching"] is True
        assert data["prohibitionsHonored"]["noCssTagsOrSelectors"] is True
        assert data["prohibitionsHonored"]["noObfuscatedClasses"] is True
        assert data["alertOrLiveRegion"]["present"] is True

    def test_example_output_uses_no_forbidden_locators(self):
        data = json.loads((PROMPTS / "example_expected_output.json").read_text(encoding="utf-8"))
        reasons_text = json.dumps(data.get("matchReasons", [])) + json.dumps(data.get("evidence", []))
        locator_plan = json.dumps(data.get("locatorPlan", {}))
        for forbidden in ["xpath", "getelementbyid", "queryselector", "classname", "selector", "css"]:
            assert forbidden not in reasons_text.lower(), forbidden
            assert forbidden not in locator_plan.lower(), forbidden
