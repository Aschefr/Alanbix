<script>
	// Tournaments page, phones only (<= 900px): the chips under the selector that open the rules, the players,
	// the standings and the admin panel, and join or leave an open tournament.
	import { createEventDispatcher } from 'svelte';
	import { t } from '$lib/i18nStore';
	import Icon from '$lib/components/Icon.svelte';

	export let selected;
	export let playerCount = 0;
	export let hasStandings = false;
	export let isAdmin = false;
	export let isParticipant = false;

	const dispatch = createEventDispatcher();
</script>

<div class="mobile-subnav-chips glass">
	<button class="m-chip" on:click={() => dispatch('rules')} title={$t('tourneys_mobile_rules_info')}>
		<Icon name="info" size={13} />
		<span>{$t('tourneys_tab_rules')}</span>
	</button>
	<button class="m-chip" on:click={() => dispatch('players')} title={$t('tourneys_mobile_players_teams')}>
		<Icon name="users" size={13} />
		<span>{$t('dash_stat_players')} ({playerCount})</span>
	</button>
	{#if hasStandings || selected.status === 'CLOSED'}
		<button class="m-chip" on:click={() => dispatch('standings')} title={$t('tourneys_show_standings')}>
			<Icon name="trophy" size={13} />
			<span>{$t('tourneys_show_standings')}</span>
		</button>
	{/if}
	{#if isAdmin}
		<button class="m-chip admin" on:click={() => dispatch('admin')} title={$t('nav_administration')}>
			<Icon name="gear" size={13} />
			<span>{$t('tourneys_mobile_admin_chip')}</span>
		</button>
	{/if}
	{#if selected.status === 'OPEN'}
		{#if isParticipant}
			<button class="m-chip joined" on:click={() => dispatch('leave')}>
				<span><Icon name="check-circle" size={15} /> {$t("tourneys_hero_joined")}</span>
			</button>
		{:else}
			<button class="m-chip join" on:click={() => dispatch('join')}>
				<span><Icon name="gamepad" size={15} /> {$t("tourneys_btn_join_text")}</span>
			</button>
		{/if}
	{/if}
</div>

<style>
	.mobile-subnav-chips {
		display: none;
	}
	@media (max-width: 900px) {
		.mobile-subnav-chips {
			display: flex;
			align-items: center;
			gap: 0.4rem;
			padding: 0.45rem 0.75rem;
			overflow-x: auto;
			scrollbar-width: none;
			border-bottom: 1px solid var(--glass-border);
			background: rgba(15, 23, 42, 0.75);
			backdrop-filter: blur(8px);
			flex-shrink: 0;
			z-index: 10;
		}
		.mobile-subnav-chips::-webkit-scrollbar {
			display: none;
		}
		.m-chip {
			display: inline-flex;
			align-items: center;
			gap: 0.35rem;
			padding: 0.35rem 0.65rem;
			border-radius: 6px;
			background: var(--surface-raised);
			border: 1px solid var(--glass-border);
			color: var(--text-main);
			font-size: 0.75rem;
			font-weight: 600;
			white-space: nowrap;
			cursor: pointer;
			transition: all 0.15s ease;
			flex-shrink: 0;
		}
		.m-chip:active {
			transform: scale(0.96);
		}
		.m-chip.admin {
			border-color: rgba(168, 85, 247, 0.4);
			color: #c084fc;
		}
		.m-chip.join {
			background: var(--accent);
			color: #fff;
			border-color: var(--accent);
		}
		.m-chip.joined {
			background: rgba(34, 197, 94, 0.15);
			color: var(--success);
			border-color: rgba(34, 197, 94, 0.4);
		}
	}
</style>
