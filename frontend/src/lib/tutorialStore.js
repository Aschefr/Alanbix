import { writable } from 'svelte/store';

export const tutorialActive = writable(false);
export const tutorialStepIndex = writable(0);

// Each step points at a menu entry: the first selector shown on screen wins (side menu on a computer,
// bottom bar or top bar on a phone). A step with nothing shown is left out, so "Get ready" only
// appears when the LAN is linked to LANCommander. Texts: tutorial_<id>_title / tutorial_<id>_text.
export const TUTORIAL_STEPS = [
	{ id: 'tournaments', icon: 'trophy', selectors: ['a.nav-item[href^="/dashboard/tournaments"]', 'a.bottom-tab[href^="/dashboard/tournaments"]'] },
	{ id: 'preparation', icon: 'check-circle', selectors: ['a.nav-item[href^="/dashboard/preparation"]', 'a.top-action-btn[href^="/dashboard/preparation"]', '.top-more[data-prep] > .top-action-btn'] },
	{ id: 'players', icon: 'chat', selectors: ['a.nav-item[href^="/dashboard/players"]', 'a.bottom-tab[href^="/dashboard/players"]'] },
	{ id: 'ai', icon: 'bot', selectors: ['a.nav-item[href^="/dashboard/ai"]', 'a.bottom-tab[href^="/dashboard/ai"]'] },
	{ id: 'map', icon: 'map', selectors: ['a.nav-item[href^="/dashboard/map"]', 'a.top-action-btn[href^="/dashboard/map"]'] },
	{ id: 'info', icon: 'clipboard', selectors: ['a.nav-item[href^="/dashboard/info"]', 'a.top-action-btn[href^="/dashboard/info"]', '.top-more > .top-action-btn'] },
	{ id: 'profile', icon: 'user', selectors: ['a.user-profile', 'a.bottom-tab[href^="/dashboard/profile"]'] },
];

/** The element a step points at, or null when none of its entries is on screen. */
export function stepTarget(step) {
	if (typeof document === 'undefined') return null;
	for (const selector of step.selectors) {
		for (const el of document.querySelectorAll(selector)) {
			if (el.getClientRects().length > 0) return el;
		}
	}
	return null;
}

export function startTutorial() {
	tutorialStepIndex.set(0);
	tutorialActive.set(true);
}

export function stopTutorial() {
	tutorialActive.set(false);
}
