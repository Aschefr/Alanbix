<script>
	// Home page, computers only (> 900px): the page title, the event's figures and the "live" mark.
	// The figures are plain text, not boxes: nothing here is clickable, so nothing should look like a button.
	import { t } from '$lib/i18nStore';
	import Icon from '$lib/components/Icon.svelte';

	export let stats = {};
	export let user = null;
</script>

<header class="command-bar">
	<div class="cmd-left">
		<h1 class="title-premium page-title-icon"><Icon name="home" size={22} /> {$t('dash_title')}</h1>
	</div>
	<dl class="cmd-center">
		<div class="info-item">
			<dt>{$t('dash_stat_event')}</dt>
			<dd>{stats.event_name || 'Alanbix LAN'}</dd>
		</div>
		{#if user?.team_name}
			<div class="info-item">
				<dt><Icon name="users" size={13} /> {$t('dash_team_lbl')}</dt>
				<dd class="team">{user.team_name}</dd>
			</div>
		{/if}
		<div class="info-item">
			<dt>{$t('dash_stat_players')}</dt>
			<dd>{stats.players}</dd>
		</div>
		<div class="info-item">
			<dt>{$t('dash_stat_tournaments')}</dt>
			<dd>{stats.tournaments}</dd>
		</div>
	</dl>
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
		margin: 0;
		min-width: 0;
	}
	.info-item {
		display: flex;
		flex-direction: column;
		gap: 0.1rem;
		padding: 0 1.1rem;
		min-width: 0;
	}
	.info-item + .info-item { border-left: 1px solid var(--glass-border); }
	dt {
		display: inline-flex;
		align-items: center;
		gap: 0.3rem;
		font-size: 0.75rem;
		color: var(--text-muted);
		font-weight: 600;
	}
	dd {
		margin: 0;
		font-size: 0.95rem;
		font-weight: 700;
		color: var(--text-main);
		font-variant-numeric: tabular-nums;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}
	dd.team { color: var(--accent); }
	.cmd-right {
		display: flex;
		align-items: center;
	}
	.status-live {
		display: flex;
		align-items: center;
		gap: 0.45rem;
		font-size: 0.8125rem;
		color: var(--success);
		font-weight: 700;
	}
	.pulse {
		width: 8px;
		height: 8px;
		background: var(--success);
		border-radius: 50%;
		animation: pulse-g 2s infinite;
		will-change: opacity;
	}
	@keyframes pulse-g {
		0%, 100% { opacity: 1; }
		50% { opacity: 0.3; }
	}
	@media (prefers-reduced-motion: reduce) {
		.pulse { animation: none; }
	}
	@media (max-width: 900px) {
		.command-bar { display: none; }
	}
</style>
