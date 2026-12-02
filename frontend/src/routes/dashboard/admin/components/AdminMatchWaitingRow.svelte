<script>
	// One ready match without a server, in the Régie block "Serveurs de match": start a LANCommander server
	// for it (when its game has one), or give it the address of a server LANCommander does not run.
	import { createEventDispatcher } from 'svelte';
	import { t } from '$lib/i18nStore';
	import Icon from '$lib/components/Icon.svelte';

	export let match;           // { tournament, label, ... }
	export let busy = false;
	export let canLaunch = false;  // the game has LANCommander servers
	export let free = 0;           // how many of them are free
	export let suggested = '';     // the last address typed for this game

	const dispatch = createEventDispatcher();
	let typing = false;
	let address = '';

	function open() {
		address = address || suggested;
		typing = true;
	}
	function submit() {
		if (address.trim()) dispatch('address', address.trim());
	}
</script>

<li class="mw">
	<div class="mw-line">
		<span class="mw-icon"><Icon name="swords" size={16} /></span>
		<div class="mw-main">
			<span class="mw-name">{match.label}</span>
			<span class="mw-detail">{match.tournament}</span>
		</div>
		{#if !typing}
			<div class="mw-actions">
				{#if canLaunch}
					<!-- Next to "start a server", the address is the rarer choice: an icon leaves the names their room -->
					<button type="button" class="mw-icon-btn" disabled={busy} on:click={open} title={$t('match_servers_address')} aria-label={$t('match_servers_address')}>
						<Icon name="link" size={15} />
					</button>
					<button type="button" class="btn-primary mw-btn" disabled={busy || free === 0} title={free === 0 ? $t('lancommander_error_no_server') : ''} on:click={() => dispatch('give')}>
						<Icon name="play" size={13} /> {busy ? $t('match_servers_giving') : $t('match_servers_give')}
					</button>
				{:else}
					<button type="button" class="btn-secondary mw-btn" disabled={busy} on:click={open}>
						<Icon name="link" size={13} /> {$t('match_servers_address')}
					</button>
				{/if}
			</div>
		{/if}
	</div>
	{#if typing}
		<form class="mw-form" on:submit|preventDefault={submit}>
			<!-- svelte-ignore a11y-autofocus -->
			<input type="text" bind:value={address} placeholder={$t('match_servers_address_placeholder')} aria-label={$t('match_servers_address_label')}
				autocomplete="off" autocapitalize="off" spellcheck="false" inputmode="url" maxlength="260" autofocus />
			<button type="submit" class="btn-primary mw-btn" disabled={busy || !address.trim()}>{$t('match_servers_address_ok')}</button>
			<button type="button" class="btn-secondary mw-btn" on:click={() => typing = false}>{$t('common_cancel')}</button>
		</form>
	{/if}
</li>

<style>
	.mw { display: flex; flex-direction: column; gap: 0.5rem; padding: 0.55rem 0.75rem; border-radius: var(--radius-md); border: 1px solid var(--glass-border); background: var(--glass-bg); min-width: 0; }
	.mw-line { display: flex; align-items: center; gap: 0.65rem; flex-wrap: wrap; min-width: 0; }
	.mw-icon { display: flex; flex-shrink: 0; color: var(--text-dim); }
	.mw-main { flex: 1; min-width: 8rem; display: flex; flex-direction: column; gap: 0.1rem; }
	.mw-name { font-weight: 700; font-size: 0.92rem; color: var(--text-main); overflow-wrap: anywhere; }
	.mw-detail { color: var(--text-muted); font-size: 0.82rem; line-height: 1.35; overflow-wrap: anywhere; }
	.mw-actions { display: flex; align-items: center; gap: 0.35rem; flex-wrap: wrap; }
	.mw-btn { display: inline-flex; align-items: center; gap: 0.3rem; padding: 0.4rem 0.75rem; border-radius: var(--radius-md); font-size: 0.8rem; font-weight: 700; flex-shrink: 0; white-space: nowrap; }
	.mw-icon-btn { display: inline-flex; align-items: center; justify-content: center; width: 1.9rem; height: 1.9rem; border-radius: 6px; border: 1px solid var(--glass-border); background: var(--glass-bg); color: var(--text-dim); cursor: pointer; flex-shrink: 0; }
	.mw-icon-btn:hover:not(:disabled) { color: var(--accent); border-color: var(--accent); }
	.mw-btn:disabled, .mw-icon-btn:disabled { opacity: 0.5; cursor: default; }
	.mw-form { display: flex; align-items: center; gap: 0.4rem; flex-wrap: wrap; }
	.mw-form input { flex: 1 1 11rem; min-width: 0; font-size: 0.88rem; font-variant-numeric: tabular-nums; }
</style>
