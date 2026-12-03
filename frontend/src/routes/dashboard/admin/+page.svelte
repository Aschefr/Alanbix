<script>
	import { onMount, onDestroy, tick } from 'svelte';
	import { api } from '$lib/api';
	import { wsMessageStore } from '$lib/ws';
	import { t, customPageTitle } from '$lib/i18nStore';
	import Icon from '$lib/components/Icon.svelte';
	import AdminTournamentsTab from './components/AdminTournamentsTab.svelte';
	import AdminPlayersTab from './components/AdminPlayersTab.svelte';
	import AdminSettingsTab from './components/AdminSettingsTab.svelte';
	import { replaceState } from '$app/navigation';
	import { isSettingsPage, settingsPageFromLegacy, settingsPageOf } from './components/settingsPages';
	import { scoresToEnter } from './components/regieQueue';
	import AdminConversationsTab from './components/AdminConversationsTab.svelte';
	import AdminDiagnosticsTab from './components/AdminDiagnosticsTab.svelte';
	import AdminAwardsTab from './components/AdminAwardsTab.svelte';
	import AdminRegieTab from './components/AdminRegieTab.svelte';
	import { SETUP_STEPS, loadSetupRaw, saveSetup } from '$lib/adminSetup';
	// the control room's badge, counted here so it shows from the start: pending help calls + scores to enter
	let pendingCalls = 0;
	$: regiePending = pendingCalls + scoresToEnter(tournaments).length;

	// Guided setup reminder: shown until the admin finishes or hides it
	let setupState = undefined;
	$: setupPending = setupState !== undefined && (!setupState || setupState.status === 'in_progress');
	$: setupDone = setupState ? SETUP_STEPS.filter(s => setupState.steps?.[s.id]).length : 0;
	async function hideSetup() {
		setupState = { current: 'event', steps: {}, ...(setupState || {}), status: 'skipped' };
		await saveSetup(setupState);
	}

	// Phone: the tab strip scrolls; fade the edges that hide more tabs and keep the active one in view
	let tabsEl;
	let fadeStart = false;
	let fadeEnd = false;
	function updateFade() {
		if (!tabsEl) return;
		fadeStart = tabsEl.scrollLeft > 4;
		fadeEnd = tabsEl.scrollLeft + tabsEl.clientWidth < tabsEl.scrollWidth - 4;
	}
	async function centerActiveTab() {
		await tick();
		tabsEl?.querySelector('button.active')?.scrollIntoView({ inline: 'center', block: 'nearest', behavior: 'smooth' });
		updateFade();
	}
	$: if (tabsEl && activeTab) centerActiveTab();

	let authorized = false;
	let wsUnsub = null;

	let activeTab = (typeof localStorage !== 'undefined' && localStorage.getItem('admin_tab')) || 'regie';
	if (activeTab === 'games') activeTab = 'tournaments';
	// the open settings page; on a phone the list of pages comes first (null), on a computer the last page used
	const savedSection = typeof localStorage !== 'undefined' ? settingsPageOf(localStorage.getItem('admin_settings_section')) : null;
	const phoneWidth = typeof window !== 'undefined' && window.matchMedia('(max-width: 900px)').matches;
	const startParams = typeof window !== 'undefined' ? new URLSearchParams(window.location.search) : null;
	const urlSection = startParams && settingsPageOf(startParams.get('section') || settingsPageFromLegacy(startParams.get('subtab')));
	let settingsSection = isSettingsPage(urlSection) ? urlSection : phoneWidth ? null : (isSettingsPage(savedSection) ? savedSection : 'gs-event');
	let urlReady = false; // the address is only rewritten once the one we arrived with has been read
	let selectedConvId = null;

	let playersTabRef = null;
	let conversationsTabRef = null;
	let awardsTabRef = null;

	$: if (typeof localStorage !== 'undefined') localStorage.setItem('admin_tab', activeTab);
	$: if (typeof localStorage !== 'undefined' && settingsSection) localStorage.setItem('admin_settings_section', settingsSection);
	// the address names the open page, so Back and a shared link land on it
	$: if (typeof window !== 'undefined' && urlReady) {
		const url = new URL(window.location.href);
		const want = activeTab === 'settings' && settingsSection ? settingsSection : null;
		// a "tab=settings" left behind would reopen Settings on F5 from another tab
		const staleTab = activeTab !== 'settings' && url.searchParams.get('tab') === 'settings';
		if ((url.searchParams.get('section') || null) !== want || staleTab) {
			if (want) { url.searchParams.set('tab', 'settings'); url.searchParams.set('section', want); }
			else url.searchParams.delete('section');
			if (staleTab) url.searchParams.delete('tab');
			url.searchParams.delete('subtab');
			replaceState(url, {});
		}
	}

	$: {
		let baseAdmin = $t('nav_administration');
		let tabName = baseAdmin;
		if (activeTab === 'regie') tabName = `${baseAdmin} - ${$t('admin_tab_regie')}`;
		else if (activeTab === 'tournaments') tabName = `${baseAdmin} - ${$t('admin_tab_tournaments')}`;
		else if (activeTab === 'players') tabName = `${baseAdmin} - ${$t('admin_tab_players')}`;
		else if (activeTab === 'settings') tabName = `${baseAdmin} - ${$t('admin_tab_settings')}`;
		else if (activeTab === 'conversations') tabName = `${baseAdmin} - ${$t('admin_tab_conversations')}`;
		else if (activeTab === 'awards') tabName = `${baseAdmin} - ${$t('admin_tab_awards')}`;
		else if (activeTab === 'diagnostics') tabName = `${baseAdmin} - ${$t('admin_tab_diagnostics')}`;
		customPageTitle.set(tabName);
	}

	// Tournaments & Games state (passed down to TournamentsTab)
	let games = [];
	let tournaments = [];
	let adminUnreadConvsCount = 0;

	// Toast Notification System
	let toasts = [];
	let toastId = 0;
	function toast(message, type = 'info') {
		const id = ++toastId;
		toasts = [...toasts, { id, message, type, leaving: false }];
		setTimeout(() => {
			toasts = toasts.map(t => t.id === id ? { ...t, leaving: true } : t);
			setTimeout(() => { toasts = toasts.filter(t => t.id !== id); }, 400);
		}, 3000);
	}

	function portal(node) {
		document.body.appendChild(node);
		return {
			destroy() {
				if (node.parentNode) {
					node.parentNode.removeChild(node);
				}
			}
		};
	}

	async function loadGamesAndTournaments() {
		try { games = await api.get('/tournaments/games'); } catch {}
		try { tournaments = await api.get('/tournaments'); } catch {}
	}

	async function loadPendingCalls() {
		try { pendingCalls = (await api.get('/ia/admin-calls?status=pending')).length; } catch {}
	}

	async function loadAdminUnreadCount() {
		try {
			const convs = await api.get('/ia/admin/conversations');
			adminUnreadConvsCount = convs.reduce((sum, c) => sum + (c.unread_count || 0), 0);
		} catch {}
	}

	function handleDataReset() {
		loadGamesAndTournaments();
		loadAdminUnreadCount();
	}

	onMount(async () => {
		try {
			const me = await api.get('/me');
			if (!me.is_admin) {
				window.location.href = '/dashboard';
				return;
			}
			authorized = true;
		} catch {
			window.location.href = '/';
			return;
		}

		loadSetupRaw().then(s => setupState = s);
		await loadGamesAndTournaments();
		await loadAdminUnreadCount();
		loadPendingCalls();

		// URL query parameters routing
		const params = new URLSearchParams(window.location.search);
		const tabParam = params.get('tab');
		const convParam = params.get('conv');
		const scrollToParam = params.get('scroll_to');

		if (tabParam) activeTab = tabParam;
		if (convParam) selectedConvId = parseInt(convParam, 10);
		urlReady = true;

		if (scrollToParam) {
			setTimeout(() => {
				const el = document.getElementById(scrollToParam);
				if (el) el.scrollIntoView({ behavior: 'smooth', block: 'center' });
			}, 300);
		}

		wsUnsub = wsMessageStore.subscribe(msg => {
			if (!msg) return;
			if (msg.type === 'games_updated' || msg.type?.startsWith('tournament_')) {
				loadGamesAndTournaments();
			}
			if (msg.type === 'chat_updated' || msg.type === 'user_message_during_override') {
				loadAdminUnreadCount();
			}
			if (msg.type === 'admin_calls_updated') loadPendingCalls();
		});
	});

	onDestroy(() => {
		if (wsUnsub) wsUnsub();
	});
</script>


{#if authorized}
<div class="admin-view">
	<header class="flex-row justify-between items-center">
		<div class="admin-heading">
			<h1 class="title-premium page-title-icon"><span class="zone-icon"><Icon name="gear" size={22} /></span> {$t('admin_title')}</h1>
			<span class="zone-label"><Icon name="shield-check" size={14} /> {$t('admin_zone_label')}</span>
		</div>
	</header>
	<!-- stays at the top of the screen while the page scrolls: switching tab never needs a scroll back up -->
	<div class="tabs" class:fade-start={fadeStart} class:fade-end={fadeEnd} bind:this={tabsEl} on:scroll={updateFade}>
		<button class={activeTab === 'regie' ? 'active' : ''} on:click={() => activeTab = 'regie'}>
			{$t('admin_tab_regie')}
			{#if regiePending > 0}<span class="regie-badge">{regiePending}</span>{/if}
		</button>
		<button class={activeTab === 'tournaments' ? 'active' : ''} on:click={() => activeTab = 'tournaments'}>{$t('admin_tab_tournaments')}</button>
		<button class={activeTab === 'players' ? 'active' : ''} on:click={() => { activeTab = 'players'; if (playersTabRef) playersTabRef.loadPlayers(); }}>{$t('admin_tab_players')}</button>
		<button class={activeTab === 'conversations' ? 'active' : ''} on:click={() => { activeTab = 'conversations'; if (conversationsTabRef) conversationsTabRef.loadAdminConversations(); }}>
			{$t('admin_tab_chats')}
			{#if adminUnreadConvsCount > 0}
				<span class="tab-unread-badge">{adminUnreadConvsCount}</span>
			{/if}
		</button>
		<button class={activeTab === 'awards' ? 'active' : ''} on:click={() => { activeTab = 'awards'; if (awardsTabRef) awardsTabRef.loadAwardsTab(); }}><Icon name="trophy" size={15} /> {$t('admin_tab_awards')}</button>
		<!-- set up before the LAN or repair: kept apart, after the tabs used during the event -->
		<span class="tabs-sep" aria-hidden="true"></span>
		<button class="tab-tool" class:active={activeTab === 'settings'} on:click={() => activeTab = 'settings'}>{$t('admin_tab_settings')}</button>
		<button class="tab-tool" class:active={activeTab === 'diagnostics'} on:click={() => activeTab = 'diagnostics'}>{$t('admin_tab_diagnostics')}</button>
	</div>

	{#if setupPending}
		<div class="setup-banner" role="status">
			<span class="setup-banner-icon"><Icon name="flag" size={20} /></span>
			<div class="setup-banner-text">
				<strong>{$t(setupState ? 'setup_banner_resume_title' : 'setup_banner_title')}</strong>
				<span>{setupState ? $t('setup_banner_resume_desc', { done: setupDone, total: SETUP_STEPS.length - 1 }) : $t('setup_banner_desc')}</span>
			</div>
			<div class="setup-banner-actions">
				<button class="btn-quiet-sm" on:click={hideSetup}>{$t('setup_banner_hide')}</button>
				<a class="btn-primary" href="/dashboard/setup">{$t(setupState ? 'setup_banner_resume' : 'setup_banner_start')}</a>
			</div>
		</div>
	{/if}

	<div class="tab-content animate-in">
		{#if activeTab === 'regie'}
			<AdminRegieTab {games} {tournaments} onReload={loadGamesAndTournaments} onOpenConversation={(id) => { selectedConvId = id; activeTab = 'conversations'; }} {toast} />
		{:else if activeTab === 'tournaments'}
			<AdminTournamentsTab {games} {tournaments} onReload={loadGamesAndTournaments} {toast} />
		{:else if activeTab === 'players'}
			<AdminPlayersTab bind:this={playersTabRef} {toast} />
		{:else if activeTab === 'settings'}
			<AdminSettingsTab bind:section={settingsSection} onDataReset={handleDataReset} {toast} />
		{:else if activeTab === 'conversations'}
			<AdminConversationsTab bind:this={conversationsTabRef} initialConvId={selectedConvId} onUnreadChange={(n) => adminUnreadConvsCount = n} onOpenRegie={() => activeTab = 'regie'} {toast} />
		{:else if activeTab === 'awards'}
			<AdminAwardsTab bind:this={awardsTabRef} {toast} />
		{:else if activeTab === 'diagnostics'}
			<AdminDiagnosticsTab />
		{/if}
	</div>
</div>

<!-- Toast Notifications (alone in their {#if}: a moved last node would make Svelte 5 erase the next page) -->
{#if toasts.length > 0}
	<div class="toast-container" use:portal>
		{#each toasts as t (t.id)}
			<div class="toast {t.type} {t.leaving ? 'toast-leave' : 'toast-enter'}">
				<span class="toast-icon">
					<Icon name={t.type === 'success' ? 'check-circle' : t.type === 'error' ? 'x-circle' : 'info'} size={18} />
				</span>
				<span class="toast-msg">{t.message}</span>
			</div>
		{/each}
	</div>
{/if}
{/if}

<style>
	.admin-view { display: flex; flex-direction: column; gap: 1.5rem; }
	.admin-view > header { flex-direction: column; align-items: flex-start; gap: 0.75rem; }
	.admin-heading { display: flex; align-items: baseline; gap: 0.75rem; flex-wrap: wrap; }
	.zone-icon { display: inline-flex; color: var(--zone); }
	.zone-label { display: inline-flex; align-items: center; gap: 0.3rem; font-size: 0.8125rem; font-weight: 600; color: var(--zone); }
	/* first level of the administration: plain tabs, the active one underlined in the action blue */
	/* top: the page's own padding (1.5rem), so the strip sticks to the very top edge */
	.tabs { position: sticky; top: -1.5rem; z-index: 20; margin-top: -0.75rem; background: var(--bg-primary); display: flex; width: 100%; max-width: 100%; padding: 0; border: none; border-bottom: 1px solid var(--glass-border); border-radius: 0; flex-wrap: nowrap; overflow-x: auto; gap: 0.25rem; scrollbar-width: none; }
	.tabs::-webkit-scrollbar { display: none; }
	.tabs button { display: inline-flex; align-items: center; justify-content: center; gap: 0.35rem; min-height: 44px; padding: 0 0.75rem; border: none; background: transparent; color: var(--text-dim); cursor: pointer; font-weight: 600; border-radius: 0; box-shadow: inset 0 -2px 0 transparent; transition: color 0.15s ease, box-shadow 0.15s ease; font-size: 0.875rem; font-family: var(--font-main); white-space: nowrap; flex-shrink: 0; }
	.tabs button:hover:not(.active) { color: var(--text-main); }
	/* the active tab says where you are: underlined in the administration's amber (actions stay blue) */
	.tabs button.active { color: var(--text-main); box-shadow: inset 0 -2px 0 var(--zone); font-weight: 700; }
	.tabs-sep { flex: 0 0 auto; width: 1px; align-self: center; height: 1.25rem; margin: 0 0.35rem 0 auto; background: var(--glass-border); }
	.tabs button.tab-tool:not(.active) { color: var(--text-muted); }
	.tab-unread-badge { margin-left: 0.15rem; min-width: 1.25rem; padding: 0 0.35rem; border-radius: var(--radius-sm); background: #15803d; color: #fff; font-size: 0.75rem; font-weight: 700; line-height: 1.25rem; text-align: center; }

	/* Toast System */
	.toast-container { position: fixed; top: 1.5rem; right: 1.5rem; z-index: 10000; display: flex; flex-direction: column; gap: 0.75rem; pointer-events: none; }
	.toast { display: flex; align-items: center; gap: 0.75rem; padding: 0.75rem 1.25rem; border-radius: var(--radius-lg); background: var(--bg-secondary); border: 1px solid var(--border-strong); box-shadow: var(--popover-shadow); font-size: 0.88rem; font-weight: 600; pointer-events: auto; min-width: 260px; }
	.toast.success { border-color: rgba(34, 197, 94, 0.45); color: var(--success); }
	.toast.error { border-color: rgba(239, 68, 68, 0.45); color: var(--danger); }
	.toast.info { border-color: color-mix(in srgb, var(--accent) 45%, transparent); color: var(--accent); }
	.toast-icon { font-size: 1rem; }
	.toast-msg { flex-grow: 1; }

	.toast-enter { animation: toastIn 0.4s cubic-bezier(0.16, 1, 0.3, 1) forwards; }
	.toast-leave { animation: toastOut 0.4s ease-in forwards; }

	@keyframes toastIn {
		from { opacity: 0; transform: translateX(80px) scale(0.9); }
		to { opacity: 1; transform: translateX(0) scale(1); }
	}
	@keyframes toastOut {
		from { opacity: 1; transform: translateX(0) scale(1); }
		to { opacity: 0; transform: translateX(80px) scale(0.9); }
	}
	.setup-banner { display: flex; align-items: center; gap: 1rem; padding: 1rem 1.25rem; border: 1px solid color-mix(in srgb, var(--accent) 35%, var(--glass-border)); border-radius: var(--radius-lg); background: color-mix(in srgb, var(--accent) 7%, var(--bg-secondary)); }
	.setup-banner-icon { flex-shrink: 0; width: 40px; height: 40px; border-radius: var(--radius-md); display: inline-flex; align-items: center; justify-content: center; background: var(--accent-soft); color: var(--accent); }
	.setup-banner-text { flex: 1; display: flex; flex-direction: column; gap: 0.15rem; min-width: 0; }
	.setup-banner-text span { font-size: 0.88rem; color: var(--text-dim); line-height: 1.45; }
	.setup-banner-actions { display: flex; align-items: center; gap: 0.5rem; flex-shrink: 0; }
	.setup-banner-actions .btn-primary { text-decoration: none; white-space: nowrap; }
	.btn-quiet-sm { background: transparent; border: none; color: var(--text-dim); font: inherit; font-size: 0.85rem; font-weight: 600; padding: 0.45rem 0.7rem; border-radius: var(--radius-md); cursor: pointer; }
	.btn-quiet-sm:hover { color: var(--text-main); background: var(--hover-tint); }
	@media (max-width: 600px) {
		.setup-banner { flex-wrap: wrap; padding: 0.9rem; gap: 0.75rem; }
		.setup-banner-icon { display: none; }
		.setup-banner-actions { width: 100%; justify-content: flex-end; }
	}
	.regie-badge { background: #dc2626; color: #fff; padding: 0.05rem 0.4rem; border-radius: var(--radius-sm); font-variant-numeric: tabular-nums; font-size: 0.75rem; font-weight: 700; margin-left: 0.3rem; }
	/* Phone: title above, tabs as one horizontally scrollable strip */
	@media (max-width: 900px) {
		.admin-view { gap: 0.75rem; }
		.admin-view > header { flex-direction: column; align-items: stretch; gap: 0.5rem; }
		.admin-view h1 { font-size: 1.35rem; margin: 0; }
		.tabs { flex-wrap: nowrap; overflow-x: auto; scrollbar-width: none; top: var(--mobile-top-h, 52px); margin-top: -0.25rem; }
		.tabs::-webkit-scrollbar { display: none; }
		.tabs button { flex-shrink: 0; white-space: nowrap; padding: 0 0.7rem; }
		/* the translation editor is for computers only */
		.tabs button.desktop-only { display: none; }
		/* the edges that hide other tabs fade out */
		.tabs.fade-end { -webkit-mask-image: linear-gradient(to right, #000 calc(100% - 36px), transparent); mask-image: linear-gradient(to right, #000 calc(100% - 36px), transparent); }
		.tabs.fade-start { -webkit-mask-image: linear-gradient(to left, #000 calc(100% - 36px), transparent); mask-image: linear-gradient(to left, #000 calc(100% - 36px), transparent); }
		.tabs.fade-start.fade-end { -webkit-mask-image: linear-gradient(to right, transparent, #000 36px, #000 calc(100% - 36px), transparent); mask-image: linear-gradient(to right, transparent, #000 36px, #000 calc(100% - 36px), transparent); }

		/* Flat sections: the content gets the full width instead of a card inside a card, and the page scrolls once */
		.tab-content :global(section.glass),
		.tab-content :global(.players-view.glass) {
			/* !important: the phone theme frames every .glass card with an !important border, which left a frame hugging the content */
			background: transparent; border: none !important; box-shadow: none; backdrop-filter: none; border-radius: 0 !important;
			padding: 0.25rem 0 !important;
			max-height: none !important; overflow: visible !important;
		}
		.tab-content :global(section.glass + section.glass),
		.tab-content :global(section.glass + .players-view.glass) {
			border-top: 1px solid var(--glass-border) !important; padding-top: 1rem !important;
		}
		.tab-content :global(.rg-list) { max-height: none; overflow: visible; }
		/* Exception: the AI conversations list stays in its own scrolling frame so the admin calls below stay close */
		.tab-content :global(section.glass.conv-list) {
			max-height: min(55vh, 460px) !important; overflow-y: auto !important; overscroll-behavior: contain;
			border: 1px solid var(--glass-border) !important; border-radius: var(--radius-lg) !important; padding: 0.5rem 0.6rem !important;
			background: var(--surface-sunken);
		}
	}
	@media (max-width: 1100px) { :global(html.conv-chat-open) .admin-view > header { display: none; } }
</style>
