/**
 * Service de gestion des notifications locales et push pour Alanbix Companion (Web & Mobile).
 * Stocke les préférences utilisateur exclusivement sur l'appareil (localStorage).
 */

import { api } from './api';
import { isCapacitorNative } from './config';
import { registerPlugin } from '@capacitor/core';
import { BackgroundRunner } from '@capacitor/background-runner';
import { LocalNotifications } from '@capacitor/local-notifications';

export interface AlanbixPushPluginInterface {
	start(options: {
		serverUrl: string;
		deviceToken: string;
		lanName?: string;
		preferences?: any;
	}): Promise<{ status: string }>;
	stop(): Promise<{ status: string }>;
	getStatus(): Promise<{
		isRunning: boolean;
		isConnected: boolean;
		notificationPermission?: 'granted' | 'denied' | 'default';
		serverUrl?: string;
		deviceToken?: string;
		lanName?: string;
		backgroundEnabled?: boolean;
	}>;
	requestNotificationPermission(): Promise<{ status: 'granted' | 'denied' | 'default' }>;
	setPreferences(options: { preferences: any }): Promise<void>;
	getPendingDeepLink(): Promise<{ link: string | null }>;
	openBatteryOptimizationSettings(): Promise<void>;
	openNotificationSettings(): Promise<void>;
}

export const AlanbixPushNative = registerPlugin<AlanbixPushPluginInterface>('AlanbixPush');

/*
 * iPhone app: no background service like Android's. A background check (static/runners/notifications-runner.js)
 * asks the server what was missed when iOS lets it run, and shows local notifications. Best effort, not real time.
 */
const IOS_RUNNER = 'com.amifystudio.alanbix.notifications';
const IOS_RUNNER_ON_KEY = 'alanbix_ios_check_on';

export function isIosApp(): boolean {
	return isCapacitorNative() && (window as any).Capacitor?.getPlatform() === 'ios';
}

async function syncIosCheck(details: Record<string, any>): Promise<void> {
	await BackgroundRunner.dispatchEvent({ label: IOS_RUNNER, event: 'syncConfig', details });
}

async function iosPermission(): Promise<'granted' | 'denied' | 'default'> {
	const { display } = await LocalNotifications.checkPermissions();
	return display === 'granted' ? 'granted' : display === 'denied' ? 'denied' : 'default';
}

export interface NotificationCategories {
	match_ready: boolean;
	private_message: boolean;
	team_message: boolean;
	public_mention: 'mentions' | 'all' | 'none';
	ai_reply: boolean;
	admin_message: boolean;
	tournaments: boolean;
}

export interface NotificationPreferences {
	enabled: boolean;
	sound: boolean;
	vibration: boolean;
	lockscreen_preview: boolean;
	dnd_enabled: boolean;
	dnd_start: string; // "02:00"
	dnd_end: string;   // "09:00"
	dnd_bypass_matches: boolean;
	dnd_bypass_admin: boolean;
	categories: NotificationCategories;
}

export const NOTIF_PREFS_STORAGE_KEY = 'alanbix_notif_prefs';
export const DEVICE_TOKEN_STORAGE_KEY = 'alanbix_device_token';

const DEFAULT_PREFERENCES: NotificationPreferences = {
	enabled: true,
	sound: true,
	vibration: true,
	lockscreen_preview: true,
	dnd_enabled: false,
	dnd_start: '02:00',
	dnd_end: '09:00',
	dnd_bypass_matches: true,
	dnd_bypass_admin: true,
	categories: {
		match_ready: true,
		private_message: true,
		team_message: true,
		public_mention: 'mentions',
		ai_reply: true,
		admin_message: true,
		tournaments: true
	}
};

// Set en mémoire pour dédoublonner les alertes reçues par différents canaux
const seenPushIds = new Set<string>();

// When this browser gets Web Push, its service worker shows the system notification (lib/webPush.ts)
let webPushActive = false;
export function setWebPushActive(active: boolean): void {
	webPushActive = active;
}

export function getNotificationPreferences(): NotificationPreferences {
	if (typeof window === 'undefined') return DEFAULT_PREFERENCES;
	try {
		const raw = localStorage.getItem(NOTIF_PREFS_STORAGE_KEY);
		if (!raw) return DEFAULT_PREFERENCES;
		const parsed = JSON.parse(raw);
		return {
			...DEFAULT_PREFERENCES,
			...parsed,
			categories: {
				...DEFAULT_PREFERENCES.categories,
				...(parsed.categories || {})
			}
		};
	} catch {
		return DEFAULT_PREFERENCES;
	}
}

export function saveNotificationPreferences(prefs: NotificationPreferences): void {
	if (typeof window === 'undefined') return;
	try {
		localStorage.setItem(NOTIF_PREFS_STORAGE_KEY, JSON.stringify(prefs));
	} catch (e) {
		console.error('[Alanbix Push] Failed to save preferences:', e);
	}
}

export function isDndActive(prefs: NotificationPreferences): boolean {
	if (!prefs.dnd_enabled) return false;
	const now = new Date();
	const currentMinutes = now.getHours() * 60 + now.getMinutes();

	const [sH, sM] = (prefs.dnd_start || '02:00').split(':').map(Number);
	const [eH, eM] = (prefs.dnd_end || '09:00').split(':').map(Number);
	const startMinutes = (sH || 0) * 60 + (sM || 0);
	const endMinutes = (eH || 0) * 60 + (eM || 0);

	if (startMinutes <= endMinutes) {
		return currentMinutes >= startMinutes && currentMinutes < endMinutes;
	} else {
		// Intervalle traversant minuit (ex: 23:00 -> 08:00)
		return currentMinutes >= startMinutes || currentMinutes < endMinutes;
	}
}

export function shouldNotify(category: string, prefs: NotificationPreferences): boolean {
	if (!prefs.enabled) return false;

	// Vérification de la plage "Ne pas déranger"
	if (isDndActive(prefs)) {
		if (category === 'match_ready' && prefs.dnd_bypass_matches) {
			// Autoriser le réveil pour match
		} else if (category === 'admin_message' && prefs.dnd_bypass_admin) {
			// Autoriser message admin urgent
		} else {
			return false;
		}
	}

	const cats = prefs.categories;
	switch (category) {
		case 'match_ready':
		case 'match_called':
		case 'score_dispute':
			return cats.match_ready !== false;
		case 'private_message':
			return cats.private_message !== false;
		case 'team_message':
			return cats.team_message !== false;
		case 'public_mention':
			return cats.public_mention !== 'none';
		case 'public_chat_all':
			return cats.public_mention === 'all';
		case 'ai_reply':
			return cats.ai_reply !== false;
		case 'admin_message':
		case 'announcement':
			return cats.admin_message !== false;
		case 'tournaments':
		case 'tournament_closed':
		case 'tournament_started':
			return cats.tournaments !== false;
		default:
			return true;
	}
}

export function triggerVibration(pattern: number[] = [80, 40, 80]): void {
	if (typeof window !== 'undefined' && 'vibrate' in navigator) {
		try {
			navigator.vibrate(pattern);
		} catch {}
	}
}

// A two-note chime made on the fly (the sound file it used to play never existed)
let chimeCtx: AudioContext | null = null;
export function triggerNotificationSound(): void {
	if (typeof window === 'undefined') return;
	try {
		const Ctx = window.AudioContext || (window as any).webkitAudioContext;
		if (!Ctx) return;
		if (!chimeCtx) chimeCtx = new Ctx();
		if (chimeCtx.state === 'suspended') chimeCtx.resume().catch(() => {});
		const now = chimeCtx.currentTime;
		[[659.25, 0], [987.77, 0.13]].forEach(([freq, delay]) => {
			const osc = chimeCtx!.createOscillator();
			const gain = chimeCtx!.createGain();
			osc.type = 'sine';
			osc.frequency.setValueAtTime(freq, now + delay); // E5 then B5
			gain.gain.setValueAtTime(0.0001, now + delay);
			gain.gain.exponentialRampToValueAtTime(0.14, now + delay + 0.02);
			gain.gain.exponentialRampToValueAtTime(0.0001, now + delay + 0.32);
			osc.connect(gain);
			gain.connect(chimeCtx!.destination);
			osc.start(now + delay);
			osc.stop(now + delay + 0.34);
		});
	} catch {}
}

export interface PushEventPayload {
	id?: string;
	notification_id?: number;
	category?: string;
	title: string;
	body: string;
	link?: string;
	data?: any;
	created_at?: string;
}

export function handleIncomingPush(event: PushEventPayload, onNavigate?: (url: string) => void): boolean {
	if (!event || !event.title) return false;

	// Dédoublonnage
	const eventId = event.id || `${event.category || 'push'}_${event.title}_${event.created_at || Date.now()}`;
	if (seenPushIds.has(eventId)) return false;
	seenPushIds.add(eventId);
	if (seenPushIds.size > 200) {
		// Élagage de sécurité
		const first = seenPushIds.values().next().value;
		if (first) seenPushIds.delete(first);
	}

	const prefs = getNotificationPreferences();
	const category = event.category || 'system';

	if (!shouldNotify(category, prefs)) {
		return false;
	}

	// Vibration / Son si activés
	if (prefs.vibration) {
		triggerVibration();
	}
	if (prefs.sound) {
		triggerNotificationSound();
	}

	// Si l'API Web Notification est supportée (fallback navigateur / desktop)
	// What the server pushes (it has an id) also comes by Web Push: shown once, by the service worker.
	// The page's own alerts (every public chat message, older notifications) stay here.
	const sentByWebPush = webPushActive && !!event.id && category !== 'public_chat_all';
	if (!sentByWebPush && typeof window !== 'undefined' && 'Notification' in window && Notification.permission === 'granted') {
		try {
			const absoluteLink = event.link ? new URL(event.link, window.location.origin).href : null;
			const options: any = {
				body: event.body,
				icon: '/favicon.svg',
				tag: eventId,
				renotify: true,
				data: { url: absoluteLink }
			};

			const showFallback = () => {
				const n = new Notification(event.title, options);
				if (event.link) {
					n.onclick = (e) => {
						e.preventDefault();
						localStorage.setItem('alanbix_notif_nav', event.link!);
						window.focus();
						n.close();
						if (onNavigate && event.link) {
							onNavigate(event.link);
						}
					};
				}
			};

			if ('serviceWorker' in navigator) {
				navigator.serviceWorker.getRegistration().then((reg) => {
					if (reg && reg.showNotification) {
						reg.showNotification(event.title, options);
					} else {
						showFallback();
					}
				}).catch(() => showFallback());
			} else {
				showFallback();
			}
		} catch {}
	}

	return true;
}

/**
 * Enregistrement ou récupération du jeton d'appareil (device_token) pour la session courante.
 */
export async function getOrRegisterDeviceToken(): Promise<string | null> {
	if (typeof window === 'undefined') return null;
	const existing = localStorage.getItem(DEVICE_TOKEN_STORAGE_KEY);
	if (existing && existing.startsWith('dev_')) {
		return existing;
	}

	try {
		const platform = isCapacitorNative() ? (window as any).Capacitor?.getPlatform() || 'android' : 'web';
		const name = isCapacitorNative() ? 'Alanbix Companion App' : navigator.userAgent.slice(0, 40);
		const res = await api.post('/devices', { platform, name });
		if (res && res.token) {
			localStorage.setItem(DEVICE_TOKEN_STORAGE_KEY, res.token);
			return res.token;
		}
	} catch (e) {
		console.warn('[Alanbix Push] Device registration skipped/failed:', e);
	}
	return null;
}

/**
 * Révocation du jeton d'appareil lors de la déconnexion.
 */
export async function revokeCurrentDeviceToken(): Promise<void> {
	if (typeof window === 'undefined') return;
	const token = localStorage.getItem(DEVICE_TOKEN_STORAGE_KEY);
	if (!token) return;
	try {
		await api.post('/devices/revoke-token', { token });
	} catch {}
	localStorage.removeItem(DEVICE_TOKEN_STORAGE_KEY);
}

/**
 * Démarre le service d'arrière-plan natif (Android Foreground Service / iOS)
 */
export async function startNativePushService(serverUrl: string, deviceToken: string, lanName: string = 'Alanbix LAN'): Promise<boolean> {
	if (!isCapacitorNative()) return false;
	try {
		const preferences = getNotificationPreferences();
		if (isIosApp()) {
			await syncIosCheck({ enabled: true, serverUrl, deviceToken, prefs: preferences });
			localStorage.setItem(IOS_RUNNER_ON_KEY, '1');
			return true;
		}
		await AlanbixPushNative.start({
			serverUrl,
			deviceToken,
			lanName,
			preferences
		});
		return true;
	} catch (e) {
		console.warn('[Alanbix Push] startNativePushService error:', e);
		return false;
	}
}

/**
 * Arrête le service d'arrière-plan natif
 */
export async function stopNativePushService(): Promise<void> {
	if (!isCapacitorNative()) return;
	try {
		if (isIosApp()) {
			await syncIosCheck({ enabled: false });
			localStorage.removeItem(IOS_RUNNER_ON_KEY);
			return;
		}
		await AlanbixPushNative.stop();
	} catch (e) {
		console.warn('[Alanbix Push] stopNativePushService error:', e);
	}
}

/**
 * Synchronise les préférences de notification avec le service natif
 */
export async function syncNativePreferences(prefs: NotificationPreferences): Promise<void> {
	if (!isCapacitorNative()) return;
	try {
		if (isIosApp()) return await syncIosCheck({ prefs });
		await AlanbixPushNative.setPreferences({ preferences: prefs });
	} catch (e) {
		console.warn('[Alanbix Push] syncNativePreferences error:', e);
	}
}

/**
 * Récupère le statut du service natif d'arrière-plan
 */
export async function getNativePushStatus(): Promise<{
	isRunning: boolean;
	isConnected: boolean;
	notificationPermission?: 'granted' | 'denied' | 'default';
	serverUrl?: string;
	deviceToken?: string;
	lanName?: string;
	backgroundEnabled?: boolean;
} | null> {
	if (!isCapacitorNative()) return null;
	try {
		if (isIosApp()) {
			return { isRunning: localStorage.getItem(IOS_RUNNER_ON_KEY) === '1', isConnected: false, notificationPermission: await iosPermission() };
		}
		return await AlanbixPushNative.getStatus();
	} catch (e) {
		console.warn('[Alanbix Push] getNativePushStatus error:', e);
		return null;
	}
}

/**
 * Demande la permission système POST_NOTIFICATIONS sur Android 13+
 */
export async function requestNativeNotificationPermission(): Promise<'granted' | 'denied' | 'default'> {
	if (!isCapacitorNative()) {
		if (typeof window !== 'undefined' && 'Notification' in window) {
			return (await Notification.requestPermission()) as 'granted' | 'denied' | 'default';
		}
		return 'denied';
	}
	try {
		if (isIosApp()) {
			await LocalNotifications.requestPermissions();
			return await iosPermission();
		}
		const res = await AlanbixPushNative.requestNotificationPermission();
		return res?.status || 'default';
	} catch (e) {
		console.warn('[Alanbix Push] requestNativeNotificationPermission error:', e);
		return 'default';
	}
}

/**
 * Ouvre l'écran des paramètres de batterie système pour exclure l'appli de l'optimisation
 */
export async function openBatterySettings(): Promise<void> {
	if (!isCapacitorNative() || isIosApp()) return;
	try {
		await AlanbixPushNative.openBatteryOptimizationSettings();
	} catch (e) {
		console.warn('[Alanbix Push] openBatteryOptimizationSettings error:', e);
	}
}

/**
 * Ouvre les réglages système de notification de l'application
 */
export async function openSystemNotificationSettings(): Promise<void> {
	if (!isCapacitorNative() || isIosApp()) return;
	try {
		await AlanbixPushNative.openNotificationSettings();
	} catch (e) {
		console.warn('[Alanbix Push] openSystemNotificationSettings error:', e);
	}
}

/**
 * Vérifie et consomme un deep link stocké au lancement de l'application
 */
export async function checkAndHandlePendingDeepLink(onNavigate: (url: string) => void): Promise<void> {
	if (!isCapacitorNative()) return;
	try {
		if (isIosApp()) {
			// A tap on a notification of the background check opens its page
			await LocalNotifications.removeAllListeners();
			await LocalNotifications.addListener('localNotificationActionPerformed', (action) => {
				const link = action.notification?.extra?.link;
				if (link) onNavigate(link);
			});
			return;
		}
		const res = await AlanbixPushNative.getPendingDeepLink();
		if (res && res.link) {
			onNavigate(res.link);
		}
	} catch (e) {
		console.warn('[Alanbix Push] checkAndHandlePendingDeepLink error:', e);
	}
}


