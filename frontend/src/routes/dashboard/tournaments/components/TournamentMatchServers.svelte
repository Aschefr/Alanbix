<script>
	// Above a tournament's bracket: the LANCommander servers its matches are played on. Everyone sees which
	// match runs where; the players of a match get the "join" button. Draws nothing without a server.
	import { onMount } from 'svelte';
	import { t } from '$lib/i18nStore';
	import Icon from '$lib/components/Icon.svelte';
	import { matchServers, watchMatchServers, joinLink } from '$lib/matchServers';
	import MatchScoreProposal from '$lib/components/MatchScoreProposal.svelte';

	export let selected = null;      // the tournament shown
	export let currentUser = null;
	export let myTeamSlotId = null;  // the signed-in player's team in this tournament (a negative slot), if any

	let onComputer = false;
	onMount(() => {
		onComputer = !/Android|iPhone|iPad/i.test(navigator.userAgent);
		watchMatchServers();
	});

	// Whether the signed-in player is one of the match's opponents
	function isMine(server, bracket, user, teamSlot) {
		const match = (Array.isArray(bracket) ? bracket : []).find(m => m.id?.s === server.s && m.id?.r === server.r && m.id?.m === server.m);
		const players = match?.p || [];
		return (!!user && players.includes(user.id)) || (teamSlot !== null && players.includes(teamSlot));
	}

	// The player's own match first: on a phone the line scrolls sideways
	$: servers = ($matchServers || [])
		.filter(s => s.tournament_id === selected?.id)
		.map(s => ({ ...s, mine: isMine(s, selected?.bracket, currentUser, myTeamSlotId) }))
		.sort((a, b) => Number(b.mine) - Number(a.mine));
</script>

{#if servers.length > 0}
	<ul class="tms" aria-label={$t('match_servers_title')}>
		{#each servers as s (s.id)}
			{@const link = s.mine && s.status === 'running' && onComputer ? joinLink(s) : ''}
			<li class="tms-item" class:mine={s.mine} class:failed={s.status === 'failed'}>
				<Icon name={s.status === 'failed' ? 'alert-triangle' : 'server'} size={14} />
				<span class="tms-match">{s.label}</span>
				<span class="tms-server">
					{#if s.status === 'running'}{s.manual ? '' : `${s.name} · `}{s.port ? `${s.host}:${s.port}` : s.host}
					{:else if s.status === 'starting'}{$t('match_server_starting', { server: s.name })}
					{:else}{$t('match_server_failed', { server: s.name })}{/if}
				</span>
				{#if link}
					<a class="{s.proposal?.score ? 'btn-secondary' : 'btn-success'} tms-join" href={link} title={$t('match_server_join_hint')}><Icon name="play" size={12} /> {$t('match_server_join')}</a>
				{/if}
				<!-- The score read on the server: for the match's players, and for an organiser -->
				{#if s.proposal && (s.mine || currentUser?.is_admin)}
					<div class="tms-proposal"><MatchScoreProposal server={s} organiser={!!currentUser?.is_admin} /></div>
				{/if}
			</li>
		{/each}
	</ul>
{/if}

<style>
	.tms { list-style: none; margin: 0 0 0.6rem; padding: 0; display: flex; flex-wrap: wrap; gap: 0.4rem; flex-shrink: 0; min-width: 0; }
	.tms-item { display: inline-flex; align-items: center; gap: 0.45rem; flex-wrap: wrap; min-width: 0; max-width: 100%; padding: 0.35rem 0.65rem; border-radius: var(--radius-md); border: 1px solid var(--glass-border); background: var(--glass-bg); font-size: 0.8rem; color: var(--text-dim); }
	.tms-item.mine { border-color: var(--accent); background: var(--accent-soft); }
	.tms-item.failed { border-color: rgba(239, 68, 68, 0.45); }
	.tms-item :global(.icon) { flex-shrink: 0; color: var(--accent); }
	.tms-item.failed :global(.icon) { color: var(--danger); }
	.tms-join :global(.icon) { color: inherit; }
	.tms-match { font-weight: 700; color: var(--text-main); overflow-wrap: anywhere; }
	.tms-server { overflow-wrap: anywhere; font-variant-numeric: tabular-nums; }
	.tms-proposal { flex: 1 1 100%; min-width: 0; }
	.tms-join { display: inline-flex; align-items: center; gap: 0.3rem; padding: 0.25rem 0.6rem; border-radius: var(--radius-md); font-size: 0.78rem; font-weight: 700; text-decoration: none; white-space: nowrap; }
	@media (max-width: 900px) {
		.tms { flex-wrap: nowrap; overflow-x: auto; scrollbar-width: thin; padding: 0 0.5rem; }
		.tms-item { flex-shrink: 0; max-width: 85vw; }
	}
</style>
