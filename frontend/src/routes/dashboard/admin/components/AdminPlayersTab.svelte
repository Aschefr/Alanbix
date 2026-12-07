<script>
	import { get } from 'svelte/store';
	import { onMount, onDestroy } from 'svelte';
	import { api } from '$lib/api';
	import { t } from '$lib/i18nStore';
	import { fmtPts } from '$lib/utils';
	import { wsMessageStore } from '$lib/ws';
	import Icon from '$lib/components/Icon.svelte';
	import PlayerSheet from './PlayerSheet.svelte';
	import { muteClock, muteEnd, muteLeft } from '$lib/chatMute';

	export let toast = (msg, type) => {};

	let allPlayers = [];
	$: existingTeams = Array.from(new Set(allPlayers.map(p => p.team_name?.trim()).filter(Boolean))).sort();

	// every action on a player lives in one window, opened from the row
	let sheetId = null;

	let showCreatePlayer = false;
	let newPlayerData = { username: '', password: 'lan2025', team_name: '' };
	let creatingPlayer = false;
	let generatingPool = false;
	let overlayMouseDown = false;
	let playerQuery = '';
	$: searchedPlayers = playerQuery.trim()
		? allPlayers.filter(p => `${p.username} ${p.team_name || ''}`.toLowerCase().includes(playerQuery.trim().toLowerCase()))
		: allPlayers;

	// Column sorting (click a header; click again to reverse; a third click clears it)
	let sortKey = null;
	let sortDir = 1;
	let sortStep = 0; // 1 = first direction, 2 = reversed, then back to the server order
	function sortBy(key) {
		if (sortKey !== key) { sortKey = key; sortDir = key === 'points' ? -1 : 1; sortStep = 1; return; }
		if (sortStep === 1) { sortDir = -sortDir; sortStep = 2; return; }
		sortKey = null; sortStep = 0; sortDir = 1;
	}
	function sortValue(p, key) {
		if (key === 'points') return p.points || 0;
		if (key === 'team') return (p.team_name || '').toLowerCase();
		return (p.username || '').toLowerCase();
	}
	$: filteredPlayers = sortKey
		? [...searchedPlayers].sort((a, b) => {
			const x = sortValue(a, sortKey), y = sortValue(b, sortKey);
			return (x < y ? -1 : x > y ? 1 : 0) * sortDir;
		})
		: searchedPlayers;
	$: ariaSort = (key) => sortKey === key ? (sortDir === 1 ? 'ascending' : 'descending') : 'none';

	let wsUnsub = null;
	onMount(() => {
		loadPlayers();
		wsUnsub = wsMessageStore.subscribe(msg => {
			if (!msg) return;
			// a mute (from another admin or the assistant), a new name or team: the list follows
			if (msg.type === 'users_updated') { loadPlayers(); return; }
			if (msg.type === 'user_presence' && msg.user_id !== undefined) {
				const p = allPlayers.find(x => x.id === msg.user_id);
				if (p && p.is_online !== msg.is_online) {
					p.is_online = msg.is_online;
					allPlayers = allPlayers;
				}
			}
		});
	});

	onDestroy(() => {
		if (wsUnsub) wsUnsub();
	});

	function portal(node) {
		document.body.appendChild(node);
		return { destroy() { node.parentNode?.removeChild(node); } };
	}

	export async function loadPlayers() {
		try {
			allPlayers = await api.get('/admin/users');
		} catch (e) {
			toast(get(t)('admin_toast_players_load_error'), 'error');
		}
	}

	// the name field is ready to type in as soon as the window opens
	const focusNow = (node) => { setTimeout(() => node.focus(), 0); };

	function closeCreate() {
		showCreatePlayer = false;
		newPlayerData = { username: '', password: 'lan2025', team_name: '' };
	}
	async function createPlayer() {
		if (!newPlayerData.username.trim() || !newPlayerData.password.trim()) return;
		creatingPlayer = true;
		try {
			await api.post('/admin/users/create', newPlayerData);
			toast(get(t)('admin_toast_player_created', { name: newPlayerData.username }), 'success');
			closeCreate();
			await loadPlayers();
		} catch (e) {
			toast(e.message, 'error');
		}
		creatingPlayer = false;
	}

	async function generateTestPool() {
		generatingPool = true;
		try {
			const res = await api.post('/admin/users/generate-test-pool');
			toast(get(t)('admin_toast_test_players_generated', { count: res.created_count }), 'success');
			await loadPlayers();
		} catch (e) {
			toast(e.message, 'error');
		}
		generatingPool = false;
	}
	const onKey = (e) => { if (e.key === 'Escape' && showCreatePlayer) closeCreate(); };
</script>

<svelte:window on:keydown={onKey} />

<div class="players-view glass p-8">
	<div class="flex-row justify-between items-center mb-4 pt-toolbar">
		<h3><span class="head-ic"><Icon name="users" size={20} /></span> {$t('admin_players_title')} <span class="t-count">{allPlayers.length}</span></h3>
		<div class="flex-row gap-2 pt-tools">
			<div class="pt-search-wrap">
				<Icon name="search" size={15} />
				<input class="pt-search" type="search" bind:value={playerQuery} placeholder={$t('admin_players_search_placeholder')} aria-label={$t('admin_players_search_placeholder')} />
			</div>
			<button class="btn-primary btn-compact btn-ic" on:click={() => showCreatePlayer = true}>
				<Icon name="plus" size={15} /> {$t('admin_players_btn_add')}
			</button>
		</div>
	</div>

	{#if allPlayers.length === 0}
		<p class="text-dim text-xs">{$t("admin_players_none_registered")}</p>
	{:else}
		<div class="players-table">
			<div class="pt-header">
				<span class="pt-col pt-id">#</span>
				<span class="pt-col pt-name" aria-sort={ariaSort('name')}><button type="button" class="pt-sort" on:click={() => sortBy('name')}>{$t("admin_players_hdr_pseudo")}<span class="pt-sort-ic" class:on={sortKey === 'name'}><Icon name={sortKey === 'name' && sortDir === -1 ? 'chevron-up' : 'chevron-down'} size={12} /></span></button></span>
				<span class="pt-col pt-team" aria-sort={ariaSort('team')}><button type="button" class="pt-sort" on:click={() => sortBy('team')}>{$t("admin_players_hdr_team")}<span class="pt-sort-ic" class:on={sortKey === 'team'}><Icon name={sortKey === 'team' && sortDir === -1 ? 'chevron-up' : 'chevron-down'} size={12} /></span></button></span>
				<span class="pt-col pt-pts" aria-sort={ariaSort('points')}><button type="button" class="pt-sort" on:click={() => sortBy('points')}>{$t("dash_modal_points_total")}<span class="pt-sort-ic" class:on={sortKey === 'points'}><Icon name={sortKey === 'points' && sortDir === -1 ? 'chevron-up' : 'chevron-down'} size={12} /></span></button></span>
				<span class="pt-col pt-actions"><span class="sr-only">{$t('admin_players_hdr_actions')}</span></span>
			</div>
			{#each filteredPlayers as p, i (p.id)}
				<!-- svelte-ignore a11y-click-events-have-key-events a11y-no-static-element-interactions -->
				<div class="pt-row {p.is_admin ? 'is-admin' : ''}" on:click={() => sheetId = p.id}>
					<span class="pt-col pt-id">{i + 1}</span>
					<span class="pt-col pt-name">
						{#if p.avatar_url}
							<div class="admin-avatar-small avatar-shape-{p.avatar_shape || 'circle'}"><img src={p.avatar_url} alt="" /></div>
						{/if}
						<span class="pt-who"><span class="pt-nameline"><span>{p.username}</span>
						{#if p.is_online}
							<span class="online-dot" title={$t('players_status_online')}></span>
						{/if}
						{#if p.is_admin}<span class="admin-badge" title={$t('role_admin')}><Icon name="crown" size={13} /></span>{/if}
						{#if p.ia_blocked}<span class="ia-blocked-badge" title="{$t('admin_players_ia_blocked_tooltip')}"><Icon name="ban" size={14} /></span>{/if}
						{#if muteEnd(p, $muteClock)}
							<span class="chat-muted-badge" title={$t('admin_players_muted_badge')}><Icon name="volume-x" size={13} /> {muteLeft(muteEnd(p, $muteClock), $muteClock)}</span>
						{/if}
						</span><span class="pt-sub">{p.team_name || '—'} · {$fmtPts(p.points || 0)} {$t('common_pts')}</span></span>
					</span>
					<span class="pt-col pt-team">{p.team_name || '—'}</span>
					<span class="pt-col pt-pts">{$fmtPts(p.points || 0)}</span>
					<span class="pt-col pt-actions">
						<button class="btn-row" on:click|stopPropagation={() => sheetId = p.id}>{$t('player_sheet_manage')} <Icon name="chevron-right" size={14} /></button>
					</span>
				</div>
			{:else}
				<p class="text-dim pt-empty">{$t('admin_players_no_match')}</p>
			{/each}
		</div>
	{/if}

	<details class="test-tools">
		<summary>{$t('admin_players_test_tools')}</summary>
		<p class="text-dim">{$t('admin_players_test_tools_hint')}</p>
		<button class="btn-dev btn-sm" on:click={generateTestPool} disabled={generatingPool}>
			{generatingPool ? $t('admin_players_generating') : $t('admin_players_btn_gen20')}
		</button>
	</details>
</div>

{#if sheetId !== null}
	<PlayerSheet playerId={sheetId} players={allPlayers} {existingTeams} {toast} onClose={() => sheetId = null} onChanged={loadPlayers} />
{/if}

{#if showCreatePlayer}
	<!-- svelte-ignore a11y-no-noninteractive-element-interactions -->
	<!-- svelte-ignore a11y-click-events-have-key-events -->
	<div class="modal-overlay-global" use:portal role="dialog" aria-modal="true" aria-labelledby="cp-title"
		on:mousedown={(e) => { if (e.target === e.currentTarget) overlayMouseDown = true; }}
		on:mouseup={(e) => { if (overlayMouseDown && e.target === e.currentTarget) closeCreate(); overlayMouseDown = false; }}>
		<form class="modal-card-global narrow glass" on:click|stopPropagation on:submit|preventDefault={createPlayer}>
			<header class="edit-modal-header">
				<div class="mh-main">
					<span class="mh-ic"><Icon name="plus" size={20} /></span>
					<div class="mh-text"><h3 id="cp-title">{$t('admin_players_btn_add')}</h3></div>
				</div>
				<button class="close-btn" type="button" on:click={closeCreate} aria-label={$t('common_close')}><Icon name="x" size={18} /></button>
			</header>
			<div class="edit-modal-body">
				<datalist id="admin-existing-teams">
					{#each existingTeams as team}<option value={team}></option>{/each}
				</datalist>
				<div class="edit-field">
					<label for="cp-name">{$t("admin_players_modal_pseudo")}</label>
					<input id="cp-name" type="text" use:focusNow bind:value={newPlayerData.username} placeholder="{$t('admin_players_pseudo_placeholder')}" />
				</div>
				<div class="edit-grid-2col">
					<div class="edit-field">
						<label for="cp-pwd">{$t("admin_players_modal_password")}</label>
						<input id="cp-pwd" type="text" bind:value={newPlayerData.password} placeholder="{$t('admin_players_pwd_placeholder')}" />
					</div>
					<div class="edit-field">
						<label for="cp-team">{$t("admin_players_modal_team")}</label>
						<input id="cp-team" type="text" bind:value={newPlayerData.team_name} list="admin-existing-teams" placeholder="{$t('admin_players_team_placeholder')}" />
					</div>
				</div>
			</div>
			<footer class="edit-modal-footer">
				<button class="btn-secondary" type="button" on:click={closeCreate}>{$t('admin_settings_cancel')}</button>
				<button class="btn-primary btn-ic" type="submit" disabled={creatingPlayer || !newPlayerData.username.trim() || !newPlayerData.password.trim()}>
					<Icon name={creatingPlayer ? 'hourglass' : 'check'} size={16} /> {$t("admin_players_modal_btn_create")}
				</button>
			</footer>
		</form>
	</div>
{/if}

<style>
	.players-view { border-radius: var(--radius-lg); }
	.players-view h3 { font-size: var(--fs-section); font-weight: 700; display: flex; align-items: center; gap: 0.6rem; margin: 0; }
	.players-table { display: flex; flex-direction: column; gap: 0; border-radius: var(--radius-lg); overflow: hidden; border: 1px solid var(--glass-border); }
	.pt-header { display: flex; padding: 0.6rem 0.8rem; background: var(--surface-sunken); font-weight: 700; font-size: 0.8125rem; color: var(--text-dim); border-bottom: 1px solid var(--glass-border); }
	.pt-row { display: flex; padding: 0.55rem 0.8rem; align-items: center; border-bottom: 1px solid rgba(255,255,255,0.03); transition: background 0.15s; }
	.pt-row { cursor: pointer; }
	.pt-row:hover { background: var(--hover-tint); }
	.pt-row:hover .btn-row, .btn-row:hover, .btn-row:focus-visible { border-color: var(--accent); color: var(--accent); }
	.pt-row:last-child { border-bottom: none; }
	.pt-row.is-admin { background: color-mix(in srgb, var(--accent) 6%, transparent); }
	.pt-sort { all: unset; display: inline-flex; align-items: center; gap: 0.25rem; cursor: pointer; text-transform: inherit; letter-spacing: inherit; font-weight: inherit; color: inherit; }
	.pt-sort:hover, .pt-sort:focus-visible { color: var(--text-main); }
	.pt-sort-ic { display: inline-flex; opacity: 0; }
	.pt-sort:hover .pt-sort-ic, .pt-sort-ic.on { opacity: 1; color: var(--accent); }
	.pt-pts .pt-sort { justify-content: center; width: 100%; }
	.pt-header .pt-pts { color: inherit; }
	.pt-who { display: flex; flex-direction: column; min-width: 0; }
	.pt-nameline { display: inline-flex; align-items: center; gap: 0.4rem; min-width: 0; }
	.pt-sub { display: none; font-size: 0.75rem; font-weight: 600; color: var(--text-dim); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
	.pt-col { font-size: 0.875rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
	.pt-id { width: 36px; flex-shrink: 0; color: var(--text-muted); font-size: 0.8rem; }
	.pt-name { flex: 3; min-width: 0; font-weight: 700; display: flex; align-items: center; gap: 0.4rem; }
	.pt-team { flex: 2; min-width: 0; color: var(--text-dim); }
	.pt-pts { width: 170px; flex-shrink: 0; text-align: center; font-weight: 700; color: var(--text-main); font-variant-numeric: tabular-nums; }
	.pt-actions { width: 120px; flex-shrink: 0; display: flex; gap: 0.3rem; align-items: center; justify-content: flex-end; flex-wrap: nowrap; }
	.admin-badge { display: inline-flex; align-items: center; padding: 0.15rem 0.35rem; background: rgba(234,179,8,0.15); color: #eab308; border-radius: 6px; }
	.pt-search { width: 260px; padding: 0.45rem 0.7rem; font-size: 0.875rem; border-radius: var(--radius-md); }
	.btn-row { display: inline-flex; align-items: center; gap: 0.35rem; background: var(--hover-tint); border: 1px solid var(--glass-border); color: var(--text-main); border-radius: var(--radius-md); padding: 0.35rem 0.8rem; font-size: 0.8125rem; font-weight: 600; cursor: pointer; white-space: nowrap; }

	.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
	.pt-empty { padding: 1rem; margin: 0; font-size: 0.9rem; }
	.test-tools { margin-top: 1.5rem; font-size: 0.85rem; color: var(--text-dim); }
	.test-tools summary { cursor: pointer; font-weight: 600; }
	.test-tools p { margin: 0.5rem 0; }
	.mb-4 { margin-bottom: 1rem; }
	.t-count { font-size: 0.75rem; background: var(--surface-sunken); color: var(--text-dim); padding: 0.1rem 0.5rem; border-radius: var(--radius-sm); font-weight: 700; border: 1px solid var(--glass-border); font-variant-numeric: tabular-nums; }
	.p-8 { padding: 1.5rem; }
	.gap-2 { gap: 0.5rem; }
	.btn-sm { font-size: 0.7rem; padding: 0.35rem 0.7rem; border-radius: var(--radius-md); font-weight: 700; white-space: nowrap; }
	.btn-dev { background: rgba(168,85,247,0.15); color: #a855f7; border: 1px solid rgba(168,85,247,0.3); cursor: pointer; transition: all 0.15s; }
	.btn-dev:hover { background: rgba(168,85,247,0.3); border-color: #a855f7; }
	.btn-dev:disabled { opacity: 0.5; cursor: not-allowed; }
	.admin-avatar-small { width: 24px; height: 24px; border-radius: 50%; overflow: hidden; flex-shrink: 0; border: 1px solid var(--glass-border); }
	.admin-avatar-small img { width: 100%; height: 100%; object-fit: cover; border-radius: 50%; }
	.ia-blocked-badge { display: inline-flex; color: var(--warning); margin-left: 0.3rem; }
	.chat-muted-badge { display: inline-flex; align-items: center; gap: 0.2rem; margin-left: 0.2rem; padding: 0.05rem 0.4rem; border-radius: var(--radius-sm); font-size: 0.75rem; font-weight: 700; white-space: nowrap; font-variant-numeric: tabular-nums; color: var(--warning); background: color-mix(in srgb, var(--warning) 12%, transparent); }

	.head-ic { display: inline-flex; align-items: center; justify-content: center; width: 36px; height: 36px; border-radius: var(--radius-md); background: var(--accent-soft); color: var(--accent); }
	.online-dot { width: 8px; height: 8px; border-radius: 50%; background: var(--success); box-shadow: 0 0 6px color-mix(in srgb, var(--success) 60%, transparent); flex-shrink: 0; }
	.pt-search-wrap { position: relative; display: flex; align-items: center; color: var(--text-muted); }
	.pt-search-wrap :global(svg) { position: absolute; left: 0.65rem; pointer-events: none; }
	.pt-search-wrap .pt-search { padding-left: 2rem; }
	.pt-search-wrap .pt-search { min-width: 300px; }
	@media (max-width: 900px) { .pt-search-wrap .pt-search { min-width: 0; } }
	.btn-compact { padding: 0.4rem 0.8rem; font-size: 0.8125rem; }
	@media (max-width: 900px) {
		.players-view { padding: 1rem !important; }
		.players-view > .flex-row { flex-wrap: wrap; gap: 0.6rem; }
		.pt-tools { width: 100%; flex-wrap: wrap; }
		.pt-tools > * { flex: 1 1 100%; }
		.pt-search-wrap, .pt-search { width: 100%; }
		.pt-id, .pt-team, .pt-pts { display: none; }
		.pt-sub { display: block; }
		.pt-actions { width: auto; }
	}
</style>
