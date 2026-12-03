<script>
	// The card of one seat of the room map: who sits there (online, teammate, the match they are called to)
	// and what can be done from it. A bubble next to the seat on a computer, a sheet at the bottom on a phone.
	// Administrators get the same card plus their own controls, and the question asked before a player
	// dropped on a taken seat replaces its occupant.
	import { onMount, onDestroy } from 'svelte';
	import Icon from '$lib/components/Icon.svelte';
	import { t } from '$lib/i18nStore';
	import { api } from '$lib/api';
	import { monogram, monogramHue } from '$lib/monogram';

	export let seat;                 // { id }
	export let occupant = null;      // the /room/users row of the player seated there
	export let isMine = false;
	export let isTeammate = false;
	export let isAdmin = false;
	export let seatingLocked = false;
	export let sheet = false;        // phone: bottom sheet instead of a bubble
	export let anchor = null;        // the seat's rectangle on screen (bubble)
	export let unseated = [];        // admin, free seat: the players who can be seated here
	export let replace = null;       // admin: { player } waiting for "Replace?" on this taken seat
	export let onClose = () => {};
	export let onClaim = () => {};
	export let onRelease = () => {};
	export let onPlace = (userId, mode) => {};
	export let onUnseat = () => {};
	export let onManage = () => {};

	const WIDTH = 300;
	let card;
	let matches = null;
	let loadedFor = null;

	$: if (occupant && occupant.id !== loadedFor) loadMatches(occupant.id);
	$: if (!occupant) { matches = null; loadedFor = null; }

	async function loadMatches(id) {
		loadedFor = id;
		matches = null;
		try {
			const res = await api.get(`/room/player/${id}/matches`);
			if (loadedFor === id) matches = res.matches || [];
		} catch { if (loadedFor === id) matches = []; }
	}

	function matchHref(m) {
		return `/dashboard/tournaments?select=${m.tournament_id}&match=${m.g || 0}_${m.s}_${m.r}_${m.m}`;
	}

	// Bubble: beside the seat where it fits (right, else left, else below), always inside the window
	let pos = '';
	$: if (!sheet && anchor && typeof window !== 'undefined') {
		const gap = 10, vw = window.innerWidth, vh = window.innerHeight;
		const h = card?.offsetHeight || 220;
		let left = anchor.right + gap;
		let top = anchor.top;
		if (left + WIDTH > vw - 8) left = anchor.left - gap - WIDTH;
		if (left < 8) { left = Math.min(Math.max(8, anchor.left), vw - WIDTH - 8); top = anchor.bottom + gap; }
		top = Math.max(8, Math.min(top, vh - h - 8));
		pos = `left:${left}px;top:${top}px;width:${WIDTH}px`;
	}

	function portal(node) {
		document.body.appendChild(node);
		return { destroy() { node.parentNode?.removeChild(node); } };
	}

	// A click anywhere else closes the bubble; a click on another seat opens that seat's card instead
	function onOutside(e) {
		if (!card || card.contains(e.target)) return;
		if (e.target.closest?.('[data-seat-id]') || e.target.closest?.('[data-bench]')) return;
		onClose();
	}
	function onKey(e) { if (e.key === 'Escape') onClose(); }
	onMount(() => { setTimeout(() => window.addEventListener('pointerdown', onOutside), 0); });
	onDestroy(() => { if (typeof window !== 'undefined') window.removeEventListener('pointerdown', onOutside); });
</script>

<svelte:window on:keydown={onKey} />

<div class="seat-card glass" class:sc-sheet={sheet} class:sc-bubble={!sheet} style={sheet ? '' : pos} bind:this={card} use:portal
	role="dialog" aria-label={$t('map_sheet_seat_prefix', { id: seat.id })}>
	<header class="sc-head">
		<span class="sc-seat"><Icon name="armchair" size={15} /> {$t('map_sheet_seat_prefix', { id: seat.id })}</span>
		{#if isMine}
			<span class="sc-tag mine">{$t('map_sheet_mine')}</span>
		{:else if occupant}
			<span class="sc-tag occupied">{$t('map_sheet_occupied')}</span>
		{:else}
			<span class="sc-tag free">{$t('map_sheet_free')}</span>
		{/if}
		<button class="sc-close" on:click={onClose} aria-label={$t('common_close')}><Icon name="x" size={16} /></button>
	</header>

	{#if replace && occupant}
		<!-- A player dropped on this taken seat: asked before the occupant is sent back to the list -->
		<p class="sc-question">{$t('map_card_replace_q', { occupant: occupant.username, player: replace.player.username })}</p>
		<p class="sc-note">{$t('map_card_replace_note', { occupant: occupant.username })}</p>
		<div class="sc-actions">
			<button class="sc-btn" on:click={onClose}>{$t('common_cancel')}</button>
			<button class="sc-btn primary" on:click={() => onPlace(replace.player.id, 'replace')}>{$t('map_card_replace_yes')}</button>
		</div>
	{:else if occupant}
		<div class="sc-player">
			{#if occupant.avatar_url}
				<span class="sc-avatar avatar-shape-{occupant.avatar_shape || 'circle'}"><img src={occupant.avatar_url} alt="" /></span>
			{:else}
				<span class="sc-avatar monogram" style={`--mono-h: ${monogramHue(occupant.username)}`} aria-hidden="true"><span class="mono-letters">{monogram(occupant.username)}</span></span>
			{/if}
			<div class="sc-names">
				<strong class="sc-name">{occupant.username}</strong>
				<span class="sc-sub">
					<span class="sc-status" class:online={occupant.is_online}><span class="sc-dot"></span>{occupant.is_online ? $t('players_status_online') : $t('players_status_offline')}</span>
					{#if occupant.team_name}<span class="sc-team"><Icon name="users" size={12} /> {occupant.team_name}</span>{/if}
				</span>
			</div>
			{#if isTeammate}<span class="sc-tag mate">{$t('map_card_teammate')}</span>{/if}
		</div>

		<div class="sc-matches">
			{#if matches === null}
				<span class="sc-muted">…</span>
			{:else if matches.length === 0}
				<span class="sc-muted">{$t('map_card_match_none')}</span>
			{:else}
				{#each matches as m}
					<a class="sc-match" href={matchHref(m)}>
						<Icon name="swords" size={14} />
						<span class="sc-match-text"><span class="sc-match-t">{m.tournament}</span><span class="sc-match-l">{m.label}</span></span>
						<span class="sc-match-go">{$t('map_card_see_match')} <Icon name="chevron-right" size={13} /></span>
					</a>
				{/each}
			{/if}
		</div>

		<div class="sc-actions">
			{#if isMine}
				<button class="sc-btn danger" on:click={onRelease}>{$t('map_sheet_release_seat')}</button>
			{:else}
				<a class="sc-btn primary" href="/dashboard/players?chat={occupant.id}"><Icon name="message" size={14} /> {$t('map_sheet_send_msg')}</a>
			{/if}
		</div>

		{#if isAdmin}
			<div class="sc-admin">
				<span class="sc-admin-title">{$t('map_card_admin')}</span>
				<div class="sc-actions">
					<button class="sc-btn" on:click={() => onUnseat()}><Icon name="x-circle" size={14} /> {$t('map_card_unseat')}</button>
					<button class="sc-btn" on:click={() => onManage(occupant.id)}><Icon name="user" size={14} /> {$t('map_card_manage')}</button>
				</div>
				<p class="sc-hint"><Icon name="swap" size={12} /> {$t('map_card_drag_hint')}</p>
			</div>
		{/if}
	{:else}
		<p class="sc-muted">{$t('map_sheet_free_desc')}</p>
		<div class="sc-actions">
			<button class="sc-btn primary" on:click={onClaim} disabled={seatingLocked && !isAdmin}><Icon name="armchair" size={14} /> {$t('map_sheet_claim_btn')}</button>
		</div>
		{#if isAdmin}
			<div class="sc-admin">
				<span class="sc-admin-title">{$t('map_card_place_player')}</span>
				{#if unseated.length}
					<div class="sc-list">
						{#each unseated as u (u.id)}
							<button class="sc-option" on:click={() => onPlace(u.id)}>{u.username}{#if u.team_name}<span class="sc-option-team">{u.team_name}</span>{/if}</button>
						{/each}
					</div>
				{:else}
					<span class="sc-muted">{$t('map_assign_all_occupied')}</span>
				{/if}
			</div>
		{/if}
	{/if}
</div>

<style>
	.seat-card {
		position: fixed; z-index: 120; display: flex; flex-direction: column; gap: 0.65rem;
		padding: 0.8rem 0.9rem; border-radius: var(--radius-lg);
		background: var(--bg-secondary); border: 1px solid var(--border-strong); box-shadow: var(--popover-shadow);
	}
	.seat-card.sc-bubble { animation: sc-in 0.16s ease-out; }
	.seat-card.sc-sheet { left: 12px; right: 12px; bottom: 56px; animation: sc-up 0.2s ease-out; }
	@keyframes sc-in { from { opacity: 0; transform: scale(0.97); } to { opacity: 1; transform: none; } }
	@keyframes sc-up { from { opacity: 0; transform: translateY(12px); } to { opacity: 1; transform: none; } }
	@media (prefers-reduced-motion: reduce) { .seat-card { animation: none !important; } }

	.sc-head { display: flex; align-items: center; gap: 0.5rem; }
	.sc-seat { display: inline-flex; align-items: center; gap: 0.35rem; font-weight: 800; font-size: 0.88rem; color: var(--text-main); }
	.sc-close { margin-left: auto; display: inline-flex; background: none; border: none; color: var(--text-dim); cursor: pointer; padding: 0.2rem; border-radius: var(--radius-sm, 4px); }
	.sc-close:hover { color: var(--text-main); }
	.sc-tag { font-size: 0.72rem; font-weight: 700; padding: 0.1rem 0.45rem; border-radius: 6px; white-space: nowrap; }
	.sc-tag.free { background: color-mix(in srgb, var(--success) 14%, transparent); color: var(--success); }
	.sc-tag.occupied { background: var(--surface-sunken); color: var(--text-dim); }
	.sc-tag.mine { background: var(--accent-soft); color: var(--accent); }
	.sc-tag.mate { margin-left: auto; align-self: flex-start; background: var(--map-seat-teammate-fill); color: var(--text-main); border: 1px solid var(--map-seat-teammate-stroke); }

	.sc-player { display: flex; align-items: center; gap: 0.65rem; }
	.sc-avatar { width: 40px; height: 40px; flex-shrink: 0; overflow: hidden; display: inline-flex; border: 1px solid var(--glass-border); }
	.sc-avatar img { width: 100%; height: 100%; object-fit: cover; }
	.sc-names { display: flex; flex-direction: column; gap: 0.15rem; min-width: 0; }
	.sc-name { font-size: 0.95rem; color: var(--text-main); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
	.sc-sub { display: flex; flex-wrap: wrap; align-items: center; gap: 0.25rem 0.6rem; font-size: 0.78rem; color: var(--text-dim); }
	.sc-status { display: inline-flex; align-items: center; gap: 0.3rem; }
	.sc-dot { width: 7px; height: 7px; border-radius: 50%; background: var(--text-muted); opacity: 0.6; }
	.sc-status.online { color: var(--success); }
	.sc-status.online .sc-dot { background: var(--success); opacity: 1; }
	.sc-team { display: inline-flex; align-items: center; gap: 0.25rem; color: var(--accent); }

	.sc-matches { display: flex; flex-direction: column; gap: 0.35rem; }
	.sc-muted { font-size: 0.8rem; color: var(--text-dim); margin: 0; }
	.sc-match {
		display: flex; align-items: center; gap: 0.5rem; padding: 0.45rem 0.6rem; border-radius: var(--radius-md);
		background: var(--surface-sunken); border: 1px solid var(--glass-border); color: var(--text-main); text-decoration: none;
		transition: border-color 0.15s, background 0.15s;
	}
	.sc-match:hover { border-color: var(--accent); background: var(--accent-soft); }
	.sc-match-text { display: flex; flex-direction: column; min-width: 0; flex: 1; }
	.sc-match-t { font-size: 0.72rem; color: var(--text-dim); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
	.sc-match-l { font-size: 0.82rem; font-weight: 700; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
	.sc-match-go { display: inline-flex; align-items: center; gap: 0.1rem; font-size: 0.75rem; font-weight: 700; color: var(--accent); white-space: nowrap; }

	.sc-actions { display: flex; gap: 0.45rem; justify-content: flex-end; flex-wrap: wrap; }
	.sc-btn {
		display: inline-flex; align-items: center; gap: 0.35rem; padding: 0.4rem 0.75rem; border-radius: var(--radius-md);
		font-size: 0.8rem; font-weight: 700; cursor: pointer; text-decoration: none; white-space: nowrap;
		background: var(--surface-raised); border: 1px solid var(--glass-border); color: var(--text-main);
		transition: border-color 0.15s, background 0.15s;
	}
	.sc-btn:hover:not(:disabled) { border-color: var(--accent); }
	.sc-btn:disabled { opacity: 0.5; cursor: not-allowed; }
	.sc-btn.primary { background: var(--accent-solid); border-color: var(--accent-solid); color: white; }
	.sc-btn.primary:hover:not(:disabled) { filter: brightness(1.08); }
	.sc-btn.danger { color: var(--danger); }
	.sc-btn.danger:hover { border-color: var(--danger); }

	.sc-question { margin: 0; font-size: 0.88rem; font-weight: 700; color: var(--text-main); }
	.sc-note { margin: -0.3rem 0 0; font-size: 0.8rem; color: var(--text-dim); }

	.sc-admin { display: flex; flex-direction: column; gap: 0.45rem; padding-top: 0.6rem; border-top: 1px solid var(--glass-border); }
	.sc-admin-title { font-size: 0.75rem; font-weight: 700; color: var(--warning); }
	.sc-admin .sc-actions { justify-content: stretch; }
	.sc-admin .sc-btn { flex: 1 1 auto; justify-content: center; padding: 0.4rem 0.55rem; }
	.sc-hint { display: flex; align-items: center; gap: 0.3rem; margin: 0; font-size: 0.75rem; color: var(--text-dim); }
	.sc-list { display: flex; flex-direction: column; gap: 0.25rem; max-height: 180px; overflow-y: auto; }
	.sc-option {
		display: flex; justify-content: space-between; gap: 0.5rem; text-align: left; padding: 0.4rem 0.6rem;
		border-radius: var(--radius-md); background: var(--surface-sunken); border: 1px solid var(--glass-border);
		color: var(--text-main); font-size: 0.82rem; font-weight: 600; cursor: pointer;
	}
	.sc-option:hover { border-color: var(--accent); }
	.sc-option-team { color: var(--text-dim); font-weight: 500; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
</style>
