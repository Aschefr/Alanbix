<script>
	// Régie: which LANCommander server runs which match, and the ready matches that wait for one (backend
	// GET /lancommander/servers). A match can also be given an address typed by hand. Draws nothing while no
	// linked game has a server nor a ready match.
	import { onMount, onDestroy } from 'svelte';
	import { get } from 'svelte/store';
	import { api } from '$lib/api';
	import { wsMessageStore } from '$lib/ws';
	import { t } from '$lib/i18nStore';
	import Icon from '$lib/components/Icon.svelte';
	import AdminMatchWaitingRow from './AdminMatchWaitingRow.svelte';
	import MatchScoreProposal from '$lib/components/MatchScoreProposal.svelte';

	// how many ready matches wait for a server, repeated in the control room's "to do" list
	export let onWaiting = (count) => {};
	let board = null; // { enabled, error, games, waiting }
	let busy = '';    // what is being asked: a server id, or "w-<tournament>-<s>-<r>-<m>"
	let confirmStop = null; // match server id whose stop waits for a second click
	let problem = '';
	let reloadTimer = null;
	let lastAddress = {}; // game id -> the last address typed for it, offered again
	// What changes the servers or the matches waiting for one: a score, a free-for-all round, a knockout phase
	const RELOAD_ON = ['lancommander_servers_updated', 'lancommander_updated', 'config_updated', 'score_updated', 'ffa_advanced', 'ffa_rolled_back', 'knockout_started'];

	async function load() {
		try { board = await api.get('/lancommander/servers'); } catch { board = null; }
	}
	function loadSoon() {
		clearTimeout(reloadTimer);
		reloadTimer = setTimeout(load, 400);
	}
	onMount(load);
	const unsub = wsMessageStore.subscribe(msg => {
		if (RELOAD_ON.includes(msg?.type) || msg?.type?.startsWith('tournament')) loadSoon();
	});
	onDestroy(() => { unsub(); clearTimeout(reloadTimer); });

	$: games = (board?.games || []).filter(g => g.servers.length > 0);
	$: waiting = (board?.waiting || []).filter(w => w.has_servers);
	// Ready matches of linked games LANCommander has no server for: only an address can be given
	$: waitingOther = (board?.waiting || []).filter(w => !w.has_servers);
	// Matches whose server LANCommander no longer lists, or all of them while it does not answer
	$: others = board?.others || [];
	$: onWaiting(board?.enabled ? waiting.length + waitingOther.length : 0);
	$: servers = games.flatMap(g => g.servers.map(s => ({ ...s, game: g.name })));
	$: inUse = servers.filter(s => s.match).length + others.length;
	$: free = (gameId) => (board?.games || []).find(g => g.id === gameId)?.servers.filter(s => !s.match && s.state === 'stopped').length || 0;

	function failure(err) {
		const key = `lancommander_error_${(err?.code || '').replace('lancommander_', '')}`;
		const text = get(t)(key);
		return text !== key ? text : get(t)('regie_error_generic');
	}

	async function act(key, call) {
		busy = key;
		problem = '';
		confirmStop = null;
		try { await call(); } catch (err) { problem = failure(err); }
		busy = '';
		await load();
	}
	const keyOf = (w) => `w-${w.tournament_id}-${w.s}-${w.r}-${w.m}`;
	const give = (w) => act(keyOf(w), () => api.post('/lancommander/match-servers', { tournament_id: w.tournament_id, s: w.s, r: w.r, m: w.m }));
	const giveAddress = (w, address) => act(keyOf(w), async () => {
		await api.post('/lancommander/match-servers', { tournament_id: w.tournament_id, s: w.s, r: w.r, m: w.m, address });
		lastAddress = { ...lastAddress, [w.game_id]: address };
	});
	const stop = (s) => act(s.id, () => api.delete(`/lancommander/match-servers/${s.match.id}`));
	const stopOther = (o) => act(`o-${o.id}`, () => api.delete(`/lancommander/match-servers/${o.id}`));
	const resend = (s) => act(s.id, () => api.post(`/lancommander/match-servers/${s.match.id}/commands`, {}));

	// What a server is doing, in one word
	function stateOf(s) {
		if (s.match) return s.match.status; // starting, running, failed
		return s.state === 'stopped' ? 'free' : 'manual'; // started by someone in LANCommander: left alone
	}
	// Alanbix's own words for a failure: the state already says it; anything else is LANCommander's message
	const OWN_WORDS = ['stopped', 'not running', 'error', 'interrupted', 'stop failed'];
	const ICON = { running: 'play', starting: 'hourglass', failed: 'alert-triangle', free: 'check-circle', manual: 'lock' };
</script>

{#if board?.enabled && (servers.length > 0 || others.length > 0 || waitingOther.length > 0 || problem)}
	<section id="rg-servers" class="ms glass">
		<header>
			<h2><Icon name="server" size={16} /> {$t('match_servers_title')}</h2>
			{#if servers.length + others.length > 0}
				<span class="ms-count">{$t('match_servers_in_use', { used: inUse, total: servers.length + others.length })}</span>
			{/if}
		</header>
		{#if problem || board.error}
			<p class="ms-problem" role="status"><Icon name="x-circle" size={15} /> {problem || failure(board.error)}</p>
		{/if}
		<ul class="ms-list">
			{#each servers as s (s.id)}
				{@const state = stateOf(s)}
				<li class="ms-item state-{state}">
					<span class="ms-icon"><Icon name={ICON[state]} size={16} /></span>
					<div class="ms-main">
						<span class="ms-name">{s.name} <span class="ms-meta">· {s.game} · {s.port ? `${s.host}:${s.port}` : s.host}</span></span>
						<span class="ms-detail">
							{#if s.match}
								{s.match.tournament} · {s.match.label}
								{#if s.match.status === 'starting'} · {$t('match_servers_state_starting')}{/if}
								{#if s.match.status === 'failed'} · {$t('match_servers_state_failed')}{/if}
								{#if s.match.detail && !OWN_WORDS.includes(s.match.detail)}<span class="ms-warn"> ({s.match.status === 'running' ? $t('match_servers_commands_missed') : s.match.detail})</span>{/if}
							{:else}
								{$t(`match_servers_state_${state}`)}
							{/if}
						</span>
						{#if s.match?.proposal}<MatchScoreProposal server={s.match} organiser />{/if}
					</div>
					{#if s.match}
						<div class="ms-actions">
							{#if confirmStop === s.match.id}
								<button type="button" class="btn-danger-sm" disabled={busy === s.id} on:click={() => stop(s)}>{$t('match_servers_stop_confirm')}</button>
								<button type="button" class="btn-secondary ms-btn" on:click={() => confirmStop = null}>{$t('common_cancel')}</button>
							{:else}
								{#if s.match.status !== 'starting'}
									<button type="button" class="ms-icon-btn" disabled={busy === s.id} on:click={() => resend(s)} title={$t('match_servers_resend')} aria-label={$t('match_servers_resend')}>
										<Icon name="refresh" size={15} />
									</button>
								{/if}
								<button type="button" class="ms-icon-btn" disabled={busy === s.id} on:click={() => confirmStop = s.match.id} title={$t('match_servers_stop')} aria-label={$t('match_servers_stop')}>
									<Icon name="stop" size={15} />
								</button>
							{/if}
						</div>
					{/if}
				</li>
			{/each}
			{#each others as o (o.id)}
				<li class="ms-item state-{o.status}">
					<span class="ms-icon"><Icon name={ICON[o.status] || 'alert-triangle'} size={16} /></span>
					<div class="ms-main">
						<span class="ms-name">{o.manual ? $t('match_servers_manual') : o.name} <span class="ms-meta">· {o.port ? `${o.host}:${o.port}` : o.host}</span></span>
						<span class="ms-detail">{o.tournament} · {o.label}</span>
					</div>
					<div class="ms-actions">
						{#if confirmStop === o.id}
							<button type="button" class="btn-danger-sm" disabled={busy === `o-${o.id}`} on:click={() => stopOther(o)}>{$t(o.manual ? 'match_servers_remove_confirm' : 'match_servers_stop_confirm')}</button>
							<button type="button" class="btn-secondary ms-btn" on:click={() => confirmStop = null}>{$t('common_cancel')}</button>
						{:else}
							<button type="button" class="ms-icon-btn" disabled={busy === `o-${o.id}`} on:click={() => confirmStop = o.id} title={$t(o.manual ? 'match_servers_remove' : 'match_servers_stop')} aria-label={$t(o.manual ? 'match_servers_remove' : 'match_servers_stop')}>
								<Icon name={o.manual ? 'x' : 'stop'} size={15} />
							</button>
						{/if}
					</div>
				</li>
			{/each}
		</ul>
		{#if waiting.length > 0}
			<h3 class="ms-sub">{$t('match_servers_waiting', { count: waiting.length })}</h3>
			<ul class="ms-list">
				{#each waiting as w (keyOf(w))}
					<AdminMatchWaitingRow match={w} busy={busy === keyOf(w)} canLaunch free={free(w.game_id)} suggested={lastAddress[w.game_id] || ''}
						on:give={() => give(w)} on:address={(e) => giveAddress(w, e.detail)} />
				{/each}
			</ul>
		{/if}
		{#if waitingOther.length > 0}
			<details class="ms-other">
				<summary>{$t('match_servers_waiting_other', { count: waitingOther.length })}</summary>
				<p class="ms-hint">{$t('match_servers_waiting_other_hint')}</p>
				<ul class="ms-list">
					{#each waitingOther as w (keyOf(w))}
						<AdminMatchWaitingRow match={w} busy={busy === keyOf(w)} suggested={lastAddress[w.game_id] || ''}
							on:address={(e) => giveAddress(w, e.detail)} />
					{/each}
				</ul>
			</details>
		{/if}
	</section>
{/if}

<style>
	.ms { padding: 1rem 1.1rem; border-radius: var(--radius-lg); display: flex; flex-direction: column; gap: 0.75rem; min-width: 0; }
	.ms header { display: flex; align-items: center; justify-content: space-between; gap: 0.75rem; flex-wrap: wrap; }
	.ms h2 { font-size: var(--fs-section); display: inline-flex; align-items: center; gap: 0.5rem; margin: 0; }
	.ms-count { font-size: 0.78rem; font-weight: 700; color: var(--text-dim); background: var(--hover-tint); border-radius: var(--radius-sm); padding: 0.1rem 0.55rem; }
	.ms-sub { margin: 0.2rem 0 0; font-size: 0.82rem; font-weight: 700; color: var(--text-dim); }
	.ms-other summary { cursor: pointer; font-size: 0.82rem; font-weight: 700; color: var(--text-dim); }
	.ms-other[open] summary { margin-bottom: 0.4rem; }
	.ms-hint { margin: 0 0 0.5rem; font-size: 0.78rem; color: var(--text-muted); line-height: 1.45; }
	.ms-problem { margin: 0; display: flex; align-items: center; gap: 0.4rem; font-size: 0.82rem; color: var(--danger); }
	.ms-list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 0.5rem; max-height: 420px; overflow-y: auto; }
	.ms-item { display: flex; align-items: center; gap: 0.65rem; padding: 0.55rem 0.75rem; border-radius: var(--radius-md); border: 1px solid var(--glass-border); background: var(--glass-bg); min-width: 0; flex-wrap: wrap; }
	.ms-item.state-failed { border-color: rgba(239, 68, 68, 0.45); }
	.ms-item.state-running { border-color: var(--accent); }
	.ms-icon { display: flex; flex-shrink: 0; color: var(--text-dim); }
	.ms-item.state-running .ms-icon, .ms-item.state-starting .ms-icon { color: var(--accent); }
	.ms-item.state-failed .ms-icon { color: var(--danger); }
	.ms-item.state-free .ms-icon { color: var(--success); }
	.ms-main { flex: 1; min-width: 8rem; display: flex; flex-direction: column; gap: 0.1rem; }
	.ms-name { font-weight: 700; font-size: 0.92rem; color: var(--text-main); overflow-wrap: anywhere; }
	.ms-meta { font-weight: 500; font-size: 0.8rem; color: var(--text-muted); }
	.ms-detail { color: var(--text-muted); font-size: 0.82rem; line-height: 1.35; overflow-wrap: anywhere; }
	.ms-item.state-running .ms-detail { color: var(--text-main); }
	.ms-warn { color: var(--danger); }
	.ms-actions { display: flex; align-items: center; gap: 0.35rem; flex-shrink: 0; }
	.ms-btn { display: inline-flex; align-items: center; gap: 0.3rem; padding: 0.4rem 0.75rem; border-radius: var(--radius-md); font-size: 0.8rem; font-weight: 700; flex-shrink: 0; white-space: nowrap; }
	.ms-icon-btn { display: inline-flex; align-items: center; justify-content: center; width: 1.9rem; height: 1.9rem; border-radius: 6px; border: 1px solid var(--glass-border); background: var(--glass-bg); color: var(--text-dim); cursor: pointer; flex-shrink: 0; }
	.ms-icon-btn:hover:not(:disabled) { color: var(--accent); border-color: var(--accent); }
	.ms-icon-btn:disabled, .ms-btn:disabled { opacity: 0.5; cursor: default; }
</style>
