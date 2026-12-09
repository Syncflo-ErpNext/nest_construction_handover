// Legend under the Stock Count tile on the nest_home page: a colour dot and a
// status name for each badge. nest_home draws the badges (.nh-pill) but no legend,
// and redraws them on every refresh and poll, so the legend copies what is drawn.

const COUNT_METHOD = 'nest_construction_handover.counts.api.tile_counts';

class CountTileLegend {
	start() {
		this.add_style();
		new MutationObserver(() => this.draw()).observe(document.body, { childList: true, subtree: true });
	}

	draw() {
		if (!document.getElementById('nh-tiles')) return;
		document.querySelectorAll(`.nh-tile[data-count="${COUNT_METHOD}"]`).forEach((tile) => this.draw_on(tile));
	}

	draw_on(tile) {
		const entries = [...tile.querySelectorAll('.nh-pill')].map((pill) => [pill.style.background, pill.title]);
		const key = JSON.stringify(entries);
		let legend = tile.querySelector('.nch-legend');
		if (legend && legend.dataset.key === key) return;  // unchanged: writing it again would re-fire the observer
		if (!legend) legend = tile.appendChild(Object.assign(document.createElement('div'), { className: 'nch-legend' }));
		legend.dataset.key = key;
		legend.innerHTML = entries.map(([colour, name]) => this.item(colour, name)).join('');
	}

	item(colour, name) {
		const esc = frappe.utils.escape_html;
		return `<span class="nch-legend-item"><span class="nch-legend-dot" style="background:${esc(colour)}"></span>${esc(name)}</span>`;
	}

	add_style() {
		const style = document.createElement('style');
		style.textContent = `
			.nch-legend { display: flex; flex-wrap: wrap; gap: 4px 10px; margin-top: 8px; }
			.nch-legend-item { display: inline-flex; align-items: center; gap: 4px; font-size: 11px; color: var(--text-muted, #6b7280); }
			.nch-legend-dot { width: 8px; height: 8px; border-radius: 999px; flex: none; }
		`;
		document.head.appendChild(style);
	}
}

new CountTileLegend().start();
