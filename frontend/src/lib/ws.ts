import { writable } from 'svelte/store';
import { WS_URL, resolveWsUrl, isDemoMode } from './config';

export const wsMessageStore = writable<any>(null);
export const wsReconnected = writable<number>(0);

/**
 * Subscribe to WebSocket reconnect events only (never fires on initial mount or first connect).
 * Views use this to resync missed messages/scores/notifications after a brief Wi-Fi drop.
 */
export function onWsReconnect(callback: () => void): () => void {
	let initialized = false;
	return wsReconnected.subscribe((count) => {
		if (!initialized) {
			initialized = true;
			return;
		}
		if (count > 0) callback();
	});
}

let socket: WebSocket | null = null;
let heartbeatTimer: any = null;
let reconnectTimer: any = null;
let hasConnectedOnce = false;

function scheduleReconnect() {
	if (isDemoMode() || reconnectTimer) return;
	// 2.5 s – 4.5 s jitter so clients do not stampede /ws together after a server restart
	const delayMs = 2500 + Math.floor(Math.random() * 2000);
	reconnectTimer = setTimeout(() => {
		reconnectTimer = null;
		connectWS();
	}, delayMs);
}

export function authenticateWS(token?: string) {
	if (isDemoMode()) return;
	const authToken = token || (typeof window !== 'undefined' ? localStorage.getItem('alanbix_token') : null);
	if (socket && socket.readyState === WebSocket.OPEN && authToken) {
		try {
			socket.send(JSON.stringify({ type: 'auth', token: authToken }));
		} catch {}
	}
}

function startHeartbeat() {
	stopHeartbeat();
	heartbeatTimer = setInterval(() => {
		if (socket && socket.readyState === WebSocket.OPEN) {
			try {
				socket.send(JSON.stringify({ type: 'ping' }));
			} catch {}
		}
	}, 25000);
}

function stopHeartbeat() {
	if (heartbeatTimer) {
		clearInterval(heartbeatTimer);
		heartbeatTimer = null;
	}
}

export function connectWS() {
	if (isDemoMode()) return;
	if (socket && (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING)) return;

	try {
		const targetWsUrl = resolveWsUrl() || WS_URL;
		socket = new WebSocket(targetWsUrl);
	} catch (err) {
		console.error('[WebSocket] Initialization error:', err);
		scheduleReconnect();
		return;
	}

	socket.onopen = () => {
		const isReconnect = hasConnectedOnce;
		hasConnectedOnce = true;
		startHeartbeat();
		authenticateWS();
		if (isReconnect) {
			wsReconnected.update(n => n + 1);
		}
	};

	socket.onmessage = (event) => {
		try {
			const message = JSON.parse(event.data);
			wsMessageStore.set(message);
		} catch (err) {
			// Ignore non-JSON control/ping frames
		}
	};

	socket.onclose = () => {
		stopHeartbeat();
		scheduleReconnect();
	};

	socket.onerror = (err) => {
		console.error('[WebSocket] Connection error:', err);
		stopHeartbeat();
		socket?.close();
	};
}
