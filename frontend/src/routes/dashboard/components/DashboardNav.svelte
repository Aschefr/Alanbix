<script>
	// The menu of the dashboard on a computer: pages, unread badges, and the entries that only show
	// in some cases (preparation and launcher when the LAN is linked to LANCommander, administration).
	// The layout owns the data and the badge animations; this file only draws them.
	import { page } from '$app/stores';
	import { api } from '$lib/api';
	import { t } from '$lib/i18nStore';
	import { totalMsgUnread, notifUnreadCount, aiUnreadCount } from '$lib/pmStore';
	import Icon from '$lib/components/Icon.svelte';
	import AlanbixFace from '$lib/components/AlanbixFace.svelte';

	export let user = { is_admin: false };
	export let preparationEnabled = false;
	export let launcherLink = '';
	export let notifBounce = false;
	export let pmBounce = false;
	export let aiBounce = false;
</script>

<div class="nav-links">
	<a href="/dashboard" class="nav-item" class:active={$page.url.pathname === '/dashboard'}>
		<span class="icon"><Icon name="home" size={19} /></span>
		<span class="label">{$t('nav_dashboard')}</span>
	</a>
	<a href="/dashboard/info" class="nav-item" class:active={$page.url.pathname.startsWith('/dashboard/info')}>
		<span class="icon"><Icon name="clipboard" size={19} /></span>
		<span class="label">{$t('nav_infos')}</span>
	</a>
	<a href="/dashboard/tournaments" class="nav-item" class:active={$page.url.pathname.startsWith('/dashboard/tournaments')}>
		<span class="icon"><Icon name="trophy" size={19} /></span>
		<span class="label">{$t('nav_tournaments')}</span>
	</a>
	{#if preparationEnabled}
		<a href="/dashboard/preparation" class="nav-item" class:active={$page.url.pathname.startsWith('/dashboard/preparation')}>
			<span class="icon"><Icon name="check-circle" size={19} /></span>
			<span class="label">{$t('nav_preparation')}</span>
		</a>
	{/if}
	{#if launcherLink}
		<a href={launcherLink} class="nav-item" title={$t('nav_launcher_title')}>
			<span class="icon"><Icon name="gamepad" size={19} /></span>
			<span class="label">{$t('nav_launcher')}</span>
		</a>
	{/if}
	<a href="/dashboard/players" class="nav-item pm-nav" class:active={$page.url.pathname.startsWith('/dashboard/players')}>
		<span class="icon"><Icon name="chat" size={19} /></span>
		<span class="label">{$t('mobile_tab_messages')}</span>
		{#if $totalMsgUnread > 0}
			<span class="pm-count-badge" class:bounce={pmBounce}>{$totalMsgUnread}</span>
		{/if}
	</a>
	<a href="/dashboard/notifications" class:active={$page.url.pathname.startsWith('/dashboard/notifications')} class="nav-item notif-nav" on:click={() => { api.get('/notifications/unread-count').then(r => notifUnreadCount.set(r.count || 0)).catch(() => {}); }}>
		<span class="icon"><Icon name="bell" size={19} /></span>
		<span class="label">{$t('nav_notifications')}</span>
		{#if $notifUnreadCount > 0}
			<span class="notif-count-badge" class:bounce={notifBounce}>{$notifUnreadCount}</span>
		{/if}
	</a>
	<a href="/dashboard/ai" class:active={$page.url.pathname.startsWith('/dashboard/ai')} class="nav-item ai-nav" on:click={() => aiUnreadCount.set(0)}>
		<span class="icon"><AlanbixFace size={22} /></span>
		<span class="label">{$t('nav_ai_assistant')}</span>
		{#if $aiUnreadCount > 0}
			<span class="ai-count-badge" class:bounce={aiBounce}>{$aiUnreadCount}</span>
		{/if}
	</a>
	<a href="/dashboard/map" class="nav-item" class:active={$page.url.pathname.startsWith('/dashboard/map')}>

		<span class="icon"><Icon name="pin" size={19} /></span>
		<span class="label">{$t('nav_map')}</span>
	</a>
	<a href="/spectator" target="_blank" class="nav-item">
		<span class="icon"><Icon name="monitor" size={19} /></span>
		<span class="label">{$t('nav_spectator')}</span>
	</a>
	
	{#if user.is_admin}
		<div class="nav-separator"></div>
		<a href="/dashboard/admin" class:active={$page.url.pathname.startsWith('/dashboard/admin')} class="nav-item admin">
			<span class="icon"><Icon name="gear" size={19} /></span>
			<span class="label">{$t('nav_administration')}</span>
		</a>
	{/if}
</div>

<style>
	.nav-links {
		display: flex;
		flex-direction: column;
		gap: 0.25rem;
		flex-grow: 1;
	}

	.nav-item {
		display: flex;
		align-items: center;
		gap: 0.65rem;
		padding: 0.5rem 0.75rem;
		text-decoration: none;
		color: var(--text-dim);
		border-radius: var(--radius-md);
		transition: background-color 0.15s ease, color 0.15s ease, box-shadow 0.15s ease;
	}

	.nav-item:hover {
		background: var(--hover-tint);
		color: var(--text-main);
	}

	.nav-item .label {
		font-size: var(--fs-nav);
		font-weight: 600;
	}
	.nav-item.active {
		background: var(--accent-soft);
		color: var(--accent);
		box-shadow: inset 3px 0 0 var(--accent);
	}
	.nav-item.admin.active { background: rgba(251, 191, 36, 0.14); color: #fbbf24; box-shadow: inset 3px 0 0 #fbbf24; }

	.nav-item.admin {
		color: #fbbf24;
	}

	.nav-item.admin:hover {
		background: rgba(251, 191, 36, 0.1);
		color: #fbbf24;
		box-shadow: inset 3px 0 0 #fbbf24;
	}

	:global([data-theme="light"]) .nav-item.admin,
	:global([data-theme="light"]) .nav-item.admin:hover,
	:global([data-theme="light"]) .nav-item.admin.active {
		color: #92400e;
	}

	.nav-separator {
		height: 1px;
		background: var(--glass-border);
		margin: 0.75rem 0;
	}

	/* Notification badge */
	.notif-nav { position: relative; }
	.notif-count-badge {
		position: absolute; top: 50%; transform: translateY(-50%); right: 8px;
		min-width: 18px; height: 18px; line-height: 18px;
		padding: 0 5px; border-radius: var(--radius-sm);
		background: #ef4444; color: white;
		font-family: var(--font-mono); font-variant-numeric: tabular-nums;
		font-size: 0.64rem; font-weight: 700; text-align: center;
		animation: notif-pulse 2s ease-in-out infinite;
		will-change: opacity;
	}
	.notif-count-badge.bounce {
		animation: notif-bounce 0.6s ease;
	}
	@keyframes notif-pulse {
		0%, 100% { opacity: 1; }
		50% { opacity: 0.4; }
	}
	@keyframes notif-bounce {
		0% { transform: translateY(-50%) scale(1); }
		30% { transform: translateY(-50%) scale(1.35); }
		50% { transform: translateY(-50%) scale(0.92); }
		70% { transform: translateY(-50%) scale(1.15); }
		100% { transform: translateY(-50%) scale(1); }
	}

	/* PM badge (same pattern as notif) */
	.pm-nav { position: relative; }
	.pm-count-badge {
		position: absolute; top: 50%; transform: translateY(-50%); right: 8px;
		min-width: 18px; height: 18px; line-height: 18px;
		padding: 0 5px; border-radius: var(--radius-sm);
		background: #8b5cf6; color: white;
		font-family: var(--font-mono); font-variant-numeric: tabular-nums;
		font-size: 0.64rem; font-weight: 700; text-align: center;
		animation: notif-pulse 2s ease-in-out infinite;
		will-change: opacity;
	}
	.pm-count-badge.bounce {
		animation: notif-bounce 0.6s ease;
	}

	/* AI response unread badge */
	.ai-nav { position: relative; }
	.ai-count-badge {
		position: absolute; top: 50%; transform: translateY(-50%); right: 8px;
		min-width: 18px; height: 18px; line-height: 18px;
		padding: 0 5px; border-radius: var(--radius-sm);
		background: var(--accent-solid); color: white;
		font-family: var(--font-mono); font-variant-numeric: tabular-nums;
		font-size: 0.64rem; font-weight: 700; text-align: center;
		animation: notif-pulse 2s ease-in-out infinite;
		will-change: opacity;
	}
	.ai-count-badge.bounce {
		animation: notif-bounce 0.6s ease;
	}
</style>
