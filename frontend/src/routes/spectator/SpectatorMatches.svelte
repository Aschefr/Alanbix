<script>
	// Projector, "Matches to play": the matches the players are called to now (backend GET
	// /dashboard/matches-to-play) and, when a match has one, the server it is played on.
	import Icon from '$lib/components/Icon.svelte';

	export let matches = []; // [{ tournament, game, label, server: { name, address } | null }]
</script>

<div class="sm">
	{#each matches as match (`${match.tournament_id}-${match.s}-${match.r}-${match.m}`)}
		<div class="sm-row" class:served={match.server}>
			<span class="sm-icon"><Icon name="swords" size={26} /></span>
			<div class="sm-main">
				<span class="sm-match">{match.label}</span>
				<span class="sm-where">{match.tournament}{match.game && match.game !== match.tournament ? ` · ${match.game}` : ''}</span>
			</div>
			{#if match.server}
				<span class="sm-server">
					<Icon name="server" size={20} />
					<span>{match.server.name ? `${match.server.name} · ` : ''}{match.server.address}</span>
				</span>
			{/if}
		</div>
	{/each}
</div>

<style>
	.sm { display: flex; flex-direction: column; gap: 0.8rem; }
	.sm-row { display: flex; align-items: center; gap: 1.2rem; padding: 1rem 1.8rem; background: var(--spec-card, var(--glass-bg)); border-radius: var(--radius-lg); border: 1px solid var(--glass-border); min-width: 0; }
	/* A match that has its server: the whole outline takes the accent, as in the organisers' block */
	.sm-row.served { border-color: var(--accent); background: color-mix(in srgb, var(--accent) 14%, var(--glass-bg)); }
	.sm-icon { display: flex; flex-shrink: 0; color: var(--text-muted); }
	.sm-row.served .sm-icon { color: var(--spec-accent-text, var(--accent)); }
	.sm-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 0.15rem; }
	.sm-match { font-size: 1.6rem; font-weight: 700; overflow-wrap: anywhere; }
	.sm-where { font-size: 1rem; font-weight: 600; color: var(--text-muted); }
	.sm-server { display: inline-flex; align-items: center; gap: 0.5rem; flex-shrink: 0; max-width: 45%; padding: 0.4rem 0.9rem; border-radius: var(--radius-md); background: var(--surface-sunken); border: 1px solid var(--glass-border); font-size: 1.2rem; font-weight: 700; color: var(--spec-accent-text, var(--accent)); font-variant-numeric: tabular-nums; overflow-wrap: anywhere; }
	@media (max-width: 700px) {
		.sm-row { flex-wrap: wrap; padding: 0.8rem 1rem; gap: 0.7rem; }
		.sm-match { font-size: 1.15rem; }
		.sm-server { max-width: 100%; font-size: 1rem; }
	}
</style>
