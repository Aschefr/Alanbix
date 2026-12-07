/**
 * Web Push: notifications that reach a browser with Alanbix closed (backend/app/web_push.py).
 * Needs HTTPS (a server behind a tunnel or a domain) and, on iPhone, Alanbix added to the home screen.
 * The phone apps do not use it: Android has its background service.
 */
import { api } from './api';
import { isCapacitorNative, isDemoMode } from './config';
import { getNotificationPreferences, setWebPushActive, type NotificationPreferences } from './push';

export type WebPushState = 'unsupported' | 'needs_https' | 'needs_home_screen' | 'blocked' | 'off' | 'on';

function isIos(): boolean {
	return /iPad|iPhone|iPod/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
}

function isInstalled(): boolean {
	return window.matchMedia('(display-mode: standalone)').matches || (navigator as any).standalone === true;
}

function browserCan(): boolean {
	return 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window;
}

/** The service worker, or null when there is none within a few seconds (navigator.serviceWorker.ready never fails). */
async function registration(): Promise<ServiceWorkerRegistration | null> {
	const timeout = new Promise<null>((resolve) => setTimeout(() => resolve(null), 4000));
	return Promise.race([navigator.serviceWorker.ready, timeout]);
}

async function currentSubscription(): Promise<PushSubscription | null> {
	const reg = await registration();
	return reg ? reg.pushManager.getSubscription() : null;
}

function keyBytes(base64url: string): Uint8Array {
	const padded = (base64url + '='.repeat((4 - (base64url.length % 4)) % 4)).replace(/-/g, '+').replace(/_/g, '/');
	return Uint8Array.from(atob(padded), (c) => c.charCodeAt(0));
}

function sameKey(sub: PushSubscription, key: Uint8Array): boolean {
	const current = sub.options?.applicationServerKey;
	if (!current) return true; // the browser does not say: keep it
	const bytes = new Uint8Array(current);
	return bytes.length === key.length && bytes.every((b, i) => b === key[i]);
}

async function save(sub: PushSubscription, prefs: NotificationPreferences): Promise<void> {
	const json = sub.toJSON();
	await api.post('/web-push/subscribe', {
		endpoint: json.endpoint,
		keys: json.keys,
		prefs,
		tz_offset: new Date().getTimezoneOffset()
	});
}

export async function webPushState(): Promise<WebPushState> {
	if (typeof window === 'undefined' || isCapacitorNative() || isDemoMode()) return 'unsupported';
	if (!window.isSecureContext) return 'needs_https';
	if (isIos() && !isInstalled()) return 'needs_home_screen';
	if (!browserCan()) return 'unsupported';
	if (Notification.permission === 'denied') return 'blocked';
	const on = !!(await currentSubscription());
	setWebPushActive(on && Notification.permission === 'granted');
	return on ? 'on' : 'off';
}

/** Turns Web Push on for this browser. Call it from a tap or click: browsers ask for the permission only then. */
export async function enableWebPush(prefs: NotificationPreferences = getNotificationPreferences()): Promise<WebPushState> {
	const permission = await Notification.requestPermission();
	if (permission !== 'granted') return permission === 'denied' ? 'blocked' : 'off';
	const reg = await registration();
	if (!reg) throw new Error('no service worker');
	const { public_key } = await api.get('/web-push/key');
	const key = keyBytes(public_key);
	let sub = await reg.pushManager.getSubscription();
	if (sub && !sameKey(sub, key)) {
		await sub.unsubscribe(); // made for another server key: a new one is needed
		sub = null;
	}
	if (!sub) sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: key });
	await save(sub, prefs);
	setWebPushActive(true);
	return 'on';
}

/** Turns it off on this browser: the server forgets it first, so a failure leaves it on and says so. */
export async function disableWebPush(): Promise<WebPushState> {
	const sub = await currentSubscription();
	if (sub) {
		await api.post('/web-push/unsubscribe', { endpoint: sub.endpoint });
		await sub.unsubscribe();
	}
	setWebPushActive(false);
	return 'off';
}

/** New notification settings: the server filters with them before sending. */
export async function syncWebPushPrefs(prefs: NotificationPreferences): Promise<void> {
	if (typeof window === 'undefined' || isCapacitorNative() || !browserCan()) return;
	const sub = await currentSubscription();
	if (sub && Notification.permission === 'granted') await save(sub, prefs).catch(() => {});
}

/**
 * At start: the subscription goes to whoever is signed in now, with the current settings, and a
 * subscription made for an older server key (data folder reset) is made again.
 */
export async function refreshWebPush(): Promise<void> {
	if ((await webPushState()) !== 'on' || Notification.permission !== 'granted') return;
	try {
		const sub = await currentSubscription();
		const { public_key } = await api.get('/web-push/key');
		if (sub && sameKey(sub, keyBytes(public_key))) await save(sub, getNotificationPreferences());
		else await enableWebPush();
	} catch (e) {
		console.warn('[Web Push] refresh failed:', e);
	}
}

/** On sign-out: the next person on this browser must not get the previous player's notifications. */
export async function forgetWebPushOnLogout(): Promise<void> {
	if (typeof window === 'undefined' || isCapacitorNative() || !browserCan() || !window.isSecureContext) return;
	try {
		await disableWebPush();
	} catch {}
}
