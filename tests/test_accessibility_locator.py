"""Accessibility-tree inspection tests via Chromium CDP Accessibility domain.

Note: Playwright Python (this version) does not expose page.accessibility, so the
Chromium CDP Accessibility domain is used directly. This is Chromium-specific and
is documented as such in the README. It exposes the browser accessibility tree
(roles, names, properties/states, hierarchy) but NOT OS-native nsIAccessible
objects.
"""
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PROMPTS = ROOT / "prompts"
REPORTS = ROOT / "reports"


def _ax_session(page):
    client = page.context.new_cdp_session(page)
    client.send("Accessibility.enable")
    return client


def _ax_nodes(page):
    client = _ax_session(page)
    tree = client.send("Accessibility.getFullAXTree")
    client.detach()
    return tree["nodes"]


def _ax_index(nodes):
    by_id = {n["nodeId"]: n for n in nodes}
    children = {n["nodeId"]: [] for n in nodes}
    roots = []
    for n in nodes:
        pid = n.get("parentId")
        if pid and pid in by_id:
            children[pid].append(n["nodeId"])
        else:
            roots.append(n["nodeId"])
    return by_id, children, roots


def _walk_ax(by_id, children, nid, callback):
    callback(by_id[nid])
    for cid in children.get(nid, []):
        _walk_ax(by_id, children, cid, callback)


def _node_role(node):
    return (node.get("role") or {}).get("value")


def _node_name(node):
    return (node.get("name") or {}).get("value")


def _node_properties(node):
    props = {}
    for p in node.get("properties") or []:
        v = p.get("value")
        props[p["name"]] = v.get("value") if isinstance(v, dict) else v
    return props


def _node_bounds(client, node):
    """Best-effort layout geometry via DOM.getBoxModel from the AX node's DOM node."""
    bdnid = node.get("backendDOMNodeId")
    if bdnid is None:
        return None
    try:
        resolved = client.send("DOM.resolveNode", {"backendNodeId": bdnid})
        object_id = resolved["object"]["objectId"]
        box = client.send("DOM.getBoxModel", {"objectId": object_id})
        content = box["model"]["content"]
        xs = content[0::2]
        ys = content[1::2]
        return {
            "x": min(xs), "y": min(ys),
            "width": max(xs) - min(xs), "height": max(ys) - min(ys),
        }
    except Exception:
        return None


class TestAccessibilityTreeIdentification:
    def test_ax_tree_exposes_roles_names_properties_hierarchy(self, page):
        nodes = _ax_nodes(page)
        by_id, children, roots = _ax_index(nodes)
        roles, names, with_props = [], [], 0

        def collect(nid):
            nonlocal with_props
            n = by_id[nid]
            roles.append(_node_role(n))
            nm = _node_name(n)
            if nm:
                names.append(nm)
            if _node_properties(n):
                with_props += 1
            for cid in children.get(nid, []):
                collect(cid)

        for r in roots:
            collect(r)
        assert "button" in roles, roles
        assert "Approve transfer request" in names, names
        assert with_props >= 1, "no accessible state/properties exposed"

    def test_role_based_target_identification(self, page):
        nodes = _ax_nodes(page)
        by_id, children, roots = _ax_index(nodes)
        found = []

        def collect(nid):
            n = by_id[nid]
            if _node_role(n) == "button" and _node_name(n) == "Approve transfer request":
                found.append(n)
            for cid in children.get(nid, []):
                collect(cid)

        for r in roots:
            collect(r)
        assert len(found) == 1, found
        node = found[0]
        assert "parentId" in node  # structural relationship present

    def test_accessibility_hierarchy_and_relative_layout(self, page):
        nodes = _ax_nodes(page)
        by_id, children, roots = _ax_index(nodes)
        target = None
        client = _ax_session(page)
        try:
            for r in roots:
                def collect(nid):
                    nonlocal target
                    n = by_id[nid]
                    if _node_role(n) == "button" and _node_name(n) == "Approve transfer request":
                        target = n
                    for cid in children.get(nid, []):
                        collect(cid)

                collect(r)
            assert target is not None
            parent = by_id.get(target.get("parentId")) if target.get("parentId") else None
            assert parent is not None, "parent relationship missing in AX tree"
            tb = _node_bounds(client, target)
            pb = _node_bounds(client, parent)
            assert tb is not None, "bounds unavailable for target"
            assert pb is not None, "bounds unavailable for parent"
            assert pb["x"] <= tb["x"] and pb["y"] <= tb["y"], (pb, tb)
        finally:
            client.detach()

    def test_aria_live_alert_detection(self, page):
        nodes = _ax_nodes(page)
        alerts = [n for n in nodes if _node_role(n) == "alert"]
        assert len(alerts) >= 1, "no ARIA alert/live region in accessibility tree"
        alert = alerts[0]
        props = _node_properties(alert)
        assert props.get("live") == "assertive", props

    def test_dynamic_alert_state_transition(self, page):
        before_text = page.evaluate(
            "() => document.querySelector('x-alert-host').shadowRoot.querySelector('[aria-live=assertive]').textContent"
        )
        page.evaluate("window.__setLiveAlert('ALERT: state transition to active')")
        page.wait_for_timeout(300)
        nodes = _ax_nodes(page)
        alerts = [n for n in nodes if _node_role(n) == "alert"]
        assert len(alerts) >= 1
        assert any((_node_properties(a).get("live") == "assertive") for a in alerts)
        after_text = page.evaluate(
            "() => document.querySelector('x-alert-host').shadowRoot.querySelector('[aria-live=assertive]').textContent"
        )
        assert before_text != after_text, (before_text, after_text)


class TestCDPClosedRootBoundary:
    def test_cdp_exposes_open_and_closed_shadow_root_types(self, page):
        """CDP shadowRoots metadata reveals open vs closed boundaries at the
        privileged level (page JS sees both as shadowRoot === null)."""
        client = _ax_session(page)
        client.send("DOM.enable")
        doc = client.send("DOM.getDocument", {"depth": -1})

        def walk(n, out):
            for sr in n.get("shadowRoots") or []:
                out.append(
                    {
                        "hostLocalName": n.get("localName"),
                        "hostNodeId": n.get("nodeId"),
                        "shadowRootNodeId": sr.get("nodeId"),
                        "shadowRootType": sr.get("shadowRootType"),
                        "shadowChildNodeCount": sr.get("childNodeCount"),
                    }
                )
            for c in n.get("children") or []:
                walk(c, out)

        boundaries = []
        walk(doc["root"], boundaries)
        client.detach()

        open_roots = [b for b in boundaries if b["shadowRootType"] == "open"]
        closed_roots = [b for b in boundaries if b["shadowRootType"] == "closed"]
        assert len(open_roots) >= 2, boundaries  # x-app-shell + x-alert-host (open roots)
        assert len(closed_roots) >= 1, boundaries
        # Closed roots exist and have content but are not pierceable from page JS.
        for b in closed_roots:
            assert b["shadowChildNodeCount"] and b["shadowChildNodeCount"] >= 1

    def test_closed_root_invisible_to_page_js_but_visible_to_cdp(self, page):
        probe = page.evaluate(
            "() => { const h = document.querySelector('x-closed-vault'); return { shadowRoot: Boolean(h.shadowRoot), attachShadow: typeof h.attachShadow === 'function' }; }"
        )
        assert probe["shadowRoot"] is False, probe

        client = _ax_session(page)
        client.send("DOM.enable")
        doc = client.send("DOM.getDocument", {"depth": -1})
        found = []

        def walk(n):
            for sr in n.get("shadowRoots") or []:
                if sr.get("shadowRootType") == "closed":
                    found.append(sr)
            for c in n.get("children") or []:
                walk(c)

        walk(doc["root"])
        client.detach()
        assert len(found) >= 1, "CDP must expose the closed root type"



class TestInspectorScript:
    def test_inspector_writes_report(self, tmp_path, monkeypatch):
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "accessibility_inspector", ROOT / "src" / "accessibility_inspector.py"
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        monkeypatch.setattr(mod, "REPORTS", tmp_path / "reports")
        (tmp_path / "reports").mkdir()
        report = mod.run_inspection("http://127.0.0.1:1/discard")
        report_path = (tmp_path / "reports" / "inspection_report.json")
        assert report_path.exists()
        data = json.loads(report_path.read_text(encoding="utf-8"))
        assert "openTraversal" in data
        assert "cdpBoundary" in data
        assert "accessibility" in data
