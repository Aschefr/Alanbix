<script>
	// "My games": every game of the LAN that LANCommander hands out, as a table (cards on a phone).
	// The games of the player's tournaments first, then the others. A button never acts from the web page:
	// it unfolds, under its row, what the player can do (Alanbix Pilote, or the game launcher). When the player's
	// Alanbix Pilote declared its alanbix-pilote:// links, the help starts with a button that opens it on that
	// action; Alanbix Pilote then asks the player before doing anything.
	// Source and Share: where the player's copy came from (a PC of the LAN or the server) and how many players
	// took it from theirs, as Alanbix Pilote's relay reports it (backend app/lancommander_share.py).
	import { t } from '$lib/i18nStore';
	import Icon from '$lib/components/Icon.svelte';
	import { formatSize } from './size.js';

	let { games = [], otherGames = [], sizes = {}, share = {}, onComputer = true, piloteLink = false, onPilote = () => {} } = $props();
	let copies = $derived(share.copies || {});
	let holders = $derived(share.holders || {});

	let filter = $state('all');
	let open = $state(null); // game_id whose help shows

	// The player's tournament games, then the other games of the LAN, then the games installed another way.
	// 'todo': a game of their tournaments still to install, or failed.
	let rows = $derived([
		...games.filter(g => g.status !== 'unlinked').map(g => ({ ...g, mine: true, todo: g.status === 'missing' || g.status === 'failed' || g.status === 'removed' })),
		...otherGames.map(g => ({ ...g, mine: false, tournaments: [], todo: false })),
		...games.filter(g => g.status === 'unlinked').map(g => ({ ...g, mine: true, todo: false })),
	]);
	let shown = $derived(rows.filter(r => filter === 'all' || (filter === 'mine' ? r.mine : r.todo)));
	let counts = $derived({ all: rows.length, mine: rows.filter(r => r.mine).length, todo: rows.filter(r => r.todo).length });
	let leftToDownload = $derived(rows
		.filter(r => r.mine && r.todo && sizes[r.lancommander_id])
		.reduce((sum, r) => sum + sizes[r.lancommander_id].download, 0));

	const STATE_ICON = { installed: 'check-circle', failed: 'alert-triangle', missing: 'download', removed: 'download', unlinked: 'info' };

	function size(bytes) { return formatSize(bytes, $t); }

	// Where the copy on this PC came from; for a game not there yet, how many PCs of the LAN can give it
	function source(row, copy) {
		if (row.status === 'installed' && copy?.via === 'lan') return { lan: true, text: $t('games_source_pc', { name: copy.source || '?' }) };
		if (row.status === 'installed' && copy?.via === 'server') return { lan: false, text: $t('games_source_server') };
		if (row.status !== 'installed' && row.status !== 'unlinked' && holders[row.lancommander_id] > 0) {
			return { lan: true, text: $t('games_source_holders', { count: holders[row.lancommander_id] }) };
		}
		return null;
	}

	// What this PC does with its copy: shared (with how many players), or dropped and why
	function shared(copy) {
		if (!copy) return null;
		if (copy.shared) return { on: true, text: copy.uploads > 0 ? $t('games_share_sent', { count: copy.uploads }) : $t('games_share_on') };
		if (copy.dropped) return { on: false, text: $t(copy.dropped === 'space' ? 'games_share_dropped_space' : 'games_share_dropped') };
		return null;
	}

	// What the row's button offers, if anything
	function action(row) {
		if (row.status === 'unlinked') return null;
		if (row.status === 'installed') return 'uninstall';
		if (row.status === 'failed') return 'retry';
		return 'install';
	}

	// Install a tournament game: the strong button. Uninstall: quiet, in red.
	const BUTTON = { uninstall: 'btn-secondary btn-danger-text', mine: 'btn-primary', other: 'btn-secondary' };
	function buttonClass(kind, row) { return BUTTON[kind === 'uninstall' ? 'uninstall' : row.mine ? 'mine' : 'other']; }

	function toggle(id) { open = open === id ? null : id; }

	// The only two links Alanbix Pilote accepts
	function piloteHref(kind, row) { return kind === 'uninstall' ? 'alanbix-pilote://free-space' : `alanbix-pilote://install/${row.lancommander_id}`; }
</script>

<div class="games-toolbar">
	<div class="games-tabs" role="tablist">
		{#each ['all', 'mine', 'todo'] as key}
			<button type="button" role="tab" class="games-tab" class:on={filter === key} aria-selected={filter === key} onclick={() => (filter = key)}>
				{$t(`games_filter_${key}`)}<span class="games-tab-n">{counts[key]}</span>
			</button>
		{/each}
	</div>
	{#if leftToDownload > 0}
		<span class="games-total">{$t('games_total_left', { size: size(leftToDownload) })}</span>
	{/if}
</div>

{#if shown.length === 0}
	<p class="games-empty">{$t(filter === 'todo' ? 'games_empty_todo' : 'prep_step_games_none')}</p>
{:else}
	<div class="games-wrap">
		<table class="games-table">
			<thead>
				<tr>
					<th>{$t('games_col_game')}</th>
					<th>{$t('games_col_tournament')}</th>
					<th>{$t('games_col_state')}</th>
					<th class="num">{$t('games_col_download')}</th>
					<th class="num">{$t('games_col_installed')}</th>
					<th>{$t('games_col_source')}</th>
					<th>{$t('games_col_share')}</th>
					<th><span class="sr-only">{$t('games_col_actions')}</span></th>
				</tr>
			</thead>
			<tbody>
				{#each shown as row (row.game_id)}
					{@const kind = action(row)}
					{@const known = sizes[row.lancommander_id]}
					{@const copy = copies[row.lancommander_id]}
					{@const from = source(row, copy)}
					{@const sharing = shared(copy)}
					<tr class="game-row" class:todo={row.todo} class:failed={row.status === 'failed'}>
						<td class="c-name"><span class="game-name">{row.name}</span></td>
						<td class="c-tour" data-l={$t('games_card_label', { label: $t('games_col_tournament') })}>
							{#if row.mine}
								<span class="tour-names">{row.tournaments.join(' · ')}</span>
							{:else if row.finished_tournaments?.length}
								<span class="tour-names dim">{$t('games_tournament_finished', { names: row.finished_tournaments.join(' · ') })}</span>
							{:else}
								<span class="dim">{$t('games_tournament_none')}</span>
							{/if}
						</td>
						<td class="c-state">
							<span class="state state-{row.status}"><Icon name={STATE_ICON[row.status] || 'info'} size={14} /> {$t(`prep_status_${row.status}`)}</span>
						</td>
						<td class="num c-dl" data-l={$t('games_card_label', { label: $t('games_col_download') })}>{row.status === 'unlinked' ? '—' : size(known?.download)}</td>
						<td class="num c-inst" data-l={$t('games_card_label', { label: $t('games_col_installed') })}>{row.status === 'unlinked' ? '—' : size(known?.installed)}</td>
						<td class="c-src" class:empty={!from} data-l={$t('games_card_label', { label: $t('games_col_source') })}>
							{#if from}<span class:lan={from.lan}>{from.text}</span>{:else}<span class="dim">—</span>{/if}
						</td>
						<td class="c-share" class:empty={!sharing} data-l={$t('games_card_label', { label: $t('games_col_share') })}>
							{#if sharing}<span class:on={sharing.on} class:dim={!sharing.on}>{sharing.text}</span>{:else}<span class="dim">—</span>{/if}
						</td>
						<td class="c-act">
							{#if row.status === 'installed' && onComputer}
								<a class="btn-secondary btn-icon" href={`lancommander://game/${row.lancommander_id}`} title={$t('prep_open_launcher')} aria-label={$t('prep_open_launcher')}>
									<Icon name="play" size={14} />
								</a>
							{/if}
							{#if kind}
								<button type="button" class={buttonClass(kind, row)}
									aria-expanded={open === row.game_id} onclick={() => toggle(row.game_id)}>
									{$t(`games_btn_${kind}`)}
								</button>
							{/if}
						</td>
					</tr>
					{#if open === row.game_id && kind}
						<tr class="game-help">
							<td colspan="8">
								<div class="help-box">
									<h3>{$t(`games_help_${kind}_title`, { name: row.name })}</h3>
									{#if piloteLink && onComputer}
										<div class="help-direct">
											<a class="btn-primary" href={piloteHref(kind, row)}>
												<Icon name={kind === 'uninstall' ? 'trash' : 'download'} size={14} /> {$t(kind === 'uninstall' ? 'games_pilote_free' : 'games_pilote_install')}
											</a>
											<span class="help-note">{$t('games_pilote_asks')}</span>
										</div>
									{/if}
									{#if kind === 'uninstall'}<p>{$t('games_help_uninstall_lead')}</p>{/if}
									<ol>
										{#if kind === 'uninstall'}
											<li>{$t('games_help_uninstall_pilote')}</li>
											<li>{$t('games_help_uninstall_launcher')}</li>
										{:else}
											{#if row.mine}<li>{$t('games_help_install_pilote')}</li>{/if}
											<li>{$t('games_help_install_launcher')}</li>
										{/if}
									</ol>
									{#if kind === 'uninstall' && row.mine}<p class="help-note">{$t('games_help_uninstall_tournament')}</p>{/if}
									{#if kind === 'retry'}<p class="help-note">{$t('games_help_retry_note')}</p>{/if}
									<div class="help-actions">
										{#if onComputer}
											<a class="btn-secondary" href={`lancommander://game/${row.lancommander_id}`}><Icon name="play" size={14} /> {$t('games_open_launcher')}</a>
											<button type="button" class="btn-secondary" onclick={onPilote}><Icon name="download" size={14} /> {$t('games_get_pilote')}</button>
										{:else}
											<p class="help-note">{$t('games_on_computer')}</p>
										{/if}
									</div>
								</div>
							</td>
						</tr>
					{/if}
				{/each}
			</tbody>
		</table>
	</div>
{/if}

<style>
	.games-toolbar { display: flex; align-items: center; justify-content: space-between; gap: 0.6rem; flex-wrap: wrap; }
	.games-tabs { display: inline-flex; gap: 2px; padding: 3px; border-radius: var(--radius-md); background: var(--surface-sunken); border: 1px solid var(--glass-border); }
	.games-tab { border: 0; background: transparent; color: var(--text-muted); font: inherit; font-size: 0.8rem; font-weight: 600; padding: 0.3rem 0.7rem; border-radius: var(--radius-md); cursor: pointer; }
	.games-tab.on { background: var(--accent-soft); color: var(--accent); }
	.games-tab-n { margin-left: 0.35rem; font-variant-numeric: tabular-nums; }
	.games-total { font-size: 0.8rem; color: var(--text-muted); }
	.games-empty { margin: 0; font-size: 0.8rem; color: var(--text-muted); }

	.games-wrap { border: 1px solid var(--glass-border); border-radius: var(--radius-md); overflow: hidden; }
	.games-table { width: 100%; border-collapse: collapse; }
	.games-table th { text-align: left; font-size: 0.75rem; font-weight: 600; color: var(--text-muted); padding: 0.5rem 0.7rem; background: var(--surface-sunken); border-bottom: 1px solid var(--glass-border); white-space: nowrap; }
	.games-table td { padding: 0.6rem 0.7rem; border-bottom: 1px solid var(--glass-border); vertical-align: middle; font-size: 0.8rem; }
	.games-table tbody tr:last-child td { border-bottom: 0; }
	.num { text-align: right !important; font-variant-numeric: tabular-nums; white-space: nowrap; }
	.game-row.todo td { background: color-mix(in srgb, var(--warning) 6%, transparent); }
	.game-row.failed td { background: color-mix(in srgb, var(--danger) 7%, transparent); }
	.game-name { font-size: 0.88rem; font-weight: 600; color: var(--text-main); }
	.tour-names { color: var(--text-main); }
	.dim { color: var(--text-muted); }
	.state { display: inline-flex; align-items: center; gap: 0.3rem; font-weight: 700; white-space: nowrap; color: var(--text-muted); }
	.state-installed { color: var(--success); }
	.state-failed { color: var(--danger); }
	.state-missing, .state-removed { color: var(--warning); }
	.c-act { text-align: right; white-space: nowrap; }
	.c-act > * + * { margin-left: 0.3rem; }
	.c-act :global(.btn-primary), .c-act :global(.btn-secondary) { padding: 0.3rem 0.65rem; font-size: 0.78rem; }
	.btn-icon { display: inline-flex; align-items: center; justify-content: center; vertical-align: middle; }
	.btn-danger-text { color: var(--danger); }
	.c-src, .c-share { white-space: nowrap; }
	.c-src .lan, .c-share .on { color: #8b5cf6; font-weight: 600; }

	.game-help td { background: var(--surface-sunken); padding: 0.3rem 0.7rem 0.8rem; }
	.help-box { border: 1px solid var(--glass-border); border-radius: var(--radius-md); padding: 0.75rem 0.9rem; background: var(--glass-bg, transparent); }
	.help-box h3 { margin: 0 0 0.3rem; font-size: 0.86rem; color: var(--text-main); }
	.help-box p, .help-box li { font-size: 0.8rem; line-height: 1.45; color: var(--text-main); }
	.help-box p { margin: 0.2rem 0; }
	.help-box ol { margin: 0.3rem 0 0.5rem 1.1rem; padding: 0; }
	.help-note { color: var(--text-muted) !important; }
	.help-direct { display: flex; align-items: center; gap: 0.6rem; flex-wrap: wrap; margin: 0.35rem 0 0.4rem; }
	.help-direct a { display: inline-flex; align-items: center; gap: 0.35rem; text-decoration: none; font-size: 0.8rem; padding: 0.4rem 0.8rem; }
	.help-direct .help-note { font-size: 0.78rem; }
	.help-actions { display: flex; gap: 0.5rem; flex-wrap: wrap; margin-top: 0.4rem; }
	.help-actions a, .help-actions button { display: inline-flex; align-items: center; gap: 0.35rem; text-decoration: none; font-size: 0.78rem; padding: 0.35rem 0.7rem; }
	.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }

	/* Phone: each row becomes a card */
	@media (max-width: 700px) {
		.games-wrap { border: 0; overflow: visible; }
		.games-table, .games-table tbody { display: block; }
		.games-table thead { display: none; }
		.game-row { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 0.35rem 0.6rem; padding: 0.7rem; margin-top: 0.5rem; border: 1px solid var(--glass-border); border-radius: var(--radius-md); }
		.game-row.todo { background: color-mix(in srgb, var(--warning) 6%, transparent); }
		.game-row.failed { background: color-mix(in srgb, var(--danger) 7%, transparent); }
		.game-row td, .game-row.todo td, .game-row.failed td { display: block; padding: 0; border: 0; background: none; }
		.c-name { grid-column: 1; }
		.c-state { grid-column: 2; grid-row: 1; text-align: right; }
		.c-tour, .c-src, .c-share { grid-column: 1 / -1; white-space: normal; }
		.c-dl { grid-column: 1; text-align: left !important; }
		.c-dl, .c-inst { white-space: normal; }
		.c-src.empty, .c-share.empty { display: none; }
		.c-inst { grid-column: 2; }
		.c-tour::before, .c-dl::before, .c-inst::before, .c-src::before, .c-share::before { content: attr(data-l) " "; color: var(--text-muted); }
		.c-act { grid-column: 1 / -1; text-align: left; }
		.game-help { display: block; }
		.game-help td { display: block; border: 1px solid var(--glass-border); border-top: 0; border-radius: 0 0 var(--radius-md) var(--radius-md); }
	}
</style>
