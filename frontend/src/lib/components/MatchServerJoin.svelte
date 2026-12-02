<script>
	// Under a match of the signed-in player: the LANCommander server it is played on, and a button that
	// has the launcher join it. Draws nothing for a match without a server (or a LAN without LANCommander).
	import { onMount } from 'svelte';
	import { t } from '$lib/i18nStore';
	import Icon from '$lib/components/Icon.svelte';
	import MatchScoreProposal from '$lib/components/MatchScoreProposal.svelte';
	import { matchServers, watchMatchServers, serverOfMatch, joinLink } from '$lib/matchServers';

	export let tournamentId;
	export let matchId; // { s, r, m }

	// No launcher on a phone: the address is shown, without the button
	let onComputer = false;
	onMount(() => {
		onComputer = !/Android|iPhone|iPad/i.test(navigator.userAgent);
		watchMatchServers();
	});

	$: server = serverOfMatch($matchServers, tournamentId, matchId);
	$: link = server?.status === 'running' && onComputer ? joinLink(server) : '';
	$: address = server ? (server.port ? `${server.host}:${server.port}` : server.host) : '';
</script>

{#if server}
<div class="msj-wrap">
	<div class="msj" class:failed={server.status === 'failed'}>
		<span class="msj-icon"><Icon name={server.status === 'failed' ? 'alert-triangle' : 'server'} size={15} /></span>
		<span class="msj-text">
			{#if server.status === 'running'}
				<!-- manual: an address an organiser typed, for a server LANCommander does not run -->
				<span class="msj-name">{server.manual ? $t('match_server_at') : $t('match_server_on', { server: server.name })}</span>
				<span class="msj-address">{address}</span>
			{:else if server.status === 'starting'}
				<span class="msj-name">{$t('match_server_starting', { server: server.name })}</span>
			{:else}
				<span class="msj-name">{$t('match_server_failed', { server: server.name })}</span>
			{/if}
		</span>
		{#if link}
			<a class="btn-primary msj-join" href={link} title={$t('match_server_join_hint')}>
				<Icon name="play" size={13} /> {$t('match_server_join')}
			</a>
		{/if}
	</div>
	<!-- The score read on the server once the match ended, for the player to accept -->
	<MatchScoreProposal {server} canAccept freeForAll={(server.proposal?.sides || []).length > 2} />
</div>
{/if}

<style>
	.msj-wrap { display: flex; flex-direction: column; gap: 0.4rem; width: 100%; min-width: 0; }
	.msj { display: flex; align-items: center; gap: 0.55rem; flex-wrap: wrap; width: 100%; min-width: 0; padding: 0.5rem 0.7rem; border-radius: var(--radius-md); border: 1px solid var(--accent); background: var(--accent-soft); }
	.msj.failed { border-color: rgba(239, 68, 68, 0.45); background: rgba(239, 68, 68, 0.08); }
	.msj-icon { display: flex; flex-shrink: 0; color: var(--accent); }
	.msj.failed .msj-icon { color: var(--danger); }
	.msj-text { flex: 1 1 9rem; min-width: 0; display: flex; flex-direction: column; gap: 0.05rem; }
	.msj-name { font-size: 0.85rem; font-weight: 700; color: var(--text-main); overflow-wrap: anywhere; }
	.msj-address { font-size: 0.78rem; color: var(--text-dim); font-variant-numeric: tabular-nums; overflow-wrap: anywhere; user-select: all; }
	.msj-join { display: inline-flex; align-items: center; gap: 0.35rem; flex-shrink: 0; padding: 0.45rem 0.9rem; border-radius: var(--radius-md); font-size: 0.85rem; font-weight: 700; text-decoration: none; white-space: nowrap; }
</style>
