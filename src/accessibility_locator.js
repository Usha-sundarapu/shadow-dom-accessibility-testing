/* accessibility_locator.js - high-level page-context locator built on
   shadowPathfinder. Presets stable semantic criteria for the testbed target
   and provides a reload-resilience helper (same criteria across reloads).
*/
(function (global) {
  "use strict";

  if (!global.shadowPathfinder) {
    throw new Error("shadow_pathfinder.js must be loaded before accessibility_locator.js");
  }

  var DEEP_TARGET_CRITERIA = {
    testid: "deep-target",
    role: "button",
    name: "Approve transfer request"
  };

  var CLOSED_TARGET_CRITERIA = {
    testid: "closed-target",
    role: "button",
    name: "Reveal secret"
  };

  function accessibilityLocator() {
    var self = {};

    self.findDeepTarget = function (options) {
      return shadowPathfinder.findTarget(document, DEEP_TARGET_CRITERIA, options);
    };

    self.findClosedTarget = function (options) {
      return shadowPathfinder.findTarget(document, CLOSED_TARGET_CRITERIA, options);
    };

    self.criteria = {
      deepTarget: DEEP_TARGET_CRITERIA,
      closedTarget: CLOSED_TARGET_CRITERIA
    };

    return self;
  }

  global.accessibilityLocator = accessibilityLocator();

})(window);
