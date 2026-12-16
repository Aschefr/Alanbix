<script>
	import { serverDate } from '$lib/serverDate';
	import { isDone, isFfaDone, runningTournaments, scoresToEnter } from './regieQueue';
	// Régie, during the LAN: on the left what waits for the organiser (help calls, players stuck at installing,
	// matches waiting for a server, scores to enter grouped by tournament); on the right what is followed
	// (preparation, match servers, a player search opening the player window).
	import { onMount, onDestroy } from 'svelte';
	import { goto } from '$app/navigation';
	import { api } from '$lib/api';
	import { wsMessageStore } from '$lib/ws';
	import { t } from '$lib/i18nStore';
	import Icon from '$lib/components/Icon.svelte';
	import { mediaThumb } from '$lib/config';
	import AdminPreparationBoard from './AdminPreparationBoard.svelte';
	import AdminMatchServers from './AdminMatchServers.svelte';
	import PlayerSheet from './PlayerSheet.svelte';
	import { muteClock, muteEnd, muteLeft, muteTime } from '$lib/chatMute';

	export let tournaments = [];
	export let games = [];
	export let onReload = () => {};
	export let onOpenConversation = (convId) => {};
	export let toast = (msg, type) => {};

	let calls = [];
	let users = [];
	let playerQuery = '';
	let sheetId = null;          // the player whose window is open
	let blocked = [];            // players stuck at installing (from the preparation board)
	let waitingMatches = 0;      // ready matches waiting for a server (from the match servers)
	let scoreDraft = {};
	let savingKey = null;
	let wsUnsub = null;

	async function loadCalls() {
		try { calls = await api.get('/ia/admin-calls?status=pending'); } catch { calls = []; }
	}
	async function loadUsers() {
		try { users = await api.get('/admin/users'); } catch { users = []; }
	}

	onMount(() => {
		loadCalls();
		loadUsers();
		wsUnsub = wsMessageStore.subscribe(msg => {
			if (!msg) return;
			if (msg.type === 'admin_calls_updated') loadCalls();
			if (msg.type === 'users_updated') loadUsers();
		});
	});
	onDestroy(() => { if (wsUnsub) wsUnsub(); });

	async function resolveCall(id) {
		try { await api.put(`/ia/admin-calls/${id}/resolve`, { note: '' }); await loadCalls(); }
		catch (e) { toast(e.message || $t('regie_error_generic'), 'error'); }
	}
	async function dismissCall(id) {
		try { await api.put(`/ia/admin-calls/${id}/dismiss`, {}); await loadCalls(); }
		catch (e) { toast(e.message || $t('regie_error_generic'), 'error'); }
	}


	function nameOf(pid, tourney, users) {
		if (pid < 0) return tourney.config?._team_map?.[String(pid)] || `#${Math.abs(pid)}`;
		return users.find(u => u.id === pid)?.username || `#${pid}`;
	}
	function roundLabel(m, tourney) {
		if (tourney.config?.bracket_type === 'round_robin') return $t('spec_matchday_num', { num: m.id?.r || 1 });
		if (m.id?.s === 2) return $t('tourneys_bracket_lb_round', { n: m.id?.r || 1 });
		return $t('tourneys_round_n', { n: m.id?.r || 1 });
	}

	// Game artwork (the same thumbnail as "My matches" on the dashboard)
	function gameThumb(tr) {
		const g = (games || []).find(x => x.id === tr.game_id);
		return g?.image_url ? mediaThumb(g.image_url, 96) : '';
	}

	$: running = runningTournaments(tournaments);
	$: toScore = scoresToEnter(tournaments);

	// one group per running tournament: where it stands, then its matches waiting for a score
	$: groups = running.map(tr => {
		const playable = tr.bracket.filter(m => (m.p || []).length >= 2 && !m.p.includes(0));
		const doneOf = (m) => m.p.length > 2 ? isFfaDone(m) : isDone(m, tr.config);
		const done = playable.filter(doneOf).length;
		const firstPending = playable.find(m => !doneOf(m));
		return { tr, done, total: playable.length, current: firstPending ? roundLabel(firstPending, tr) : $t('regie_round_finished'), items: toScore.filter(x => x.tr.id === tr.id) };
	});
	// the same count as the tab's badge; the installing and server reminders show without adding to it
	$: todo = calls.length + toScore.length;
	$: existingTeams = Array.from(new Set(users.map(u => u.team_name?.trim()).filter(Boolean))).sort();
	function openByName(name) {
		const u = users.find(x => x.username === name);
		if (u) sheetId = u.id;
	}
	function jump(id) {
		document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
	}

	$: for (const item of toScore) if (!scoreDraft[item.key]) scoreDraft[item.key] = { a: '', b: '' };

	// both scores typed: what "Validate the entered scores" sends in one go (end of a round)
	const filled = (d) => d && d.a !== '' && d.b !== '' && d.a != null && d.b != null && !Number.isNaN(parseInt(d.a, 10)) && !Number.isNaN(parseInt(d.b, 10));
	$: readyItems = toScore.filter(item => !item.ffa && filled(scoreDraft[item.key]));
	let savingAll = false;
	async function submitAllScores() {
		savingAll = true;
		let saved = 0, failed = 0;
		for (const item of readyItems) {
			const d = scoreDraft[item.key];
			try {
				await api.put(`/tournaments/${item.tr.id}/score`, { match_s: item.m.id.s, match_r: item.m.id.r, match_m: item.m.id.m, score: [parseInt(d.a, 10), parseInt(d.b, 10)] });
				delete scoreDraft[item.key];
				saved++;
			} catch (e) {
				failed++;
			}
		}
		scoreDraft = scoreDraft;
		savingAll = false;
		if (saved) toast($t('regie_scores_saved_n', { n: saved }), 'success');
		if (failed) toast($t('regie_scores_failed_n', { n: failed }), 'error');
		await onReload();
	}

	async function submitScore(item) {
		const d = scoreDraft[item.key] || {};
		const a = parseInt(d.a, 10), b = parseInt(d.b, 10);
		if (Number.isNaN(a) || Number.isNaN(b)) return;
		savingKey = item.key;
		try {
			await api.put(`/tournaments/${item.tr.id}/score`, { match_s: item.m.id.s, match_r: item.m.id.r, match_m: item.m.id.m, score: [a, b] });
			delete scoreDraft[item.key];
			scoreDraft = scoreDraft;
			await onReload();
		} catch (e) {
			toast(e.message || $t('regie_error_generic'), 'error');
		} finally {
			savingKey = null;
		}
	}

	$: players = users;
	$: mutedPlayers = players.filter(u => muteEnd(u, $muteClock));
	$: foundPlayers = playerQuery.trim()
		? players.filter(u => `${u.username} ${u.team_name || ''}`.toLowerCase().includes(playerQuery.trim().toLowerCase())).slice(0, 6)
		: mutedPlayers;

	const timeAgo = (iso) => serverDate(iso).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
</script>

<div class="regie">
	<!-- What waits for the organiser, most urgent first. Empty: one line, not a row of empty boxes. -->
	<section class="rg-block glass rg-queue" class:alert={calls.length > 0}>
		<header><h2><Icon name="bell" size={16} /> {$t('regie_queue_title')}</h2>{#if todo}<span class="rg-count" class:alert={calls.length > 0}>{todo}</span>{/if}</header>
		{#if !todo && !groups.length && !blocked.length && !waitingMatches}
			<p class="rg-empty">{$t('regie_queue_empty')}</p>
		{/if}

		{#if calls.length}
			<h3 class="rg-sub">{$t('regie_calls_title')}</h3>
			<ul class="rg-list">
				{#each calls as call (call.id)}
					<li class="rg-item rg-call">
						<div class="rg-item-main">
							<span><strong>{call.username}</strong> <span class="rg-time">{timeAgo(call.created_at)}</span></span>
							<p class="rg-question">{call.question}</p>
						</div>
						<div class="rg-actions">
							{#if call.conversation_id}
								<button class="btn-secondary rg-btn" on:click={() => onOpenConversation(call.conversation_id)}>{$t('regie_view')}</button>
							{:else if call.user_id}
								<button class="btn-secondary rg-btn" on:click={() => goto(`/dashboard/players?chat=${call.user_id}`)}>{$t('regie_message_player')}</button>
							{/if}
							<button class="btn-primary rg-btn" on:click={() => resolveCall(call.id)}>{$t('ai_call_admin_resolve_btn')}</button>
							<button class="btn-secondary rg-btn" on:click={() => dismissCall(call.id)}>{$t('ai_call_admin_dismiss_btn')}</button>
						</div>
					</li>
				{/each}
			</ul>
		{/if}

		{#if blocked.length || waitingMatches}
			<ul class="rg-list">
				{#if blocked.length}
					<li class="rg-item rg-flag">
						<span class="rg-flag-ic danger"><Icon name="alert-triangle" size={16} /></span>
						<span class="rg-item-main">{$t('regie_queue_blocked', { n: blocked.length, names: blocked.join(', ') })}</span>
						<button class="btn-secondary rg-btn" on:click={() => jump('rg-prep')}>{$t('regie_view')}</button>
					</li>
				{/if}
				{#if waitingMatches}
					<li class="rg-item rg-flag">
						<span class="rg-flag-ic"><Icon name="server" size={16} /></span>
						<span class="rg-item-main">{$t('regie_queue_waiting', { n: waitingMatches })}</span>
						<button class="btn-secondary rg-btn" on:click={() => jump('rg-servers')}>{$t('regie_view')}</button>
					</li>
				{/if}
			</ul>
		{/if}

		{#if groups.length}
			<h3 class="rg-sub">{$t('regie_scores_title')}</h3>
			{#each groups as g (g.tr.id)}
				<div class="rg-group">
					<div class="rg-group-head">
						{#if gameThumb(g.tr)}
							<span class="rg-thumb" style={`background-image: url(${gameThumb(g.tr)})`} aria-hidden="true"></span>
						{:else}
							<span class="rg-thumb empty" aria-hidden="true"><Icon name="trophy" size={15} /></span>
						{/if}
						<div class="rg-group-title">
							<strong>{g.tr.name}</strong>
							<span class="rg-meta">{g.current} · {$t('regie_matches_played', { done: g.done, total: g.total })}</span>
						</div>
					</div>
					<div class="rg-bar"><span style="width: {g.total ? (g.done / g.total) * 100 : 0}%"></span></div>
					{#if g.items.length === 0}
						<p class="rg-empty rg-group-empty">{$t('regie_group_nothing')}</p>
					{:else}
						<ul class="rg-list">
							{#each g.items as item (item.key)}
								<li class="rg-item rg-score-item">
									<div class="rg-item-main">
										{#if item.ffa}
											<span class="rg-versus">{$t('regie_ffa_players', { n: item.m.p.length })}</span>
										{:else}
											<span class="rg-versus">{nameOf(item.m.p[0], item.tr, users)} <span class="rg-vs">vs</span> {nameOf(item.m.p[1], item.tr, users)}</span>
										{/if}
									</div>
									{#if item.ffa}
										<div class="rg-score">
											<button class="btn-primary rg-btn" type="button" on:click={() => goto(`/dashboard/tournaments?select=${item.tr.id}`)}>{$t('regie_ffa_enter')}</button>
										</div>
									{:else}
										<form class="rg-score" on:submit|preventDefault={() => submitScore(item)}>
											<input type="number" min="0" inputmode="numeric" bind:value={scoreDraft[item.key].a} aria-label={nameOf(item.m.p[0], item.tr, users)} />
											<span>–</span>
											<input type="number" min="0" inputmode="numeric" bind:value={scoreDraft[item.key].b} aria-label={nameOf(item.m.p[1], item.tr, users)} />
											<button class="btn-primary rg-btn" type="submit" disabled={savingKey === item.key || !filled(scoreDraft[item.key])}>{$t('regie_validate')}</button>
											<button class="btn-secondary rg-btn" type="button" title={$t('regie_view_match_tooltip')} on:click={() => goto(`/dashboard/tournaments?select=${item.tr.id}`)}>{$t('regie_view')}</button>
										</form>
									{/if}
								</li>
							{/each}
						</ul>
					{/if}
				</div>
			{/each}
			{#if readyItems.length >= 2}
				<div class="rg-all">
					<button class="btn-primary" type="button" disabled={savingAll} on:click={submitAllScores}><Icon name="check" size={15} /> {$t('regie_validate_all', { n: readyItems.length })}</button>
				</div>
			{/if}
		{/if}
	</section>

	<!-- What is followed during the event: draws only what applies to this LAN -->
	<div class="rg-side">
		<AdminPreparationBoard onOpenPlayer={openByName} onBlocked={(names) => blocked = names} />
		<AdminMatchServers onWaiting={(n) => waitingMatches = n} />

		<section class="rg-block glass">
			<header><h2><Icon name="users" size={16} /> {$t('regie_players_title')}</h2>{#if mutedPlayers.length}<span class="rg-count">{$t('regie_muted_count', { n: mutedPlayers.length })}</span>{/if}</header>
			<input class="rg-search" type="search" bind:value={playerQuery} placeholder={$t('admin_players_search_placeholder')} aria-label={$t('admin_players_search_placeholder')} />
			{#if foundPlayers.length === 0}
				<p class="rg-empty">{playerQuery.trim() ? $t('admin_players_no_match') : $t('regie_no_muted')}</p>
			{:else}
				<ul class="rg-list">
					{#each foundPlayers as u (u.id)}
						<li>
							<button type="button" class="rg-player" on:click={() => sheetId = u.id}>
								<span class="rg-item-main">
									<span><strong>{u.username}</strong>{#if u.team_name} <span class="rg-meta">· {u.team_name}</span>{/if}</span>
									{#if muteEnd(u, $muteClock)}<span class="rg-meta rg-warn">{$t('regie_muted_until', { time: muteTime(muteEnd(u, $muteClock)) })} · {muteLeft(muteEnd(u, $muteClock), $muteClock)}</span>{/if}
								</span>
								<Icon name="chevron-right" size={15} />
							</button>
						</li>
					{/each}
				</ul>
			{/if}
		</section>
	</div>
</div>

{#if sheetId !== null}
	<PlayerSheet playerId={sheetId} players={users} {existingTeams} {toast} onClose={() => sheetId = null} onChanged={loadUsers} />
{/if}

<style>
	.regie { display: grid; grid-template-columns: minmax(0, 3fr) minmax(0, 2fr); gap: 1rem; align-items: start; }
	.rg-side { display: flex; flex-direction: column; gap: 1rem; min-width: 0; }
	.rg-block { padding: 1rem 1.1rem; border-radius: var(--radius-lg); display: flex; flex-direction: column; gap: 0.75rem; min-width: 0; }
	.rg-block.alert { border-color: var(--danger); }
	.rg-block header { display: flex; align-items: center; justify-content: space-between; gap: 0.75rem; }
	.rg-block h2 { font-size: var(--fs-section); display: inline-flex; align-items: center; gap: 0.5rem; margin: 0; }
	.rg-sub { margin: 0.35rem 0 -0.25rem; font-size: 0.8125rem; font-weight: 700; color: var(--text-dim); }
	.rg-count { font-size: 0.78rem; font-weight: 700; color: var(--text-dim); background: var(--surface-sunken); border-radius: var(--radius-sm); padding: 0.1rem 0.55rem; font-variant-numeric: tabular-nums; }
	.rg-count.alert { color: #fff; background: #dc2626; }
	.rg-empty { margin: 0; color: var(--text-dim); font-size: 0.9rem; }
	.rg-list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 0.5rem; }
	.rg-item { display: flex; align-items: center; justify-content: space-between; gap: 0.75rem; flex-wrap: wrap; padding: 0.55rem 0.75rem; border-radius: var(--radius-md); background: var(--surface-sunken); border: 1px solid var(--glass-border); }
	.rg-call { border-color: color-mix(in srgb, var(--danger) 45%, var(--glass-border)); }
	.rg-flag { flex-wrap: nowrap; }
	.rg-flag .rg-item-main { font-size: 0.875rem; font-weight: 600; color: var(--text-main); }
	.rg-flag-ic { display: inline-flex; flex-shrink: 0; color: var(--text-dim); }
	.rg-flag-ic.danger { color: var(--danger); }
	.rg-item-main { min-width: 0; flex: 1 1 200px; display: flex; flex-direction: column; gap: 0.15rem; }
	.rg-time, .rg-meta { color: var(--text-muted); font-size: 0.82rem; }
	.rg-question { margin: 0.2rem 0 0; font-size: 0.9rem; color: var(--text-main); line-height: 1.4; }
	.rg-versus { font-weight: 700; color: var(--text-main); }
	.rg-vs { color: var(--text-dim); font-weight: 500; margin: 0 0.2rem; }
	.rg-actions { display: flex; align-items: center; gap: 0.4rem; flex-wrap: wrap; }
	.rg-btn { padding: 0.35rem 0.8rem; font-size: 0.82rem; white-space: nowrap; }
	.rg-score { display: flex; align-items: center; gap: 0.4rem; }
	.rg-score input { width: 52px; height: 34px; text-align: center; font-weight: 700; padding: 0; }
	.rg-all { display: flex; justify-content: flex-end; padding-top: 0.25rem; }
	.rg-all .btn-primary { display: inline-flex; align-items: center; gap: 0.4rem; }
	/* one running tournament: its header and progress, then its matches */
	.rg-group { display: flex; flex-direction: column; gap: 0.5rem; padding-top: 0.25rem; }
	.rg-group + .rg-group { border-top: 1px solid var(--glass-border); padding-top: 0.75rem; }
	.rg-group-head { display: flex; align-items: center; gap: 0.65rem; min-width: 0; }
	.rg-group-title { display: flex; flex-direction: column; min-width: 0; }
	.rg-group-title strong { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
	.rg-group-empty { font-size: 0.85rem; }
	.rg-thumb { flex: 0 0 auto; width: 48px; height: 34px; border-radius: var(--radius-sm); background: var(--surface-sunken) center / cover no-repeat; border: 1px solid var(--glass-border); display: inline-flex; align-items: center; justify-content: center; color: var(--text-muted); }
	.rg-bar { height: 4px; border-radius: var(--radius-sm); background: var(--surface-sunken); overflow: hidden; }
	.rg-bar span { display: block; height: 100%; background: color-mix(in srgb, var(--text-main) 45%, transparent); border-radius: inherit; }
	.rg-search { width: 100%; padding: 0.45rem 0.7rem; font-size: 0.9rem; }
	.rg-player { all: unset; box-sizing: border-box; width: 100%; display: flex; align-items: center; gap: 0.75rem; padding: 0.55rem 0.75rem; border-radius: var(--radius-md); background: var(--surface-sunken); border: 1px solid var(--glass-border); cursor: pointer; color: var(--text-dim); }
	.rg-player:hover, .rg-player:focus-visible { border-color: var(--accent); color: var(--accent); }
	.rg-player strong { color: var(--text-main); }
	.rg-warn { color: var(--warning); }
	@media (max-width: 1100px) { .regie { grid-template-columns: 1fr; } }
	/* phone: the sections are flat, a line separates the to-do list from what is followed */
	@media (max-width: 900px) { .rg-side { border-top: 1px solid var(--glass-border); padding-top: 1rem; } }
</style>
