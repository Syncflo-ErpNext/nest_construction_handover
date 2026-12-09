(() => {
  // ../nest_construction_handover/nest_construction_handover/public/js/nch_count.bundle.js
  var COUNT_API = "nest_construction_handover.counts.api.";
  var ch = {};
  window.nch_count_use = function(helpers) {
    Object.assign(ch, helpers);
  };
  window.nch_count_screens = {
    count_list() {
      count_fetch("my_counts", {}, "GET").then((list) => {
        count_keep("list", list);
        this.count_pick(list);
      }, () => this.count_pick(count_load("list") || []));
    },
    count_pick(list) {
      if (list.length === 1)
        return this.count_open(list[0].name);
      this.render([
        this.head(__("Stock count"), "", true),
        list.length ? '<div class="ch-list">' + list.map((c) => this.row('data-count="' + ch.esc(c.name) + '"', ch.icon("list-checks") + " " + ch.esc(c.warehouse), ch.esc(c.name), this.tag(c.status === "Recount" ? __("Recount") : __("Count"), "warn"))).join("\n") + "</div>" : '<div class="ch-note">' + __("No stock count is waiting for you.") + "</div>"
      ].join("\n"), "count-list");
      this.bind_back(() => this.back_home());
      this.$root.find("[data-count]").on("click", (e) => this.count_open($(e.currentTarget).attr("data-count")));
    },
    count_open(name) {
      count_fetch("lines", { name }, "GET").then((data) => {
        var state = count_load(name) || { pending: {}, added: [] };
        state.data = data;
        count_keep(name, state);
        this.count_screen(name);
      }, () => {
        if (count_load(name))
          this.count_screen(name);
        else
          this.say(__("Open the count once with signal; after that it works with none."), "red");
      });
    },
    count_screen(name) {
      var state = count_load(name);
      var d = state.data;
      var title = d.status === "Recount" ? __("Recount") : __("Stock count");
      this.render([
        this.head(title, d.warehouse + " \xB7 " + d.name + (d.round > 1 ? " \xB7 " + __("Round {0}", [d.round]) : ""), true),
        '<div class="ch-count-progress" data-progress></div>',
        this.scan_box(__("Scan or type to find an item")),
        "<div data-lines></div>",
        '<div class="ch-actions ch-stack">',
        '  <button class="ch-secondary" data-add="1">' + ch.icon("plus") + __("Add an item that is not listed") + "</button>",
        '  <button class="ch-secondary" data-save="1">' + ch.icon("cloud-arrow-up") + __("Save") + "</button>",
        '  <button class="ch-submit" data-submit="1">' + ch.icon("check") + __("Submit count") + "</button>",
        "</div>"
      ].join("\n"), "count");
      this.bind_back(() => this.count_send(name, true).then(() => this.back_home()));
      this.count_paint(name, "");
      this.bind_scan((term) => this.count_find(name, term), (typed) => this.count_paint(name, typed));
      this.$root.find("[data-add]").on("click", () => this.count_add(name));
      this.$root.find("[data-save]").on("click", () => this.count_send(name));
      this.$root.find("[data-submit]").on("click", () => this.count_submit(name));
    },
    count_paint(name, filter) {
      var state = count_load(name);
      var f = (filter || "").toLowerCase();
      var groups = {};
      count_rows(state).forEach((l) => {
        if (f && [l.item_code, l.item_name].join(" ").toLowerCase().indexOf(f) === -1)
          return;
        var group = (state.data.is_van ? l.compartment : l.item_group) || __("Other");
        (groups[group] = groups[group] || []).push(l);
      });
      var html = Object.keys(groups).sort().map((g) => [
        '<div class="ch-section">' + ch.esc(g) + "</div>",
        '<div class="ch-list">' + groups[g].map((l) => [
          '<div class="ch-count-line' + (l.qty != null ? " ch-count-done" : "") + '">',
          '  <div class="ch-count-text"><b>' + ch.esc(l.item_name || l.item_code) + "</b><span>" + ch.esc(l.item_code + " \xB7 " + (l.stock_uom || "")) + (l.added ? " \xB7 " + __("added") : "") + "</span></div>",
          '  <input class="ch-count-qty" type="number" inputmode="decimal" min="0" step="any" data-qty="' + ch.esc(l.key) + '" value="' + (l.qty != null ? ch.esc(l.qty) : "") + '" aria-label="' + __("Counted") + '">',
          "</div>"
        ].join("\n")).join("\n") + "</div>"
      ].join("\n")).join("\n");
      this.$root.find("[data-lines]").html(html || '<div class="ch-note">' + __("No line matches that.") + "</div>");
      this.$root.find("[data-qty]").on("change", (e) => {
        var $i = $(e.currentTarget);
        count_set(name, $i.attr("data-qty"), $i.val());
        $i.closest(".ch-count-line").toggleClass("ch-count-done", $i.val() !== "");
        this.count_progress(name);
      });
      this.count_progress(name);
    },
    count_progress(name) {
      var rows = count_rows(count_load(name));
      var done = rows.filter((l) => l.qty != null).length;
      var unsent = count_unsent(count_load(name));
      this.$root.find("[data-progress]").html([
        '<div class="ch-count-bar"><span style="width: ' + (rows.length ? Math.round(100 * done / rows.length) : 0) + '%"></span></div>',
        '<div class="ch-count-figures">' + __("{0} of {1} counted", [done, rows.length]) + (unsent ? " \xB7 " + __("{0} not sent yet", [unsent]) : "") + "</div>"
      ].join("\n"));
    },
    count_find(name, term) {
      var t = term.toLowerCase();
      var hit = count_rows(count_load(name)).filter((l) => l.item_code.toLowerCase() === t)[0];
      if (hit)
        return this.count_focus(name, hit.key);
      ch.call("resolve_scan", { term }).then((r) => {
        var code = r && r.type === "item" ? r.value : null;
        var line = code && count_rows(count_load(name)).filter((l) => l.item_code === code)[0];
        if (line)
          this.count_focus(name, line.key);
        else if (code)
          this.count_add(name, code);
        else
          this.say(r && r.label ? r.label : __("Nothing matches {0}.", [term]));
      });
    },
    count_focus(name, key) {
      this.count_paint(name, "");
      var $i = this.$root.find('[data-qty="' + key + '"]');
      $i[0] && $i[0].scrollIntoView({ block: "center" });
      $i.trigger("focus");
    },
    count_add(name, item_code) {
      var state = count_load(name);
      var fields = [
        {
          fieldtype: "Link",
          fieldname: "item_code",
          label: __("Item"),
          options: "Item",
          reqd: 1,
          default: item_code,
          get_query: () => ({ filters: { is_stock_item: 1, disabled: 0, has_serial_no: 0, has_batch_no: 0 } })
        },
        { fieldtype: "Float", fieldname: "qty", label: __("Counted"), reqd: 1 }
      ];
      if (state.data.is_van) {
        fields.splice(1, 0, {
          fieldtype: "Select",
          fieldname: "warehouse",
          label: __("Compartment"),
          reqd: 1,
          options: state.data.compartments.map((c) => ({ value: c.warehouse, label: c.label }))
        });
      }
      var d = new frappe.ui.Dialog({
        title: __("Add an item"),
        fields,
        primary_action_label: __("Add"),
        primary_action: (v) => {
          if (flt(v.qty) < 0)
            return this.say(__("Enter 0 or more."), "red");
          var warehouse = v.warehouse || state.data.warehouse;
          var listed = count_rows(state).filter((l) => l.item_code === v.item_code && (!state.data.is_van || l.warehouse === warehouse))[0];
          if (listed)
            count_set(name, listed.key, v.qty);
          else
            count_add_line(name, {
              item_code: v.item_code,
              item_name: v.item_code,
              warehouse,
              qty: v.qty,
              compartment: (state.data.compartments.filter((c) => c.warehouse === warehouse)[0] || {}).label
            });
          d.hide();
          this.count_paint(name, "");
        }
      });
      d.show();
    },
    count_send(name, quiet) {
      var state = count_load(name);
      var rows = count_payload(state);
      if (!rows.length) {
        if (!quiet)
          this.say(__("Everything is sent."), "green");
        return Promise.resolve(true);
      }
      if (ch.no_signal()) {
        if (!quiet)
          this.say(__("Saved on this phone. It goes when there is signal."));
        return Promise.resolve(false);
      }
      return count_fetch("save_counts", { name, rows: JSON.stringify(rows) }).then(() => {
        return count_fetch("lines", { name }, "GET").then((data) => {
          count_keep(name, { data, pending: {}, added: [] });
          if (this.screen === "count")
            this.count_progress(name);
          if (!quiet)
            this.say(__("Sent"), "green");
          return true;
        });
      }, (xhr) => {
        if (!quiet && ch.lost(xhr))
          this.say(__("Saved on this phone. It goes when there is signal."));
        return false;
      });
    },
    count_submit(name) {
      var rows = count_rows(count_load(name));
      var todo = rows.filter((l) => l.qty == null).length;
      if (todo)
        return this.say(__("{0} lines are not counted yet.", [todo]), "red");
      if (ch.no_signal())
        return this.say(__("Submitting needs signal. Your counts are saved on this phone."));
      frappe.confirm(__("Submit {0} lines? You cannot change them after this.", [rows.length]), () => {
        this.count_send(name, true).then((sent) => {
          if (!sent)
            return this.say(__("Could not send the counts. Try again with signal."), "red");
          return count_fetch("submit_count", { name }).then(() => {
            count_forget(name);
            this.done(__("Count submitted"), name, [{ label: __("Home"), primary: true, fn: () => this.back_home() }]);
          });
        });
      });
    },
    count_flush() {
      if (ch.no_signal())
        return;
      count_names().forEach((name) => this.count_send(name, true));
    }
  };
  function count_fetch(method, args, type) {
    return frappe.call({ method: COUNT_API + method, args, type: type || "POST" }).then((r) => r.message);
  }
  function count_key(what) {
    return "nch_count:" + frappe.session.user + ":" + what;
  }
  function count_load(what) {
    try {
      return JSON.parse(localStorage.getItem(count_key(what)));
    } catch (e) {
      return null;
    }
  }
  function count_keep(what, value) {
    try {
      localStorage.setItem(count_key(what), JSON.stringify(value));
      return true;
    } catch (e) {
      return false;
    }
  }
  function count_forget(what) {
    localStorage.removeItem(count_key(what));
  }
  function count_names() {
    var prefix = count_key("");
    return Object.keys(localStorage).filter((k) => k.indexOf(prefix) === 0).map((k) => k.slice(prefix.length)).filter((n) => n !== "list");
  }
  function count_rows(state) {
    var lines = state.data.lines.map((l) => {
      var typed = Object.prototype.hasOwnProperty.call(state.pending, l.line_id);
      return Object.assign({}, l, { key: l.line_id, qty: typed ? state.pending[l.line_id] : l.counted_qty });
    });
    return lines.concat(state.added.map((a) => Object.assign({ added: 1, stock_uom: "" }, a)));
  }
  function count_set(name, key, value) {
    var state = count_load(name);
    var qty = value === "" || value == null ? null : flt(value);
    var added = state.added.filter((a) => a.key === key)[0];
    if (added)
      added.qty = qty;
    else
      state.pending[key] = qty;
    count_keep(name, state);
  }
  function count_add_line(name, line) {
    var state = count_load(name);
    line.key = "new-" + Date.now();
    state.added.push(line);
    count_keep(name, state);
  }
  function count_payload(state) {
    if (!state)
      return [];
    return Object.keys(state.pending).map((id) => ({ line_id: id, qty: state.pending[id] })).concat(state.added.filter((a) => a.qty != null).map((a) => ({ item_code: a.item_code, warehouse: a.warehouse, qty: a.qty })));
  }
  function count_unsent(state) {
    return count_payload(state).length;
  }
})();
//# sourceMappingURL=nch_count.bundle.NRO23TAT.js.map
