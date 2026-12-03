// The pages of Administration › Settings, in the order of the list, in four blocks set apart by a thin line:
// what is adjusted during the LAN, the AI assistant, the connections and tools set once before, the danger zone.
// `label` is an i18n key. `desktop`: shown on a phone as "on a computer" only.
export const SETTINGS_PAGES = [
	{ id: 'gs-event', icon: 'flag', label: 'admin_settings_section_event', block: 'event' },
	{ id: 'gs-tournaments', icon: 'trophy', label: 'admin_settings_section_tournaments', block: 'event' },
	{ id: 'gs-chat', icon: 'chat', label: 'admin_settings_section_chat', block: 'event' },
	// servers and the model's settings share one page: the model is chosen on each server, its settings follow
	{ id: 'gi-servers', icon: 'server', label: 'admin_ai_nav_servers_model', block: 'ai' },
	{ id: 'gi-behaviour', icon: 'shield-check', label: 'admin_ai_nav_behaviour', block: 'ai' },
	{ id: 'gi-prompts', icon: 'pencil', label: 'admin_ai_nav_prompts', block: 'ai' },
	{ id: 'gi-knowledge', icon: 'book-open', label: 'admin_ai_nav_knowledge', block: 'ai' },
	{ id: 'gs-services', icon: 'server', label: 'admin_settings_section_services', block: 'tools' },
	{ id: 'translations', icon: 'globe', label: 'admin_settings_translations', block: 'tools', desktop: true },
	{ id: 'gs-danger', icon: 'alert-triangle', label: 'admin_settings_danger_zone', block: 'danger' }
];

export const isSettingsPage = (id) => SETTINGS_PAGES.some(p => p.id === id);

// Pages that were merged into another one (1.51): their old address lands on the page that holds them now.
const MERGED = { 'gi-model': 'gi-servers' };
export const settingsPageOf = (id) => MERGED[id] || id;

// The page after this one, for the "Next page" link; none after the last tool (the danger zone is never "next").
export function nextSettingsPage(id) {
	const i = SETTINGS_PAGES.findIndex(p => p.id === id);
	const next = i >= 0 ? SETTINGS_PAGES[i + 1] : null;
	return next && next.block !== 'danger' ? next.id : null;
}

// Links written before the settings became pages: ?subtab=ia, ?subtab=general.
export function settingsPageFromLegacy(subtab) {
	if (subtab === 'ia') return 'gi-servers';
	if (subtab === 'general') return 'gs-event';
	return null;
}
