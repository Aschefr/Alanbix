<script>
	// The score read on a match's LANCommander server once the match ended (backend match_score_reader.py).
	// Only a proposal: with two sides it goes in once a player of each side accepted it, or an organiser did
	// (backend POST /lancommander/match-servers/{id}/accept).
	import { get } from 'svelte/store';
	import { api } from '$lib/api';
	import { t } from '$lib/i18nStore';
	import Icon from '$lib/components/Icon.svelte';

	export let server;            // a match server row with its proposal (and my_side for a player)
	export let organiser = false; // shown to an organiser: their agreement alone is enough

	const COLOURS = ['red', 'blue', 'yellow', 'pink'];

	let sending = false;
	let done = false;
	let error = '';

	$: proposal = server?.proposal;
	$: sides = proposal?.sides || [];
	$: accepted = proposal?.accepted || {};
	$: mySide = server?.my_side ?? null;
	$: duel = sides.length === 2;
	$: canAccept = organiser || mySide !== null;
	$: iAccepted = mySide !== null && !!accepted[String(mySide)];
	$: otherNames = Object.entries(accepted).filter(([side]) => Number(side) !== mySide).map(([, name]) => name);

	// Xonotic and Quake III teams are colours; Half-Life games name theirs (CT, TERRORIST, ALLIES…)
	function teamLabel(team) {
		if (!team || team === 'spectator') return '';
		return COLOURS.includes(team) ? $t(`match_score_team_${team}`) : team.toUpperCase();
	}

	function sideValue(i) {
		return proposal.score ? proposal.score[i] : sides[i].points;
	}

	async function accept() {
		sending = true;
		error = '';
		try {
			const res = await api.post(`/lancommander/match-servers/${server.id}/accept`, {});
			if (res?.entered) done = true;
			else server = { ...server, proposal: { ...proposal, accepted: res?.accepted || accepted } };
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
					<span class="msp-name">
						{#if side.team}<span class="msp-team team-{side.team}">{teamLabel(side.team)}</span>{/if}
						{#each side.players || [] as p, k}{k > 0 ? ' + ' : ''}{p.name}{#if proposal.reason === 'wrong_teams' && p.team}<span class="msp-player-team">({teamLabel(p.team) || $t('match_score_team_none')})</span>{/if}{/each}{#if (side.missing || []).length}{(side.players || []).length ? ' + ' : ''}{side.missing.join(' + ')}{/if}
					</span>
					<span class="msp-value">{sideValue(i)}</span>
				</li>
			{/each}
		</ul>
		{#if !proposal.score}
			<p class="msp-note">
				{#if proposal.reason === 'missing_players'}
					{$t('match_score_missing', { names: sides.flatMap(s => s.missing || []).join(', ') })}
				{:else if proposal.reason === 'wrong_teams'}
					{$t('match_score_wrong_teams')}
				{:else if proposal.reason === 'even'}
					{$t('match_score_even')}
				{:else}
					{$t('match_score_empty')}
				{/if}
			</p>
		{:else if done}
			<p class="msp-note ok"><Icon name="check-circle" size={14} /> {$t('match_score_accepted')}</p>
		{:else if canAccept}
			{#if duel && !organiser && iAccepted}
				<p class="msp-note"><Icon name="hourglass" size={14} /> {$t('match_score_waiting_other')}</p>
			{:else}
				{#if duel && otherNames.length > 0}
					<p class="msp-note"><Icon name="check" size={14} /> {$t('match_score_other_accepted', { name: otherNames.join(', ') })}</p>
				{/if}
				<div class="msp-actions">
					<button type="button" class="btn-primary msp-accept" disabled={sending} on:click={accept}>
						<Icon name="check" size={14} />
						{organiser ? $t('match_score_accept_organiser') : (duel && otherNames.length > 0 ? $t('match_score_accept_too') : $t('match_score_accept'))}
					</button>
					{#if !organiser}
						<span class="msp-hint">{duel ? $t('match_score_both_hint') : $t('match_score_ffa_hint')}</span>
					{/if}
				</div>
			{/if}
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
	.msp-team { display: inline-block; margin-right: 0.35rem; padding: 0 0.4rem; border-radius: var(--radius-sm); font-size: 0.72rem; font-weight: 700; border: 1px solid currentColor; }
	.team-red { color: #dc2626; }
	.team-blue { color: #2563eb; }
	.team-yellow { color: #ca8a04; }
	.team-pink { color: #db2777; }
	.msp-player-team { margin-left: 0.3em; font-weight: 400; color: var(--text-dim); }
	.msp-value { font-weight: 800; font-variant-numeric: tabular-nums; color: var(--text-main); flex-shrink: 0; }
	.msp-note { margin: 0; display: flex; align-items: center; gap: 0.35rem; font-size: 0.78rem; color: var(--text-dim); line-height: 1.45; }
	.msp-note :global(svg) { flex-shrink: 0; }
	.msp-note.ok { color: var(--success); font-weight: 600; }
	.msp-note.bad { color: var(--danger); }
	.msp-actions { display: flex; align-items: center; gap: 0.6rem; flex-wrap: wrap; }
	.msp-accept { display: inline-flex; align-items: center; gap: 0.35rem; padding: 0.4rem 0.85rem; font-size: 0.82rem; font-weight: 700; }
	.msp-hint { font-size: 0.74rem; color: var(--text-muted); line-height: 1.4; min-width: 0; }
</style>
