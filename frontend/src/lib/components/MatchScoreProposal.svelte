<script>
	// The score read on a match's LANCommander server once the match ended (backend match_score_reader.py).
	// Only a proposal: a player of the match or an organiser accepts it, and it goes in as a typed score would.
	import { get } from 'svelte/store';
	import { api } from '$lib/api';
	import { t } from '$lib/i18nStore';
	import Icon from '$lib/components/Icon.svelte';

	export let server;          // a match server row with its proposal
	export let canAccept = false;
	export let freeForAll = false; // a player only fixes their own line there

	let sending = false;
	let done = false;
	let error = '';

	$: proposal = server?.proposal;
	$: sides = proposal?.sides || [];

	function sideName(side) {
		const names = [...(side.players || []).map(p => p.name), ...(side.missing || [])];
		return names.join(' + ') || '?';
	}

	function sideValue(i) {
		return proposal.score ? proposal.score[i] : sides[i].points;
	}

	async function accept() {
		sending = true;
		error = '';
		try {
			await api.put(`/tournaments/${server.tournament_id}/score`, {
				match_s: server.s, match_r: server.r, match_m: server.m, score: proposal.score,
			});
			done = true;
		} catch (e) {
			error = e?.message || get(t)('match_score_error');
		} finally {
			sending = false;
		}
	}
</script>

{#if proposal}
	<div class="msp" class:open={!proposal.score}>
		<div class="msp-head">
			<Icon name="bar-chart" size={14} />
			<span>{$t('match_score_proposed', { source: proposal.source || '' })}</span>
		</div>
		<ul class="msp-sides">
			{#each sides as side, i}
				<li class:missing={(side.missing || []).length > 0}>
					<span class="msp-name">{sideName(side)}</span>
					<span class="msp-value">{sideValue(i)}</span>
				</li>
			{/each}
		</ul>
		{#if !proposal.score}
			<p class="msp-note">
				{#if proposal.reason === 'missing_players'}
					{$t('match_score_missing', { names: sides.flatMap(s => s.missing || []).join(', ') })}
				{:else if proposal.reason === 'even'}
					{$t('match_score_even')}
				{:else}
					{$t('match_score_empty')}
				{/if}
			</p>
		{:else if done}
			<p class="msp-note ok"><Icon name="check-circle" size={14} /> {$t('match_score_accepted')}</p>
		{:else if canAccept}
			<div class="msp-actions">
				<button type="button" class="btn-primary msp-accept" disabled={sending} on:click={accept}>
					<Icon name="check" size={14} /> {$t('match_score_accept')}
				</button>
				{#if freeForAll}<span class="msp-hint">{$t('match_score_ffa_hint')}</span>{/if}
			</div>
			{#if error}<p class="msp-note bad" role="alert">{error}</p>{/if}
		{/if}
	</div>
{/if}

<style>
	.msp { display: flex; flex-direction: column; gap: 0.4rem; width: 100%; min-width: 0; padding: 0.55rem 0.7rem; border-radius: var(--radius-md); border: 1px solid var(--glass-border); background: var(--surface-raised); }
	.msp-head { display: flex; align-items: center; gap: 0.4rem; font-size: 0.78rem; font-weight: 700; color: var(--text-dim); }
	.msp-head :global(svg) { color: var(--accent); flex-shrink: 0; }
	.msp-sides { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 0.2rem; }
	.msp-sides li { display: flex; align-items: baseline; justify-content: space-between; gap: 0.6rem; font-size: 0.85rem; }
	.msp-sides li.missing .msp-name { color: var(--text-muted); }
	.msp-name { font-weight: 600; color: var(--text-main); overflow-wrap: anywhere; min-width: 0; }
	.msp-value { font-weight: 800; font-variant-numeric: tabular-nums; color: var(--text-main); flex-shrink: 0; }
	.msp-note { margin: 0; display: flex; align-items: center; gap: 0.35rem; font-size: 0.78rem; color: var(--text-dim); line-height: 1.45; }
	.msp-note.ok { color: var(--success); font-weight: 600; }
	.msp-note.bad { color: var(--danger); }
	.msp-actions { display: flex; align-items: center; gap: 0.6rem; flex-wrap: wrap; }
	.msp-accept { display: inline-flex; align-items: center; gap: 0.35rem; padding: 0.4rem 0.85rem; font-size: 0.82rem; font-weight: 700; }
	.msp-hint { font-size: 0.74rem; color: var(--text-muted); line-height: 1.4; min-width: 0; }
</style>
