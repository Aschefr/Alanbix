<script>
	// Home page, computers only (> 900px): the page title, the event's figures and the "live" mark.
	import { t } from '$lib/i18nStore';
	import Icon from '$lib/components/Icon.svelte';

	export let stats = {};
	export let user = null;
</script>

<header class="command-bar">
	<div class="cmd-left">
		<h1 class="title-premium page-title-icon"><Icon name="home" size={22} /> {$t('dash_title')}</h1>
	</div>
	<div class="cmd-center">
		<div class="info-chip glass">
			<span class="chip-label">{$t('dash_stat_event')}</span>
			<span class="chip-value">{stats.event_name || 'Alanbix LAN'}</span>
		</div>
		{#if user?.team_name}
			<div class="info-chip glass" style="border-color: rgba(59,130,246,0.35); background: rgba(59,130,246,0.08);">
				<span class="chip-label" style="color: var(--accent); display: inline-flex; align-items: center; gap: 0.35rem;"><Icon name="users" size={13} /> {$t('dash_team_lbl')}</span>
				<span class="chip-value" style="color: var(--accent); font-weight: 800;">{user.team_name}</span>
			</div>
		{/if}
		<div class="info-chip glass">
			<span class="chip-label">{$t('dash_stat_players')}</span>
			<span class="chip-value">{stats.players}</span>
		</div>
		<div class="info-chip glass">
			<span class="chip-label">{$t('dash_stat_tournaments')}</span>
			<span class="chip-value">{stats.tournaments}</span>
		</div>
	</div>
	<div class="cmd-right">
		{#if stats.active > 0}
		<div class="status-live">
			<span class="pulse"></span> 
			{@html $t('dash_live_status')}
		</div>
		{/if}
	</div>
</header>

<style>
	.command-bar {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 1rem;
		flex-shrink: 0;
	}
	.cmd-left h1 {
		font-size: var(--fs-page);
		white-space: nowrap;
	}
	.cmd-center {
		display: flex;
		gap: 0.75rem;
	}
	.info-chip {
		display: flex;
		flex-direction: column;
		padding: 0.4rem 1rem;
		border-radius: var(--radius-md);
		min-width: 100px;
	}
	.chip-label {
		font-size: 0.72rem;
		color: var(--text-muted);
		text-transform: uppercase;
		font-weight: 700;
		letter-spacing: 0.05em;
	}
	.chip-value {
		font-size: 0.95rem;
		font-weight: 800;
		color: var(--text-main);
	}
	.cmd-right {
		display: flex;
		align-items: center;
	}
	.status-live {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		font-size: 0.8rem;
		color: var(--success);
		font-weight: 700;
		background: rgba(16, 185, 129, 0.08);
		padding: 0.5rem 1rem;
		border-radius: var(--radius-md);
		border: 1px solid rgba(16, 185, 129, 0.2);
	}
	.pulse {
		width: 8px;
		height: 8px;
		background: var(--success);
		border-radius: 50%;
		box-shadow: 0 0 8px var(--success);
		animation: pulse-g 2s infinite;
		will-change: opacity;
	}
	@keyframes pulse-g {
		0%, 100% { opacity: 1; }
		50% { opacity: 0.3; }
	}
	@media (max-width: 900px) {
		.command-bar { display: none; }
	}
</style>
