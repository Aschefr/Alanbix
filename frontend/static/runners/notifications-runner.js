/*
 * iPhone app, background check (@capacitor/background-runner): every now and then, when iOS allows it,
 * asks the server what was missed (GET /notifications/missed) and shows it as a local notification.
 * iOS decides when this runs: best effort, not real time. Android does not use it (it has its own
 * background service), so the app only turns it on for iOS. Adapted from Sesterix.
 */
var CONFIG_KEY = 'alanbix_runner_config';
var MAX_SHOWN = 3;

function readConfig() {
	try {
		var entry = CapacitorKV.get(CONFIG_KEY);
		var raw = entry && typeof entry === 'object' ? entry.value : entry;
		return raw ? JSON.parse(raw) : null;
	} catch (_e) {
		return null;
	}
}

function writeConfig(cfg) {
	try {
		CapacitorKV.set(CONFIG_KEY, JSON.stringify(cfg));
	} catch (_e) {}
}

function minutes(value, fallback) {
	var parts = String(value || fallback).split(':');
	return (parseInt(parts[0], 10) || 0) * 60 + (parseInt(parts[1], 10) || 0);
}

// Same rules as shouldNotify() in src/lib/push.ts
function wanted(category, prefs) {
	prefs = prefs || {};
	if (prefs.enabled === false) return false;
	if (prefs.dnd_enabled) {
		var now = new Date();
		var current = now.getHours() * 60 + now.getMinutes();
		var start = minutes(prefs.dnd_start, '02:00');
		var end = minutes(prefs.dnd_end, '09:00');
		var quiet = start <= end ? current >= start && current < end : current >= start || current < end;
		var isMatch = category === 'match_ready' || category === 'match_called' || category === 'score_dispute';
		var isAdmin = category === 'admin_message' || category === 'announcement';
		if (quiet && !(isMatch && prefs.dnd_bypass_matches !== false) && !(isAdmin && prefs.dnd_bypass_admin !== false)) return false;
	}
	var cats = prefs.categories || {};
	switch (category) {
		case 'match_ready':
		case 'match_called':
		case 'score_dispute':
			return cats.match_ready !== false;
		case 'private_message':
		case 'team_message':
		case 'ai_reply':
		case 'tournaments':
			return cats[category] !== false;
		case 'public_mention':
			return cats.public_mention !== 'none';
		case 'admin_message':
		case 'announcement':
			return cats.admin_message !== false;
		case 'tournament_closed':
		case 'tournament_started':
			return cats.tournaments !== false;
		default:
			return true;
	}
}

// The app sends its server, device token and settings; a new server starts from now
addEventListener('syncConfig', function (resolve, _reject, args) {
	try {
		var current = readConfig() || {};
		var next = Object.assign({}, current, args || {});
		if (current.serverUrl !== next.serverUrl || current.deviceToken !== next.deviceToken) {
			next.since = new Date().toISOString();
			next.seen = [];
		}
		writeConfig(next);
	} catch (_e) {}
	resolve();
});

addEventListener('checkNotifications', async function (resolve, _reject, _args) {
	try {
		var cfg = readConfig();
		if (!cfg || !cfg.enabled || !cfg.serverUrl || !cfg.deviceToken) return;
		var url = String(cfg.serverUrl).replace(/\/+$/, '') + '/notifications/missed?since=' + encodeURIComponent(cfg.since || new Date().toISOString());
		var response = await fetch(url, { headers: { Accept: 'application/json', Authorization: 'Bearer ' + cfg.deviceToken } });
		if (!response || !response.ok) return;
		var data = await response.json();
		var events = (data && data.events) || [];
		var seen = Array.isArray(cfg.seen) ? cfg.seen : [];
		var fresh = events.filter(function (e) { return e && e.id && seen.indexOf(e.id) === -1; });
		var shown = fresh.filter(function (e) { return wanted(e.category || 'system', cfg.prefs); }).slice(-MAX_SHOWN);
		if (shown.length) {
			var base = Math.floor(Date.now() / 1000) % 1000000000;
			CapacitorNotifications.schedule(shown.map(function (e, i) {
				return {
					id: base + i,
					title: e.title || 'Alanbix',
					body: e.body || '',
					scheduleAt: new Date(Date.now() + 1000),
					extra: { link: e.link || '/dashboard/notifications' }
				};
			}));
		}
		// The next check starts from the newest event seen; ids already shown are skipped
		fresh.forEach(function (e) { seen.push(e.id); if (e.created_at && e.created_at > (cfg.since || '')) cfg.since = e.created_at; });
		cfg.seen = seen.slice(-200);
		writeConfig(cfg);
	} catch (_e) {
		// Server out of reach (phone away from the LAN): nothing now, next time maybe
	} finally {
		resolve();
	}
});
