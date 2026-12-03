<script>
	// Régie, only when the LAN is linked to a LANCommander server: every player with a game to install,
	// those who need an organiser first (backend GET /lancommander/overview). Draws nothing otherwise.
	import { onMount, onDestroy } from 'svelte';
	import { api } from '$lib/api';
	import { wsMessageStore } from '$lib/ws';
	import { t } from '$lib/i18nStore';
	import Icon from '$lib/components/Icon.svelte';

	export let onOpenPlayer = (username) => {};
	// the players stuck at installing, repeated in the control room's "to do" list
	export let onBlocked = (names) => {};

	let board = null; // { enabled, players, counts }
	let showReady = false;
	let reloadTimer = null;

	async function load() {
		try { board = await api.get('/lancommander/overview'); } catch { board = null; }
	}
	// Several players moving at once (a whole table installing) ask for one reload, not one each
	function loadSoon() {
		clearTimeout(reloadTimer);
		reloadTimer = setTimeout(load, 400);
	}

	onMount(load);
	const unsub = wsMessageStore.subscribe(msg => {
		if (msg?.type === 'lancommander_updated' || msg?.type === 'config_updated' || msg?.type === 'users_updated' || msg?.type?.startsWith('tournament')) loadSoon();
	});
	onDestroy(() => { unsub(); clearTimeout(reloadTimer); });

	const STATES = ['blocked', 'running', 'todo', 'ready'];
	const ICON = { blocked: 'alert-triangle', running: 'hourglass', todo: 'download', ready: 'check-circle' };

	$: players = board?.players || [];
	$: counts = board?.counts || {};
	$: shown = showReady ? players : players.filter(p => p.state !== 'ready');
	$: onBlocked(board?.enabled ? players.filter(p => p.state === 'blocked').map(p => p.username) : []);

	// One line saying why the player is where they are
	function detail(p, $t) {
		if (p.state === 'blocked') {
			const parts = [];
			if (p.failed_steps.length) parts.push($t('prep_board_failed_steps', { steps: p.failed_steps.map(s => $t(`prep_pilote_step_${s}`)).join(', ') }));
			if (p.failed_games.length) parts.push($t('prep_board_failed_games', { games: p.failed_games.join(', ') }));
			const reason = p.failed_steps.map(s => p.steps?.[s]?.detail).filter(Boolean)[0];
			return parts.join(' · ') + (reason ? ` (${reason})` : '');
		}
		if (p.state === 'running') {
			const step = ['games', 'launcher', 'network'].find(s => p.steps?.[s]?.state === 'running');
			return step ? $t('prep_board_step_state', { step: $t(`prep_pilote_step_${step}`), state: p.steps[step].detail || $t('prep_pilote_state_running') }) : $t('prep_pilote_state_running');
		}
		if (p.state === 'todo') return p.account ? $t('prep_board_todo_started', { done: p.installed, total: p.total }) : $t('prep_board_todo_never');
		return $t('prep_board_ready', { total: p.total });
	}
</script>

{#if board?.enabled}
	<section id="rg-prep" class="pb glass" class:alert={counts.blocked > 0}>
		<header>
			<h2><Icon name="gamepad" size={16} /> {$t('prep_board_title')}</h2>
			<div class="pb-counts">
				{#each STATES as state}
					{#if counts[state] > 0}
						<span class="pb-count state-{state}" title={$t(`prep_board_state_${state}`)}>
							<Icon name={ICON[state]} size={13} /> {counts[state]}<span class="pb-count-label"> {$t(`prep_board_state_${state}`)}</span>
						</span>
					{/if}
				{/each}
			</div>
		</header>
		{#if players.length === 0}
			<p class="pb-empty">{$t('prep_board_empty')}</p>
		{:else}
			{#if shown.length === 0}
				<p class="pb-empty">{$t('prep_board_all_ready')}</p>
			{:else}
				<ul class="pb-list">
					{#each shown as p (p.user_id)}
						<li class="pb-item state-{p.state}">
							<span class="pb-icon"><Icon name={ICON[p.state]} size={16} /></span>
							<div class="pb-main">
								<span class="pb-name">
									<button type="button" class="pb-player" on:click={() => onOpenPlayer(p.username)}>{p.username}</button>
									{#if p.team_name}<span class="pb-meta">· {p.team_name}</span>{/if}
								</span>
								<span class="pb-detail">{detail(p, $t)}</span>
							</div>
							<span class="pb-progress">{p.installed}/{p.total}</span>
							{#if p.seat_id}
								<a class="pb-seat" href="/dashboard/map?highlight={p.seat_id}" title={$t('players_tooltip_seat')} aria-label={$t('players_tooltip_seat')}>
									<Icon name="pin" size={15} />
								</a>
							{/if}
						</li>
					{/each}
				</ul>
			{/if}
			{#if counts.ready > 0}
				<button type="button" class="pb-toggle" on:click={() => showReady = !showReady}>
					{showReady ? $t('prep_board_hide_ready') : $t('prep_board_show_ready', { count: counts.ready })}
				</button>
			{/if}
		{/if}
	</section>
{/if}

<style>
	.pb { padding: 1rem 1.1rem; border-radius: var(--radius-lg); display: flex; flex-direction: column; gap: 0.75rem; min-width: 0; }
	.pb.alert { border-color: var(--danger); }
	.pb header { display: flex; align-items: center; justify-content: space-between; gap: 0.75rem; flex-wrap: wrap; }
	.pb h2 { font-size: var(--fs-section); display: inline-flex; align-items: center; gap: 0.5rem; margin: 0; }
	.pb-counts { display: flex; flex-wrap: wrap; gap: 0.35rem; }
	.pb-count { display: inline-flex; align-items: center; gap: 0.25rem; font-size: 0.78rem; font-weight: 700; border-radius: var(--radius-sm); padding: 0.1rem 0.55rem; color: var(--text-dim); background: var(--hover-tint); }
	.pb-count-label { font-weight: 600; }
	.pb-count.state-blocked { color: #fff; background: #dc2626; }
	.pb-count.state-running { color: var(--accent); background: var(--accent-soft); }
	.pb-count.state-ready { color: var(--success); background: rgba(16, 185, 129, 0.12); }
	.pb-empty { margin: 0; color: var(--text-dim); font-size: 0.9rem; }
	.pb-list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 0.5rem; max-height: 420px; overflow-y: auto; }
	.pb-item { display: flex; align-items: center; gap: 0.65rem; padding: 0.55rem 0.75rem; border-radius: var(--radius-md); border: 1px solid var(--glass-border); background: var(--glass-bg); min-width: 0; }
	.pb-item.state-blocked { border-color: rgba(239, 68, 68, 0.45); }
	.pb-icon { display: flex; flex-shrink: 0; color: var(--text-dim); }
	.pb-item.state-blocked .pb-icon { color: var(--danger); }
	.pb-item.state-running .pb-icon { color: var(--accent); }
	.pb-item.state-ready .pb-icon { color: var(--success); }
	.pb-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 0.1rem; }
	/* the team goes under the name when both do not fit: the pseudo is never cut to its first letter */
	.pb-name { display: flex; flex-wrap: wrap; align-items: baseline; column-gap: 0.35rem; min-width: 0; }
	.pb-player { padding: 0; border: 0; background: none; color: var(--text-main); font-weight: 700; font-size: 0.92rem; cursor: pointer; text-align: left; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; max-width: 100%; }
	.pb-player:hover { color: var(--accent); text-decoration: underline; }
	.pb-meta { color: var(--text-muted); font-size: 0.82rem; white-space: nowrap; }
	.pb-detail { color: var(--text-muted); font-size: 0.82rem; line-height: 1.35; overflow-wrap: anywhere; }
	.pb-item.state-blocked .pb-detail { color: var(--danger); }
	.pb-progress { flex-shrink: 0; font-size: 0.8rem; font-weight: 700; color: var(--text-dim); font-variant-numeric: tabular-nums; }
	.pb-seat { display: inline-flex; align-items: center; justify-content: center; width: 1.9rem; height: 1.9rem; border-radius: 6px; border: 1px solid var(--glass-border); color: var(--text-dim); flex-shrink: 0; }
	.pb-seat:hover { color: var(--accent); border-color: var(--accent); }
	.pb-toggle { align-self: flex-start; padding: 0; border: 0; background: none; color: var(--text-dim); font-size: 0.82rem; cursor: pointer; text-decoration: underline; }
	@media (max-width: 480px) { .pb-count-label { display: none; } }
</style>
