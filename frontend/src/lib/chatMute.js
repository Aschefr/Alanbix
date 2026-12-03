// A player's mute in the public chat, as the administration shows it: its end and the time left.
import { readable } from 'svelte/store';

/** The current time, refreshed every 15 s: a running mute counts down and ends on screen by itself. */
export const muteClock = readable(Date.now(), (set) => {
	set(Date.now());
	const id = setInterval(() => set(Date.now()), 15000);
	return () => clearInterval(id);
});

/** The end of the player's mute as a Date, or null when there is none or it is over. The server sends
 * UTC; a date without a zone would be read as local time (a 15 min mute looked over at once in France). */
export function muteEnd(player, now = Date.now()) {
	const iso = player?.public_chat_muted_until;
	if (!iso) return null;
	now = Math.max(now, Date.now());   // the clock above may be up to 15 s behind
	const end = new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : iso + 'Z');
	return end.getTime() > now ? end : null;
}

/** "14 min", "1 h 05", "24 h": what is left, rounded up to the minute. */
export function muteLeft(end, now = Date.now()) {
	now = Math.max(now, Date.now());
	const mins = Math.max(1, Math.ceil((end.getTime() - now) / 60000));
	if (mins < 60) return `${mins} min`;
	const h = Math.floor(mins / 60), m = mins % 60;
	return m ? `${h} h ${String(m).padStart(2, '0')}` : `${h} h`;
}

export const muteTime = (end) => end.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
