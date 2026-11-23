// Makes the site installable as a phone app (Chrome menu > Install app / Add to Home screen).
// Loaded on desk and website pages. Working with no signal is set up by the Van & Site
// Stock page (service worker /nch_sw.js); on the sign-in page the kept desk is dropped,
// so the next person never opens the last one's desk, and the phone's "already sent to
// my own screen" mark (nch_mobile.js) is cleared, so they land on their own screen.
// Other website pages set that mark (see below).
(function () {
	try {
		// On any other website page (the PO screens, even opened from an email) the person
		// is already on their own screen, so Home from there shows the desk.
		var on_desk = /^\/(desk|app)(\/|$)/.test(location.pathname);
		try {
			if (location.pathname === "/login") window.sessionStorage.removeItem("nch_mobile_jumped");
			else if (!on_desk) window.sessionStorage.setItem("nch_mobile_jumped", "1");
		} catch (e) {
			/* storage blocked */
		}
		if (location.pathname === "/login" && navigator.serviceWorker && navigator.serviceWorker.controller) {
			navigator.serviceWorker.controller.postMessage({ type: "forget" });
		}
		if (document.querySelector('link[rel="manifest"]')) return;
		var link = document.createElement("link");
		link.rel = "manifest";
		link.href = "/assets/nest_construction_handover/pwa/manifest.json";
		document.head.appendChild(link);

		var icon = document.createElement("link");
		icon.rel = "apple-touch-icon";
		icon.href = "/assets/nest_construction_handover/pwa/icon-192.png";
		document.head.appendChild(icon);
	} catch (e) {
		/* never break the page */
	}
})();
