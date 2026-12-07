<script>
	import { api } from '$lib/api';
	import { onMount, onDestroy } from 'svelte';
	import { wsMessageStore, onWsReconnect } from '$lib/ws';
	import { goto } from '$app/navigation';
	import { t, currentLang } from '$lib/i18nStore';
	import Icon from '$lib/components/Icon.svelte';
	import { localizedNotif } from '$lib/notifText';
	import NotifChatReviewActions from './NotifChatReviewActions.svelte';

	let notifications = [];
	let loading = true;
	// 'inbox' or 'archive': archiving empties the inbox without deleting; the archive can be emptied for good
	let view = 'inbox'; // the tab whose list is shown
	let tab = 'inbox';  // the tab picked (highlighted at once)
	let archivedCount = 0;
	let confirmEmpty = false;

	let userObj = null;

	onMount(async () => {
		try { userObj = await api.get('/me'); } catch {}
		await loadNotifications();
	});

	// WS: auto-refresh on new notifications
	let wsUnsub = wsMessageStore.subscribe(msg => {
		if (msg && msg.type === 'notification_new' && view === 'inbox') {
			loadNotifications();
		}
	});
	let wsReconnectUnsub = onWsReconnect(() => loadNotifications());
	onDestroy(() => { if (wsUnsub) wsUnsub(); if (wsReconnectUnsub) wsReconnectUnsub(); });

	// The current list stays on screen until the other tab's list arrives, then both swap at once
	// (no loading box in between); a late answer from a previous click is dropped.
	let loadSeq = 0;
	async function loadNotifications(target = tab) {
		const seq = ++loadSeq;
		const [list, count] = await Promise.all([
			api.get(target === 'archive' ? '/notifications?archived=true' : '/notifications').catch(() => []),
			api.get('/notifications/archived-count').then(r => r.count || 0).catch(() => archivedCount)
		]);
		if (seq !== loadSeq) return;
		view = target;
		notifications = list;
		archivedCount = count;
		loading = false;
	}

	function setView(v) {
		if (tab === v) return;
		tab = v;
		confirmEmpty = false;
		expandedNotifs = {};
		loadNotifications(v);
	}

	async function archiveNotif(id) {
		try {
			await api.put(`/notifications/${id}/archive`, {});
			notifications = notifications.filter(n => n.id !== id);
			archivedCount += 1;
		} catch {}
	}

	async function archiveAll() {
		try {
			const res = await api.put('/notifications/archive-all', {});
			notifications = [];
			archivedCount += res?.archived || 0;
		} catch {}
	}

	async function unarchiveNotif(id) {
		try {
			await api.put(`/notifications/${id}/unarchive`, {});
			notifications = notifications.filter(n => n.id !== id);
			archivedCount = Math.max(0, archivedCount - 1);
		} catch {}
	}

	async function emptyArchive() {
		try {
			await api.delete('/notifications/archived');
			notifications = [];
			archivedCount = 0;
			confirmEmpty = false;
		} catch {}
	}

	async function markRead(id) {
		try {
			await api.put(`/notifications/${id}/read`, {});
			notifications = notifications.map(n => n.id === id ? { ...n, is_read: true } : n);
		} catch {}
	}

	async function markAllRead() {
		try {
			await api.put('/notifications/read-all', {});
			notifications = notifications.map(n => ({ ...n, is_read: true }));
		} catch {}
	}

	async function deleteNotif(id) {
		try {
			await api.delete(`/notifications/${id}`);
			notifications = notifications.filter(n => n.id !== id);
			if (view === 'archive') archivedCount = Math.max(0, archivedCount - 1);
		} catch {}
	}

	let expandedNotifs = {};
	function toggleExpand(id, isRead) {
		expandedNotifs[id] = !expandedNotifs[id];
		expandedNotifs = expandedNotifs;
		if (!isRead) {
			markRead(id);
		}
	}

	function handleActionClick(n) {
		if (n.metadata?.tournament_id) {
			goto(`/dashboard/tournaments?select=${n.metadata.tournament_id}`);
		} else if (n.metadata?.conversation_id) {
			if (userObj?.is_admin) {
				goto(`/dashboard/admin?tab=conversations&conv=${n.metadata.conversation_id}`);
			} else {
				goto(`/dashboard/ai?conv=${n.metadata.conversation_id}`);
			}
		} else if (n.metadata?.rag_suggestion_id || (n.title && n.title.includes('Suggestion RAG'))) {
			if (userObj?.is_admin) {
				goto(`/dashboard/admin?tab=conversations&scroll_to=rag-suggestions-section`);
			}
		}
	}

	function getIcon(type) {
		if (type === 'tournament_closed') return '🏆';
		if (type === 'admin_message') return '🛡️';
		if (type === 'system') return '⚠️';
		if (type === 'award') return '🎁';
		return '📢';
	}

	let retrying = {};
	async function retryNotifications(n) {
		const tid = n.metadata?.tournament_id;
		if (!tid) return;
		retrying[n.id] = true;
		retrying = retrying;
		try {
			await api.post(`/tournaments/${tid}/retry-notifications`, {});
			// Delete the error notification since we're retrying
			await api.delete(`/notifications/${n.id}`);
			notifications = notifications.filter(x => x.id !== n.id);
		} catch (e) {
			alert($t('notif_retry_failed', { error: e.message || e }));
		}
		delete retrying[n.id];
		retrying = retrying;
	}

	function timeAgo(dateStr, lang) {
		if (!dateStr) return '';
		let dStr = dateStr.replace(' ', 'T');
		if (!dStr.endsWith('Z')) dStr += 'Z';
		let diff = (Date.now() - new Date(dStr).getTime()) / 1000;
		if (diff < 0) diff = 0;
		if (diff < 60) return $t('time_just_now');
		if (diff < 3600) return $t('time_minutes_ago', { n: Math.floor(diff / 60) });
		if (diff < 86400) return $t('time_hours_ago', { n: Math.floor(diff / 3600) });
		return $t('time_days_ago', { n: Math.floor(diff / 86400) });
	}

	import { pmUnreadCount, groupUnreadCount, totalMsgUnread, notifUnreadCount } from '$lib/pmStore';

	$: unreadCount = notifications.filter(n => !n.is_read).length;
	// the menu badge follows the inbox (archived notifications are read)
	$: if (view === 'inbox') $notifUnreadCount = unreadCount;
</script>

<div class="notif-page animate-in">
	<header class="notif-header">
		<div class="header-left">
			<h1 class="title-premium page-title-icon"><Icon name="bell" size={22} /> {$t('nav_notifications')}</h1>
			{#if unreadCount > 0}
				<span class="unread-badge">{unreadCount} {$t('notif_unread', { plural: unreadCount > 1 ? 's' : '' })}</span>
			{/if}
		</div>
		<div class="header-actions">
			{#if view === 'inbox'}
				{#if unreadCount > 0}
					<button class="btn-primary btn-sm mark-all-btn" on:click={markAllRead}>
						<Icon name="check" size={14} />
						<span>{$t('notifs_mark_all_read')}</span>
					</button>
				{/if}
				{#if notifications.length > 0}
					<button class="btn-secondary btn-sm mark-all-btn" on:click={archiveAll}>
						<Icon name="archive" size={14} />
						<span>{$t('notifs_archive_all')}</span>
					</button>
				{/if}
			{:else if notifications.length > 0}
				{#if confirmEmpty}
					<span class="confirm-text">{$t('notifs_empty_archive_confirm')}</span>
					<button class="btn-sm mark-all-btn btn-empty-danger" on:click={emptyArchive}>
						<Icon name="trash" size={14} /><span>{$t('notifs_empty_archive_yes')}</span>
					</button>
					<button class="btn-secondary btn-sm mark-all-btn" on:click={() => confirmEmpty = false}>{$t('common_cancel')}</button>
				{:else}
					<button class="btn-secondary btn-sm mark-all-btn" on:click={() => confirmEmpty = true}>
						<Icon name="trash" size={14} /><span>{$t('notifs_empty_archive')}</span>
					</button>
				{/if}
			{/if}
		</div>
	</header>

	<div class="notif-tabs" role="tablist">
		<button role="tab" class="notif-tab" class:active={tab === 'inbox'} aria-selected={tab === 'inbox'} on:click={() => setView('inbox')}>
			<Icon name="bell" size={14} /> {$t('notifs_tab_inbox')}
		</button>
		<button role="tab" class="notif-tab" class:active={tab === 'archive'} aria-selected={tab === 'archive'} on:click={() => setView('archive')}>
			<Icon name="archive" size={14} /> {$t('notifs_tab_archive')}
			{#if archivedCount > 0}<span class="tab-count">{archivedCount}</span>{/if}
		</button>
	</div>

	{#if loading}
		<div class="loading-state glass">
			<span class="spinner">⏳</span> {$t('notif_loading')}
		</div>
	{:else if notifications.length === 0}
		<div class="empty-state glass">
			<span class="empty-icon"><Icon name="bell" size={40} /></span>
			{#if view === 'archive'}
				<p>{$t('notifs_archive_empty')}</p>
				<p class="text-dim text-sm">{$t('notifs_archive_empty_desc')}</p>
			{:else}
				<p>{$t('notifs_empty')}</p>
				<p class="text-dim text-sm">{$t('notifs_empty_desc')}</p>
			{/if}
		</div>
	{:else}
		<div class="notif-list">
			{#each notifications as n (n.id)}
				<div class="notif-card glass {n.is_read ? 'read' : 'unread'} {n.metadata?.error ? 'error' : ''} {expandedNotifs[n.id] ? 'expanded' : ''}"
					class:expandable={n.content && n.content.length > 140}
					on:click={() => {
						if (n.content && n.content.length > 140) {
							toggleExpand(n.id, n.is_read);
						} else if (!n.is_read) {
							markRead(n.id);
						}
					}}
					on:keydown={(e) => {
						if (e.key === 'Enter') {
							if (n.content && n.content.length > 140) {
								toggleExpand(n.id, n.is_read);
							} else if (!n.is_read) {
								markRead(n.id);
							}
						}
					}}
					role="button" tabindex="0"
				>
					<div class="notif-icon">
						{#if n.type === 'tournament_closed' || n.type === 'tournament_started'}
							<Icon name="trophy" size={18} />
						{:else if n.type === 'admin_message'}
							<Icon name="shield" size={18} />
						{:else if n.type === 'award'}
							<Icon name="sparkles" size={18} />
						{:else}
							<Icon name="bell" size={18} />
						{/if}
					</div>
					<div class="notif-body">
						<div class="notif-title-row">
							<span class="notif-title">{localizedNotif(n.type, n.metadata, n.title, n.content, $t).title}</span>
							{#if !n.is_read}<span class="new-badge">{n.metadata?.error ? $t('notifs_error') : $t('notifs_new')}</span>{/if}
						</div>
						{#if n.metadata?.error && n.metadata?.error_detail}
						<!-- the raw exception stays one click away instead of being the message -->
						<p class="notif-content">{localizedNotif(n.type, n.metadata, n.title, n.content, $t).body.split(/\r?\n/)[0]}</p>
						<!-- svelte-ignore a11y-click-events-have-key-events a11y-no-static-element-interactions -->
						<details class="notif-tech" on:click|stopPropagation>
							<summary>{$t('notif_tech_detail')}</summary>
							<code>{n.metadata.error_detail}</code>
						</details>
					{:else}
						<p class="notif-content">{localizedNotif(n.type, n.metadata, n.title, n.content, $t).body}</p>
					{/if}
						<div class="notif-footer-row">
							<span class="notif-time">{timeAgo(n.created_at, $currentLang)}</span>
							{#if n.metadata?.tournament_id || n.metadata?.conversation_id || n.metadata?.rag_suggestion_id || (n.title && n.title.includes('Suggestion RAG'))}<!-- i18n-ignore: matches a server-generated title -->
								<button class="action-link-btn" on:click|stopPropagation={() => handleActionClick(n)}>
									<Icon name="external-link" size={13} /> {$t('tourneys_btn_show_details')}
								</button>
							{/if}
							{#if n.metadata?.error && n.metadata?.tournament_id}
								<button class="retry-btn" on:click|stopPropagation={() => retryNotifications(n)} disabled={retrying[n.id]}>
									<Icon name={retrying[n.id] ? 'hourglass' : 'refresh'} size={13} /> {retrying[n.id] ? '...' : $t('notif_retry')}
								</button>
							{/if}
						</div>
						{#if n.metadata?.chat_review && userObj?.is_admin}
							<NotifChatReviewActions review={n.metadata.chat_review} />
						{/if}
					</div>
					<div class="notif-actions">
						{#if view === 'inbox'}
							<button class="notif-delete notif-neutral" on:click|stopPropagation={() => archiveNotif(n.id)} title={$t('notifs_archive_tooltip')} aria-label={$t('notifs_archive_tooltip')}><Icon name="archive" size={14} /></button>
						{:else}
							<button class="notif-delete notif-neutral" on:click|stopPropagation={() => unarchiveNotif(n.id)} title={$t('notifs_unarchive_tooltip')} aria-label={$t('notifs_unarchive_tooltip')}><Icon name="archive-restore" size={14} /></button>
							<button class="notif-delete" on:click|stopPropagation={() => deleteNotif(n.id)} title={$t('notif_delete_tooltip')} aria-label={$t('notif_delete_tooltip')}><Icon name="trash" size={14} /></button>
						{/if}
					</div>
				</div>
			{/each}
		</div>
	{/if}
</div>

<style>
	.notif-page { display: flex; flex-direction: column; gap: 1rem; width: 100%; max-width: 860px; margin: 0 auto; }
	/* same page header as Players: icon and title on the left, actions on the right, no card */
	.notif-header { display: flex; align-items: center; justify-content: space-between; gap: 1rem; padding: 0.25rem 0.25rem 0.5rem; }
	.notif-header h1 { margin: 0; font-size: var(--fs-page); }
	.header-left { display: flex; align-items: center; gap: 1rem; }
	.header-left h1 { margin: 0; font-size: var(--fs-page); }
	.unread-badge { display: inline-block; padding: 0.25rem 0.7rem; border-radius: var(--radius-md); font-size: 0.7rem; font-weight: 800; background: rgba(59,130,246,0.15); color: var(--accent); border: 1px solid rgba(59,130,246,0.3); }
	.btn-sm { font-size: 0.8rem; padding: 0.5rem 1rem; }

	.empty-state, .loading-state { text-align: center; padding: 3rem; border-radius: var(--radius-lg); }
	.empty-icon { font-size: 3rem; display: block; margin-bottom: 1rem; }
	.spinner { font-size: 1.5rem; }

	.notif-list { display: flex; flex-direction: column; gap: 0.5rem; }

	.notif-card {
		display: flex; align-items: flex-start; gap: 1rem; padding: 1rem 1.2rem;
		border-radius: var(--radius-lg); cursor: default; transition: all 0.2s;
	}
	.notif-card.expandable {
		cursor: pointer;
	}
	.notif-card.unread:not(.expandable) {
		cursor: pointer; /* Unread ones can still be clicked to mark read */
	}
	.notif-card.unread {
		border-color: color-mix(in srgb, var(--accent) 45%, transparent);
		background: color-mix(in srgb, var(--accent) 6%, transparent);
	}
	.notif-card.read { opacity: 0.85; }
	.notif-card:hover { transform: translateX(3px); opacity: 1; }

	.notif-icon { font-size: 1.5rem; flex-shrink: 0; margin-top: 0.1rem; }

	.notif-body { flex: 1; min-width: 0; }
	.notif-title-row { display: flex; align-items: center; gap: 0.6rem; margin-bottom: 0.3rem; }
	.notif-title { font-weight: 700; font-size: 0.85rem; color: var(--text-main); }
	.new-badge {
		font-size: 0.55rem; font-weight: 800; text-transform: uppercase; letter-spacing: 0.05em;
		padding: 0.15rem 0.5rem; border-radius: var(--radius-sm);
		background: rgba(59,130,246,0.15); color: var(--accent); border: 1px solid rgba(59,130,246,0.3);
		animation: pulse-new 2s ease-in-out infinite;
	}
	@keyframes pulse-new { 0%, 100% { opacity: 1; } 50% { opacity: 0.5; } }

	.notif-content {
		font-size: 0.82rem; color: var(--text-dim); margin: 0; line-height: 1.5;
		display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden;
		transition: max-height 0.2s ease-out;
	}
	.notif-card.expanded .notif-content {
		display: block;
		overflow: visible;
		-webkit-line-clamp: none;
	}
	.notif-card.expanded {
		background: rgba(255, 255, 255, 0.02);
	}
	.notif-time { font-size: 0.65rem; color: var(--text-muted); margin-top: 0.4rem; display: inline-block; }

	.notif-delete {
		flex-shrink: 0; background: transparent; border: none; cursor: pointer;
		font-size: 0.9rem; opacity: 0.3; transition: all 0.15s; padding: 0.3rem;
		border-radius: 6px;
	}
	.notif-delete:hover { opacity: 1; background: rgba(239,68,68,0.1); }

	/* Error notification card */
	.notif-card.error { border-color: color-mix(in srgb, var(--danger) 45%, transparent); background: rgba(239,68,68,0.04); }
	.notif-card.error .new-badge { background: rgba(239,68,68,0.15); color: #ef4444; border-color: rgba(239,68,68,0.3); }
	.notif-footer-row { display: flex; align-items: center; justify-content: space-between; gap: 0.8rem; margin-top: 0.4rem; }
	
	.notif-tech { margin: 0.15rem 0 0.35rem; font-size: 0.75rem; color: var(--text-dim); }
	.notif-tech summary { cursor: pointer; width: fit-content; }
	.notif-tech code { display: block; margin-top: 0.3rem; padding: 0.4rem 0.6rem; border-radius: 6px; background: var(--surface-sunken); font-size: 0.72rem; white-space: pre-wrap; overflow-wrap: anywhere; }
	.action-link-btn {
		padding: 0.25rem 0.6rem; border-radius: 6px; font-size: 0.7rem; font-weight: 700;
		background: rgba(59,130,246,0.1); color: var(--accent); border: 1px solid rgba(59,130,246,0.2);
		cursor: pointer; transition: all 0.15s;
	}
	.action-link-btn:hover { background: rgba(59,130,246,0.2); transform: translateY(-1px); }

	.retry-btn {
		padding: 0.25rem 0.7rem; border-radius: var(--radius-md); font-size: 0.7rem; font-weight: 700;
		background: rgba(59,130,246,0.12); color: var(--accent); border: 1px solid rgba(59,130,246,0.3);
		cursor: pointer; transition: all 0.15s;
	}
	.retry-btn:hover { background: rgba(59,130,246,0.25); transform: scale(1.05); }
	.retry-btn:disabled { opacity: 0.5; cursor: wait; }

	@media (max-width: 900px) {
		.notif-page {
			padding: 0.2rem;
			gap: 0.6rem;
		}
		.notif-header {
			flex-direction: column;
			align-items: stretch;
			gap: 0.65rem;
			padding: 0.75rem 0.85rem;
			border-radius: 3px !important;
		}
		.header-left {
			display: flex;
			align-items: center;
			justify-content: space-between;
			width: 100%;
		}
		.header-left h1 {
			font-size: var(--fs-page);
			display: flex;
			align-items: center;
			gap: 0.45rem;
		}
		.unread-badge {
			border-radius: 3px !important;
			font-size: 0.68rem;
			padding: 0.2rem 0.55rem;
			white-space: nowrap;
			flex-shrink: 0;
		}
		.mark-all-btn {
			width: 100%;
			height: 34px;
			display: flex;
			align-items: center;
			justify-content: center;
			gap: 0.4rem;
			font-size: 0.75rem;
			padding: 0.4rem 0.8rem;
			border-radius: 3px !important;
			white-space: nowrap;
		}
		.notif-card {
			border-radius: 3px !important;
			padding: 0.65rem 0.75rem;
			gap: 0.6rem;
		}
		.notif-title {
			font-size: 0.8rem;
		}
		.notif-content {
			font-size: 0.75rem;
		}
		.empty-state, .loading-state {
			border-radius: 3px !important;
			padding: 2rem 1rem;
		}
	}
	.header-actions { display: flex; align-items: center; gap: 0.5rem; flex-wrap: wrap; justify-content: flex-end; }
	.confirm-text { font-size: 0.85rem; font-weight: 600; color: var(--text-dim); }
	.notif-tabs { display: flex; gap: 0.4rem; }
	.notif-tab { display: inline-flex; align-items: center; gap: 0.4rem; padding: 0.45rem 0.9rem; border-radius: var(--radius-md); border: 1px solid var(--glass-border); background: var(--hover-tint); color: var(--text-dim); font: inherit; font-size: 0.85rem; font-weight: 600; cursor: pointer; }
	.notif-tab.active { background: var(--accent-soft); color: var(--accent); border-color: var(--accent); }
	.tab-count { font-size: 0.72rem; font-weight: 800; padding: 0.05rem 0.45rem; border-radius: var(--radius-sm); background: var(--glass-border); color: var(--text-main); }
	.notif-actions { display: flex; flex-direction: column; gap: 0.3rem; align-self: flex-start; }
	.notif-neutral:hover { background: var(--accent-soft); color: var(--accent); }
	.btn-empty-danger { display: inline-flex; align-items: center; gap: 0.35rem; border: none; border-radius: var(--radius-md); background: #dc2626; color: #fff; font-weight: 700; cursor: pointer; }
	.btn-empty-danger:hover { background: #b91c1c; }
</style>
