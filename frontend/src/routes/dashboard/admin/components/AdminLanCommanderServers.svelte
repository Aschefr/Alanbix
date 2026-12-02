<script>
	// Settings of the LANCommander link, game servers part (backend routers/lancommander_servers.py):
	// whether Alanbix may run LANCommander's servers, and per game what a match's server is told.
	import { onMount, onDestroy } from 'svelte';
	import { get } from 'svelte/store';
	import { api } from '$lib/api';
	import { wsMessageStore } from '$lib/ws';
	import { t } from '$lib/i18nStore';
	import Icon from '$lib/components/Icon.svelte';

	export let toast = (msg, type) => {};

	let board = null; // { enabled, error, account, games }
	let drafts = {};  // game id -> commands being typed
	let saving = null;

	async function load() {
		try {
			board = await api.get('/lancommander/servers');
			for (const game of board.games || []) if (drafts[game.id] === undefined) drafts[game.id] = game.commands;
		} catch { board = null; }
	}
	onMount(load);
	// A game tied or untied just above, or the address changed: the list follows
	const unsub = wsMessageStore.subscribe(msg => {
		if (msg?.type === 'lancommander_updated' || msg?.type === 'config_updated') load();
	});
	onDestroy(unsub);

	$: games = board?.games || [];
	$: forbidden = board?.error?.code === 'lancommander_forbidden';

	async function save(game, data) {
		saving = game.id;
		try {
			const saved = await api.put(`/lancommander/games/${game.id}/servers`, data);
			board.games = games.map(g => g.id === game.id ? { ...g, ...saved } : g);
			// Only what was saved: flipping the switch must not wipe commands still being typed
			if ('commands' in data) {
				drafts[game.id] = saved.commands;
				toast(get(t)('admin_lancommander_saved'), 'success');
			}
		} catch {
			toast(get(t)('admin_error_save'), 'error');
		} finally {
			saving = null;
		}
	}
</script>

{#if board?.enabled}
	<div class="ls-block">
		<h4>{$t('admin_lc_servers_title')}</h4>
		<p class="ls-hint">{$t('admin_lc_servers_hint')}</p>
		{#if forbidden}
			<div class="ls-note warn" role="status">
				<Icon name="key" size={16} />
				<span>{$t('admin_lc_servers_forbidden', { account: board.account })}</span>
			</div>
		{:else if board.error}
			<div class="ls-note warn" role="status"><Icon name="x-circle" size={16} /><span>{$t('lancommander_error_unreachable')}</span></div>
		{:else if games.length === 0}
			<p class="ls-hint">{$t('admin_lc_servers_no_game')}</p>
		{:else}
			<div class="ls-note ok" role="status"><Icon name="check-circle" size={16} /><span>{$t('admin_lc_servers_allowed', { account: board.account })}</span></div>
			<div class="ls-games">
				{#each games as game (game.id)}
					<div class="ls-game">
						<div class="ls-game-head">
							<span class="ls-game-name">{game.name}</span>
							<span class="ls-count" class:none={game.servers.length === 0}>
								{game.servers.length === 0 ? $t('admin_lc_servers_none') : $t('admin_lc_servers_count', { count: game.servers.length, names: game.servers.map(s => s.name).join(', ') })}
							</span>
						</div>
						{#if game.servers.length > 0}
							<button type="button" class="ls-switch" role="switch" aria-checked={game.auto_server} class:active={game.auto_server} disabled={saving === game.id} on:click={() => save(game, { auto_server: !game.auto_server })}>
								<span class="ls-switch-dot"></span>
								<span>{game.auto_server ? $t('admin_lc_servers_auto_on') : $t('admin_lc_servers_auto_off')}</span>
							</button>
							<label class="ls-reader">
								<span>{$t('admin_lc_score_reader')}</span>
								<select value={game.score_reader || ''} disabled={saving === game.id} on:change={(e) => save(game, { score_reader: e.currentTarget.value })}>
									<option value="">{$t('admin_lc_score_reader_none')}</option>
									{#each board.score_readers || [] as reader (reader.id)}
										<option value={reader.id}>{reader.label}</option>
									{/each}
								</select>
								<span class="ls-reader-hint">{$t('admin_lc_score_reader_hint')}</span>
							</label>
							<label class="ls-commands">
								<span>{$t('admin_lc_servers_commands')}</span>
								<textarea rows="3" spellcheck="false" bind:value={drafts[game.id]} placeholder={$t('admin_lc_servers_commands_placeholder')}></textarea>
							</label>
							<div class="ls-actions">
								<span class="ls-vars">{$t('admin_lc_servers_vars')} <code>{'{tournament}'}</code> <code>{'{match}'}</code> <code>{'{players}'}</code> <code>{'{teams}'}</code> <code>{'{team1}'}</code> <code>{'{team2}'}</code> <code>{'{server}'}</code></span>
								<button type="button" class="btn-primary ls-save" disabled={saving === game.id || (drafts[game.id] || '') === game.commands} on:click={() => save(game, { commands: drafts[game.id] || '' })}>
									{$t('admin_lc_servers_save')}
								</button>
							</div>
						{/if}
					</div>
				{/each}
			</div>
		{/if}
	</div>
{/if}

<style>
	.ls-block { display: flex; flex-direction: column; gap: 0.5rem; padding-top: 0.8rem; border-top: 1px solid var(--glass-border); }
	.ls-block h4 { margin: 0; font-family: var(--font-title); font-size: 0.88rem; font-weight: 700; color: var(--text-main); }
	.ls-hint { margin: 0; font-size: 0.76rem; color: var(--text-muted); line-height: 1.45; }
	.ls-note { display: flex; align-items: flex-start; gap: 0.5rem; padding: 0.55rem 0.75rem; border-radius: var(--radius-md); font-size: 0.8rem; line-height: 1.4; }
	.ls-note.warn { background: color-mix(in srgb, var(--warning) 10%, transparent); border: 1px solid color-mix(in srgb, var(--warning) 35%, transparent); color: var(--text-main); }
	.ls-note.ok { background: rgba(16, 185, 129, 0.1); border: 1px solid rgba(16, 185, 129, 0.3); color: var(--success); }
	.ls-games { display: flex; flex-direction: column; gap: 0.6rem; }
	.ls-game { display: flex; flex-direction: column; gap: 0.45rem; padding: 0.65rem 0.75rem; border-radius: var(--radius-md); border: 1px solid var(--glass-border); background: var(--glass-bg); min-width: 0; }
	.ls-game-head { display: flex; align-items: baseline; justify-content: space-between; gap: 0.6rem; flex-wrap: wrap; }
	.ls-game-name { font-size: 0.86rem; font-weight: 700; color: var(--text-main); }
	.ls-count { font-size: 0.76rem; color: var(--text-dim); overflow-wrap: anywhere; }
	.ls-count.none { color: var(--text-muted); }
	.ls-switch { align-self: flex-start; display: inline-flex; align-items: center; gap: 0.45rem; padding: 0.4rem 0.75rem; border-radius: var(--radius-md); border: 1px solid var(--glass-border); background: var(--glass-bg); color: var(--text-dim); font-size: 0.78rem; font-weight: 600; cursor: pointer; text-align: left; }
	.ls-switch:disabled { opacity: 0.5; cursor: default; }
	.ls-switch.active { border-color: var(--success); color: var(--success); }
	.ls-switch-dot { width: 0.55rem; height: 0.55rem; border-radius: 50%; background: currentColor; flex-shrink: 0; }
	.ls-reader { display: flex; flex-direction: column; gap: 0.25rem; font-size: 0.76rem; font-weight: 600; color: var(--text-dim); }
	.ls-reader select { max-width: 22rem; min-width: 0; }
	.ls-reader-hint { font-weight: 400; color: var(--text-muted); line-height: 1.45; }
	.ls-commands { display: flex; flex-direction: column; gap: 0.25rem; font-size: 0.76rem; font-weight: 600; color: var(--text-dim); }
	.ls-commands textarea { width: 100%; min-width: 0; font-family: monospace; font-size: 0.78rem; line-height: 1.45; resize: vertical; }
	.ls-actions { display: flex; align-items: center; justify-content: space-between; gap: 0.6rem; flex-wrap: wrap; }
	.ls-vars { font-size: 0.74rem; color: var(--text-muted); line-height: 1.7; min-width: 0; }
	.ls-vars code { font-size: 0.72rem; padding: 0.1rem 0.3rem; border-radius: 5px; background: var(--hover-tint); color: var(--text-main); }
	.ls-save { flex-shrink: 0; }
</style>
