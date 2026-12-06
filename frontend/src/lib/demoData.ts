/**
 * Offline demo mode: lets store reviewers, and anyone without a LAN server, explore Alanbix.
 *
 * The data is a snapshot of a docs demo server, seen by the player PixelHunter (invented data only).
 * Rebuild it with scripts/docs_demo/export_offline_demo.py when an API answer changes shape.
 * The snapshot is loaded on first use only, so the normal app does not carry it.
 */

type Snapshot = { exported_at: string; responses: Record<string, any> };

const DEMO_TOKEN = 'demo-alanbix-token';
const ISO_DATE = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}/;

let loaded: Promise<Record<string, any>> | null = null;
let nextId = 100000;

function demoLanguage(): 'fr' | 'en' {
	try {
		const lang = localStorage.getItem('alanbix_lang') || navigator.language || 'fr';
		return lang.toLowerCase().startsWith('fr') ? 'fr' : 'en';
	} catch {
		return 'fr';
	}
}

/** Moves every date by the time since the export, so "5 minutes ago" stays 5 minutes ago. */
function shiftDates(value: any, delta: number): any {
	if (Array.isArray(value)) return value.map((v) => shiftDates(v, delta));
	if (value && typeof value === 'object') {
		const out: Record<string, any> = {};
		for (const [k, v] of Object.entries(value)) out[k] = shiftDates(v, delta);
		return out;
	}
	if (typeof value === 'string' && ISO_DATE.test(value)) {
		const naive = !/(Z|[+-]\d{2}:?\d{2})$/.test(value);
		const time = Date.parse(naive ? value + 'Z' : value);
		if (Number.isNaN(time)) return value;
		const shifted = new Date(time + delta).toISOString();
		return naive ? shifted.slice(0, -1) : shifted;
	}
	return value;
}

function responses(): Promise<Record<string, any>> {
	if (!loaded) {
		const file = demoLanguage() === 'fr' ? import('./demoSnapshot.fr.json') : import('./demoSnapshot.en.json');
		loaded = file.then((mod) => {
			const snap = (mod.default || mod) as Snapshot;
			const delta = Date.now() - Date.parse(snap.exported_at + 'Z');
			return shiftDates(snap.responses, delta);
		});
	}
	return loaded;
}

function parseBody(body: any): any {
	if (!body || body instanceof FormData) return {};
	if (typeof body === 'string') {
		try { return JSON.parse(body); } catch { return {}; }
	}
	return body;
}

function nowNaive(): string {
	return new Date().toISOString().slice(0, -1);
}

/** Login in demo mode needs no data, so it stays synchronous. */
export function demoToken() {
	return { access_token: DEMO_TOKEN, token_type: 'bearer' };
}

export async function handleDemoRequest(rawPath: string, method: string = 'GET', body?: any): Promise<any> {
	const path = rawPath.split('?')[0];
	const verb = (method || 'GET').toUpperCase();

	if (path === '/health') return { status: 'ok', version: 'demo' };
	if (path === '/api/system/discovery' || path === '/system/discovery') {
		return { app: 'Alanbix', id: 'com.amifystudio.alanbix', name: 'Alanbix Demo LAN', hostname: 'demo.alanbix.local', ip: '127.0.0.1', port: 41481, version: 'demo', status: 'ok' };
	}
	if (path.startsWith('/check-username/')) return { exists: true };
	if (path === '/token' || path === '/register') return demoToken();
	if (path === '/changelog') return [];
	if (path.startsWith('/api/i18n/')) return {};

	const data = await responses();
	const me = data['/me'] || {};

	if (verb === 'GET') {
		if (path === '/notifications' && rawPath.includes('archived=true')) return [];
		if (path in data) return structuredClone(data[path]);
		if (/^\/players\/\d+\/points-history$/.test(path)) return structuredClone(data['/me/points-history']);
	}

	// Writes the demo can play along with: new messages show up until the page is reloaded
	if (verb === 'POST') {
		const payload = parseBody(body);

		if (path === '/public-chat/messages') {
			const msg = {
				id: nextId++, user_id: me.id, username: me.username, sender_name: me.username, is_bot: false,
				avatar_url: null, avatar_shape: me.avatar_shape, team_name: me.team_name, seat_id: me.seat_id, is_admin: false,
				content: payload.content || '', image_path: null, link_preview: null, mentions: { user_ids: [], has_alanbix: false },
				reactions: {}, reply_to_id: payload.reply_to_id ?? null, reply_to: null, created_at: nowNaive()
			};
			data[path] = [...(data[path] || []), msg];
			return msg;
		}
		const pm = path.match(/^\/players\/messages\/(\d+)$/);
		if (pm) {
			const msg = { id: nextId++, sender_id: me.id, receiver_id: Number(pm[1]), content: payload.content || '', image_path: null, reply_to_data: null, reactions: {}, created_at: nowNaive(), is_read: true };
			const thread = data[path] || (data[path] = { peer: null, last_read_message_id: 0, messages: [] });
			thread.messages?.push(msg);
			return msg;
		}
		if (path === '/players/group/send') {
			const names = [...(payload.team_names || [])].sort();
			const channelKey = payload.channel_type === 'inter' ? `inter:${names.join('|')}` : `team:${names[0] || me.team_name}`;
			const msg = { id: nextId++, sender_id: me.id, sender_name: me.username, avatar_url: null, content: payload.content || '', image_path: null, reply_to_data: null, reactions: {}, created_at: nowNaive() };
			data[`/players/group/channel/${encodeURIComponent(channelKey)}`]?.messages?.push(msg);
			return msg;
		}
		if (path === '/ia/conversations') {
			const conv = { id: nextId++, title: demoLanguage() === 'fr' ? 'Nouvelle discussion' : 'New chat', created_at: nowNaive(), updated_at: nowNaive() };
			data[`/ia/conversations/${conv.id}/messages`] = [];
			data['/ia/conversations'] = [conv, ...(data['/ia/conversations'] || [])];
			return conv;
		}
	}

	if (import.meta.env.DEV) console.warn('[demo] no data for', verb, path);
	// Unknown reads answer an empty list: pages call .filter/.some on lists and read no field from them otherwise
	return verb === 'GET' ? [] : { status: 'ok', success: true };
}
