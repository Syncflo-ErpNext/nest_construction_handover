(() => {
  // ../nest_construction_handover/nest_construction_handover/public/js/nch_stock.bundle.js
  window.nch_stock = {
    COMPARTMENTS: ["Goods In Transit", "Van Stock", "Technician Tools", "Assets"],
    esc: function(s) {
      var map = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
      return String(s == null ? "" : s).replace(/[&<>"']/g, function(c) {
        return map[c];
      });
    },
    qty: function(value) {
      return String(parseFloat(flt(value).toFixed(4)));
    },
    unit: function(uom) {
      return !uom || uom === "Nos" ? "" : " " + uom;
    },
    amount: function(value, uom) {
      return window.nch_stock.qty(value) + window.nch_stock.unit(uom);
    },
    first_tab: function(parts, kept, has_stock) {
      if (parts.indexOf(kept) !== -1)
        return kept;
      return parts.filter(has_stock)[0] || parts[0];
    },
    lines: function(n) {
      return n === 1 ? __("1 item") : __("{0} items", [n]);
    },
    kept: function(page, key) {
      try {
        return localStorage.getItem(page + ":" + key) || "";
      } catch (e) {
        return "";
      }
    },
    keep: function(page, key, value) {
      try {
        localStorage.setItem(page + ":" + key, value || "");
      } catch (e) {
      }
    }
  };
})();
//# sourceMappingURL=nch_stock.bundle.YSOZNYX6.js.map
