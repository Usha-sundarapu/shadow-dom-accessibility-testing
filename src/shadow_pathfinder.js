/* ShadowPathfinder - resilient locator for targets inside nested Shadow DOM.
   Uses accessibility/semantic properties only (role, aria-label, data-testid,
   element behavior). Never uses element ids, text content, CSS tags, or class
   strings as locator criteria.
*/
(function (global) {
  "use strict";

  var TIMEOUT_MS = 10000;
  var MAX_LEVELS = 40;

  // Minimal implicit role map for HTML elements where role is not explicit.
  var IMPLICIT_ROLES = {
    button: "button",
    a: "link",
    input: "textbox",
    textarea: "textbox",
    select: "combobox",
    h1: "heading",
    h2: "heading",
    h3: "heading",
    h4: "heading",
    h5: "heading",
    h6: "heading",
    img: "img",
    main: "main",
    nav: "navigation",
    footer: "contentinfo",
    header: "banner",
    section: "region",
    article: "article",
    aside: "complementary",
    table: "table",
    ul: "list",
    ol: "list",
    li: "listitem",
    dialog: "dialog",
    fieldset: "group",
    progress: "progressbar",
    meter: "meter"
  };

  function timestamp() { return new Date().toISOString(); }

  function descriptionOf(node) {
    if (!node) return null;
    var info = {
      nodeType: node.nodeType,
      nodeName: node.nodeName,
      localName: node.localName ? node.localName.toLowerCase() : null,
      isConnected: Boolean(node.isConnected),
      role: null,
      ariaLabel: null,
      testid: null,
      name: null,
      bounds: null,
      shadowHost: Boolean(node.nodeType === 1 && Boolean(node.attachShadow)),
      shadowRootMode: null
    };
    if (node.nodeType === 1) {
      var el = node;
      info.role = el.getAttribute("role") || IMPLICIT_ROLES[info.localName] || null;
      info.ariaLabel = el.getAttribute("aria-label") || null;
      info.testid = el.getAttribute("data-testid") || null;
      info.name = info.ariaLabel || info.testid || null;
      try {
        if (typeof el.getBoundingClientRect === "function") {
          var r = el.getBoundingClientRect();
          info.bounds = { x: r.x, y: r.y, width: r.width, height: r.height };
        }
      } catch (e) { /* detached/invisible element: bounds unavailable */ }
      if (el.shadowRoot !== undefined) {
        if (el.shadowRoot === null) {
          info.shadowRootMode = "closed-or-absent";
        } else {
          info.shadowRootMode = "open";
        }
      }
    } else if (node.nodeType === 9 || node.nodeType === 11) {
      info.role = node.nodeType === 9 ? "document" : "document-fragment";
      info.shadowRootMode = null;
    }
    return info;
  }

  function accessibleName(node) {
    if (!node || node.nodeType !== 1) return null;
    var label = node.getAttribute("aria-label");
    if (label) return label;
    var labelledBy = node.getAttribute("aria-labelledby");
    if (labelledBy) {
      var owner = node.getRootNode ? node.getRootNode() : document;
      var ref = owner.getElementById ? owner.getElementById(labelledBy) : null;
      if (ref) return ref.textContent ? ref.textContent.trim() : null;
    }
    return null;
  }

  function matchesCriteria(node, criteria) {
    if (!node || node.nodeType !== 1) return false;
    var score = 0;
    var reasons = [];
    if (criteria.testid) {
      if (node.getAttribute("data-testid") === criteria.testid) {
        score += 4;
        reasons.push("data-testid match");
      } else return false;
    }
    if (criteria.role) {
      var role = node.getAttribute("role") || IMPLICIT_ROLES[node.localName ? node.localName.toLowerCase() : ""] || null;
      if (role === criteria.role) {
        score += 2;
        reasons.push("role match: " + criteria.role);
      } else return false;
    }
    if (criteria.name) {
      var name = accessibleName(node) || node.getAttribute("aria-label") || null;
      if (name === criteria.name || (criteria.namePart && name && name.indexOf(criteria.namePart) !== -1)) {
        score += 2;
        reasons.push("name match");
      } else return false;
    }
    if (criteria.predicate && typeof criteria.predicate === "function") {
      try {
        if (!criteria.predicate(node)) return false;
        reasons.push("predicate match");
      } catch (e) { return false; }
    }
    return score > 0 ? { score: score, reasons: reasons } : false;
  }

  function shadowBoundaryMarker(node) {
    var info = descriptionOf(node);
    return info.shadowRootMode === "open" ? "open" : (info.shadowRootMode === "closed-or-absent" ? "closed-or-absent" : null);
  }

  function findTarget(rootNode, criteria, options) {
    options = options || {};
    var diag = new Diagnostics(options.capacity);
    var start = Date.now();
    var timeout = options.timeoutMs || TIMEOUT_MS;
    var maxLevels = options.maxLevels || MAX_LEVELS;
    var result = {
      status: "not-found",
      target: null,
      traversalPath: [],
      boundaries: [],
      confidence: null,
      diagnostics: [],
      errors: [],
      criteria: criteria || {},
      elapsedMs: 0
    };

    try {
      if (!rootNode) {
        diag.error("rootNode is null/undefined");
        result.errors.push("rootNode is null/undefined");
        result.diagnostics = diag.toJSON();
        result.elapsedMs = Date.now() - start;
        return result;
      }

      diag.info("traversal start", { rootNode: descriptionOf(rootNode), criteria: criteria });

      var queue = [{ node: rootNode, level: 0, path: [] }];

      while (queue.length > 0) {
        if (Date.now() - start > timeout) {
          diag.warn("traversal timeout", { elapsedMs: Date.now() - start });
          result.status = "timeout";
          result.errors.push("traversal timeout after " + timeout + "ms");
          break;
        }

        var entry = queue.shift();
        var node = entry.node;
        var level = entry.level;
        var path = entry.path;

        if (level > maxLevels) continue;

        if (node && node.nodeType === 1) {
          if (!node.isConnected) {
            diag.warn("skipping detached node", { node: descriptionOf(node) });
            continue;
          }
          var isCustomElement = String(node.localName || "").indexOf("-") !== -1;
          // Detect closed / inaccessible shadow hosts. Only custom elements are
          // shadow-host candidates in this strategy; a null shadowRoot on a
          // custom element means a closed (or otherwise inaccessible) root.
          if (isCustomElement && node.shadowRoot !== undefined) {
            if (node.shadowRoot === null) {
              diag.warn("shadow host with inaccessible root (closed or absent)", { host: descriptionOf(node) });
              result.boundaries.push({ host: node.localName, mode: "closed-or-absent", pierceable: false });
            } else {
              diag.info("open shadow root boundary", { host: node.localName, mode: "open", pierceable: true });
              result.boundaries.push({ host: node.localName, mode: "open", pierceable: true });
            }
          }
        }

        var match = matchesCriteria(node, criteria);
        if (match) {
          diag.info("target matched", { node: descriptionOf(node), reasons: match.reasons });
          result.status = "found";
          result.confidence = match.score >= 6 ? "high" : (match.score >= 4 ? "medium" : "low");
          result.target = descriptionOf(node);
          result.target.matchReasons = match.reasons;
          result.traversalPath = path;
          result.diagnostics = diag.toJSON();
          result.elapsedMs = Date.now() - start;
          return result;
        }

        if (level >= maxLevels) continue;

        var children = [];
        // Light DOM children.
        if (node.nodeType === 1 && typeof node.children !== "undefined") {
          for (var i = 0; i < node.children.length; i++) {
            children.push(node.children[i]);
          }
        } else if (node.nodeType === 9 || node.nodeType === 11) {
          // Document / DocumentFragment: direct element children.
          if (node.children) {
            for (var j = 0; j < node.children.length; j++) children.push(node.children[j]);
          } else if (node.nodeType === 9 && node.documentElement) {
            children.push(node.documentElement);
          }
        }
        // Open shadow root: pierce into it as a nested level.
        if (node.nodeType === 1 && node.shadowRoot) {
          children.push(node.shadowRoot);
        }

        for (var k = 0; k < children.length; k++) {
          var child = children[k];
          var boundary = shadowBoundaryMarker(child);
          queue.push({
            node: child,
            level: level + 1,
            path: path.concat({ node: descriptionOf(child), level: level + 1, shadowBoundary: boundary })
          });
        }
      }

      diag.info("traversal complete without match", { nodesVisited: queue.length });
      result.status = "not-found";
      result.confidence = null;
      result.errors.push("no node matched the supplied accessibility/semantic criteria");
      result.diagnostics = diag.toJSON();
      result.elapsedMs = Date.now() - start;
    } catch (e) {
      diag.error("unexpected traversal error", { message: String(e && e.message ? e.message : e), stack: e && e.stack ? e.stack : null });
      result.status = "error";
      result.errors.push(String(e && e.message ? e.message : e));
      result.diagnostics = diag.toJSON();
      result.elapsedMs = Date.now() - start;
    }

    return result;
  }

  global.shadowPathfinder = { findTarget: findTarget, descriptionOf: descriptionOf, matchesCriteria: matchesCriteria };

})(window);
