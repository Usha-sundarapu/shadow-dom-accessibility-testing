/* Shared diagnostics container for page-context locator runs.
   Keeps audit trails small and bounded so long traversals do not blow memory.
*/
(function (global) {
  "use strict";

  function Diagnostics(capacity) {
    this.capacity = capacity || 200;
    this.entries = [];
  }

  Diagnostics.prototype.add = function (level, message, data) {
    this.entries.push({
      level: level || "info",
      message: message,
      data: data || null,
      at: Date.now()
    });
    if (this.entries.length > this.capacity) {
      this.entries.shift();
    }
  };

  Diagnostics.prototype.info = function (message, data) { this.add("info", message, data); };
  Diagnostics.prototype.warn = function (message, data) { this.add("warn", message, data); };
  Diagnostics.prototype.error = function (message, data) { this.add("error", message, data); };

  Diagnostics.prototype.toJSON = function () {
    return this.entries.slice();
  };

  global.Diagnostics = Diagnostics;
})(window);
