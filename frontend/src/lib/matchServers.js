import { writable } from 'svelte/store';
import { api } from '$lib/api';
import { wsMessageStore } from '$lib/ws';

/**
 * The LANCommander game servers matches are played on (backend GET /lancommander/match-servers),
 * kept current over the WebSocket. Empty while the LAN has no LANCommander link.
 */
export const matchServers = writable([]);

let watching = false;

async function load() {
	try {
		const data = await api.get('/lancommander/match-servers');
		matchServers.set(data?.enabled ? data.servers || [] : []);
	} catch {
		matchServers.set([]);
	}
}

/** Starts following the servers. Safe to call from every page that shows matches. */
export function watchMatchServers() {
	if (watching) return;
	watching = true;
	load();
	wsMessageStore.subscribe(msg => {
		if (msg?.type === 'lancommander_servers_updated' || msg?.type === 'config_updated') load();
	});
}

/** The server of a match, from its tournament and its id in the bracket ({s, r, m}). */
export function serverOfMatch(servers, tournamentId, matchId) {
	if (!matchId) return null;
	return (servers || []).find(x => x.tournament_id === tournamentId && x.s === matchId.s && x.r === matchId.r && x.m === matchId.m) || null;
}

/**
 * The link that has the LANCommander launcher start the game on this server: the game's "Join" action,
 * with the server's address written into its {ServerHost} and {ServerPort}.
 */
export function joinLink(server) {
	if (!server?.lancommander_id || !server.host) return '';
	const query = new URLSearchParams({ ServerHost: server.host });
	if (server.port) query.set('ServerPort', String(server.port));
	return `lancommander://game/${server.lancommander_id}/join?${query}`;
}
