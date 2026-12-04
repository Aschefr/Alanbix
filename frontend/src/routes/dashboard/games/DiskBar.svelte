<script>
	// The disk of the player's games, as Alanbix Pilote last saw it: the games of the LAN, the copies it keeps
	// for the other players, everything else, and what is free. When a game of their tournaments does not fit,
	// it says how much is missing: Alanbix Pilote frees the shared copies first, then offers games.
	import { t } from '$lib/i18nStore';
	import { formatSize } from './size.js';

	let { disk, games = [], otherGames = [], sizes = {}, copies = {} } = $props();

	let lanGames = $derived([...games, ...otherGames]
		.filter(g => g.status === 'installed')
		.reduce((sum, g) => sum + (sizes[g.lancommander_id]?.installed || 0), 0));
	let shared = $derived(Object.values(copies).filter(c => c.shared).reduce((sum, c) => sum + (c.size || 0), 0));
	let used = $derived(Math.max(disk.total - disk.free, 0));
	// What LANCommander says the games take is not what the disk counts: never more than what is used
	let lan = $derived(Math.min(lanGames, used));
	let copiesPart = $derived(Math.min(shared, used - lan));
	let other = $derived(Math.max(used - lan - copiesPart, 0));
	let parts = $derived([
		{ key: 'lan', bytes: lan },
		{ key: 'copies', bytes: copiesPart },
		{ key: 'other', bytes: other },
		{ key: 'free', bytes: disk.free },
	]);

	// The first game of their tournaments that does not fit
	let short = $derived.by(() => {
		for (const g of games) {
			if (g.status !== 'missing' && g.status !== 'removed' && g.status !== 'failed') continue;
			const need = sizes[g.lancommander_id]?.installed;
			if (need && need > disk.free) return { name: g.name, missing: need - disk.free };
		}
		return null;
	});

	function pct(bytes) { return disk.total ? (bytes / disk.total) * 100 : 0; }
	function size(bytes) { return formatSize(bytes, $t); }
</script>

<div class="disk">
	<span class="disk-title">{$t('games_disk_title')}</span>
	<div class="disk-bar" role="img" aria-label={$t('games_disk_free', { size: size(disk.free) })}>
		{#each parts.slice(0, 3) as part (part.key)}
			{#if part.bytes > 0}<i class="seg-{part.key}" style="width: {pct(part.bytes)}%"></i>{/if}
		{/each}
	</div>
	<div class="disk-legend">
		{#each parts as part (part.key)}
			{#if part.bytes > 0 || part.key !== 'copies'}
				<span class="leg-{part.key}">{$t(`games_disk_${part.key}`, { size: size(part.bytes) })}</span>
			{/if}
		{/each}
	</div>
	{#if short}
		<p class="disk-short">
			{$t('games_disk_short', { size: size(short.missing), name: short.name })}
			{$t(shared > 0 ? 'games_disk_short_copies' : 'games_disk_short_games')}
		</p>
	{/if}
</div>

<style>
	.disk { --share-c: #8b5cf6; padding: 0.6rem 0.75rem; border-radius: var(--radius-md); background: var(--surface-sunken); border: 1px solid var(--glass-border); }
	.disk-title { font-size: 0.8rem; font-weight: 700; color: var(--text-main); }
	.disk-bar { height: 10px; border-radius: 5px; overflow: hidden; display: flex; margin: 0.45rem 0 0.4rem; background: color-mix(in srgb, var(--text-muted) 18%, transparent); }
	.disk-bar i { display: block; height: 100%; }
	.seg-lan { background: var(--accent); }
	.seg-copies { background: var(--share-c); }
	.seg-other { background: color-mix(in srgb, var(--text-muted) 55%, transparent); }
	.disk-legend { display: flex; flex-wrap: wrap; gap: 0.3rem 1rem; font-size: 0.76rem; color: var(--text-muted); }
	.disk-legend span::before { content: ""; display: inline-block; width: 9px; height: 9px; border-radius: 2px; margin-right: 0.3rem; vertical-align: -1px; }
	.leg-lan::before { background: var(--accent); }
	.leg-copies::before { background: var(--share-c); }
	.leg-other::before { background: color-mix(in srgb, var(--text-muted) 55%, transparent); }
	.leg-free::before { background: color-mix(in srgb, var(--text-muted) 18%, transparent); }
	.disk-short { margin: 0.45rem 0 0; font-size: 0.78rem; line-height: 1.45; color: var(--warning); }
</style>
