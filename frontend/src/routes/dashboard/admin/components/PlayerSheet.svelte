<script>
	// One window for everything an organiser can do to a player: the profile (saved with the button),
	// then what applies at once (public chat, password, message), then deleting. Opened from the
	// "Players" tab and from the control room's player search.
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { api } from '$lib/api';
	import { t } from '$lib/i18nStore';
	import { formatPoints, fmtPts } from '$lib/utils';
	import Icon from '$lib/components/Icon.svelte';
	import { monogram, monogramHue } from '$lib/monogram';
	import { muteClock, muteEnd, muteLeft, muteTime } from '$lib/chatMute';

	export let playerId;
	export let players = [];        // the list the parent keeps fresh: this window follows it
	export let existingTeams = [];
	export let toast = (msg, type) => {};
	export let onClose = () => {};
	export let onChanged = async () => {};

	$: player = players.find(p => p.id === playerId);
	$: muteUntil = muteEnd(player, $muteClock);
	$: muted = !!muteUntil;
	// the length chosen lights its button; another one starts the mute again from now
	$: mutedFor = muted ? player.public_chat_mute_minutes : null;

	let meId = null;
	let form = null;
	let saving = false;
	let pwd = 'lan2025';
	let confirmDelete = false;
	let confirmAvatar = false;
	let overlayMouseDown = false;

	onMount(async () => {
		try { meId = (await api.get('/me')).id; } catch {}
	});

	// the profile fields are copied once, when the window opens: a list refresh does not wipe what is being typed
	$: if (player && !form) form = {
		username: player.username, team_name: player.team_name || '', seat_id: player.seat_id || '',
		points: formatPoints(player.points || 0), is_admin: !!player.is_admin, ia_blocked: !!player.ia_blocked
	};
	$: isMe = player && meId === player.id;

	const MUTE_OPTIONS = [[15, 'regie_mute_15'], [30, 'regie_mute_30'], [60, 'regie_mute_60'], [1440, 'regie_mute_day']];

	async function run(fn, okMsg) {
		try {
			await fn();
			if (okMsg) toast(okMsg, 'success');
			await onChanged();
			return true;
		} catch (e) {
			toast(e.code === 'seat_taken' ? $t('admin_player_seat_taken', { seat: e.seat, name: e.occupant })
				: e.message || $t('regie_error_generic'), 'error');
			return false;
		}
	}

	async function save() {
		saving = true;
		const ok = await run(() => api.put(`/admin/users/${player.id}`, form), $t('admin_toast_player_updated', { name: form.username }));
		saving = false;
		if (ok) onClose();
	}
	const setMute = (minutes, key) => run(
		() => api.post(`/public-chat/mute/${player.id}`, { duration_minutes: minutes }),
		minutes ? $t('regie_muted', { name: player.username, duration: $t(key) }) : $t('regie_unmuted', { name: player.username })
	);
	const resetPassword = () => run(
		() => api.post(`/admin/users/${player.id}/reset-password`, { password: pwd }),
		$t('admin_toast_pwd_reset', { name: player.username, pwd })
	);
	async function deleteAvatar() {
		confirmAvatar = false;
		await run(() => api.delete(`/admin/users/${player.id}/avatar`), $t('admin_toast_avatar_deleted'));
	}
	async function deletePlayer() {
		if (await run(() => api.delete(`/admin/users/${player.id}`), $t('admin_toast_player_deleted'))) onClose();
	}

	function portal(node) {
		document.body.appendChild(node);
		return { destroy() { node.parentNode?.removeChild(node); } };
	}
	const onKey = (e) => { if (e.key === 'Escape') onClose(); };
</script>

<svelte:window on:keydown={onKey} />

{#if player && form}
	<!-- svelte-ignore a11y-no-noninteractive-element-interactions -->
	<!-- svelte-ignore a11y-click-events-have-key-events -->
	<div class="modal-overlay-global" use:portal role="dialog" aria-modal="true" aria-labelledby="ps-title"
		on:mousedown={(e) => { if (e.target === e.currentTarget) overlayMouseDown = true; }}
		on:mouseup={(e) => { if (overlayMouseDown && e.target === e.currentTarget) onClose(); overlayMouseDown = false; }}>
		<div class="modal-card-global ps-card glass" on:click|stopPropagation>
			<header class="edit-modal-header">
				<div class="mh-main">
					{#if player.avatar_url}
						<span class="ps-avatar avatar-shape-{player.avatar_shape || 'circle'}"><img src={player.avatar_url} alt="" /></span>
					{:else}
						<span class="ps-avatar monogram" style={`--mono-h: ${monogramHue(player.username)}`} aria-hidden="true"><span class="mono-letters">{monogram(player.username)}</span></span>
					{/if}
					<div class="mh-text">
						<h3 id="ps-title">{player.username}
							{#if player.is_online}<span class="ps-online" title={$t('players_status_online')}></span>{/if}
						</h3>
						<span class="mh-sub">{player.team_name || $t('admin_players_modal_no_team')} · {$fmtPts(player.points || 0)} {$t('common_pts')}{#if player.is_admin} · {$t('role_admin')}{/if}</span>
					</div>
				</div>
				<button class="close-btn" on:click={onClose} aria-label={$t('common_close')}><Icon name="x" size={18} /></button>
			</header>

			{#if isMe}
				<div class="edit-modal-body">
					<p class="ps-note">{$t('player_sheet_is_me')}</p>
				</div>
			{:else}
				<div class="edit-modal-body">
					<!-- 1. Profile: kept until "Save" -->
					<section class="ps-sec">
						<h4>{$t('player_sheet_profile')}</h4>
						<div class="edit-field">
							<label for="ps-name">{$t('admin_players_modal_pseudo')}</label>
							<input id="ps-name" type="text" bind:value={form.username} />
						</div>
						<div class="edit-grid-2col">
							<div class="edit-field">
								<label for="ps-team">{$t('admin_players_modal_team_name')}</label>
								<input id="ps-team" type="text" bind:value={form.team_name} list="ps-teams" placeholder={$t('admin_players_modal_no_team')} />
								<datalist id="ps-teams">{#each existingTeams as team}<option value={team}></option>{/each}</datalist>
							</div>
							<div class="edit-field">
								<label for="ps-seat">{$t('admin_players_modal_seat')}</label>
								<input id="ps-seat" type="text" bind:value={form.seat_id} placeholder={$t('admin_players_modal_no_seat')} />
							</div>
						</div>
						<div class="edit-field">
							<label for="ps-pts">{$t('admin_players_modal_points')}</label>
							<input id="ps-pts" type="number" step="any" bind:value={form.points} placeholder="0" />
						</div>
						<div class="ps-toggles">
							<label class="ps-toggle">
								<span><Icon name="crown" size={16} /> {$t('admin_players_modal_is_admin')}</span>
								<span class="switch"><input type="checkbox" bind:checked={form.is_admin} /><span class="slider"></span></span>
							</label>
							<label class="ps-toggle">
								<span><Icon name="ban" size={16} /> {$t('admin_players_modal_block_ai')}</span>
								<span class="switch"><input type="checkbox" bind:checked={form.ia_blocked} /><span class="slider"></span></span>
							</label>
						</div>
						{#if player.avatar_url}
							<div class="ps-line">
								{#if confirmAvatar}
									<button class="btn-danger-sm" type="button" on:click={deleteAvatar}>{$t('admin_confirm_delete_avatar_btn')}</button>
									<button class="btn-ghost-sm" type="button" on:click={() => confirmAvatar = false}>{$t('admin_settings_cancel')}</button>
								{:else}
									<button class="btn-ghost-sm" type="button" on:click={() => confirmAvatar = true}><Icon name="trash" size={14} /> {$t('admin_players_modal_delete_avatar')}</button>
								{/if}
							</div>
						{/if}
					</section>

					<!-- 2. Applied at once -->
					<section class="ps-sec">
						<h4>{$t('player_sheet_now')} <span class="ps-hint">{$t('player_sheet_now_hint')}</span></h4>
						{#if !player.is_admin}
							<div class="ps-mute" class:on={muted}>
								<div class="ps-row">
									<span class="ps-row-label"><Icon name="volume-x" size={15} /> {$t('regie_mute_for')}</span>
									<div class="ps-row-actions">
										{#each MUTE_OPTIONS as [minutes, key]}
											<button class="btn-secondary ps-btn" class:ps-on={mutedFor === minutes} aria-pressed={mutedFor === minutes}
												on:click={() => setMute(minutes, key)}>{$t(key)}</button>
										{/each}
									</div>
								</div>
								{#if muted}
									<div class="ps-mute-state">
										<span class="ps-mute-left"><Icon name="clock" size={14} /> {$t('mute_left', { time: muteTime(muteUntil), left: muteLeft(muteUntil, $muteClock) })}</span>
										<button class="btn-secondary ps-btn ps-unmute" on:click={() => setMute(0)}><Icon name="volume-2" size={14} /> {$t('admin_players_tooltip_unmute')}</button>
									</div>
								{/if}
							</div>
						{/if}
						<form class="ps-row" on:submit|preventDefault={resetPassword}>
							<label class="ps-row-label" for="ps-pwd"><Icon name="key" size={15} /> {$t('admin_players_modal_new_pwd')}</label>
							<div class="ps-row-actions">
								<input id="ps-pwd" class="ps-pwd" type="text" bind:value={pwd} />
								<button class="btn-secondary ps-btn" type="submit" disabled={!pwd.trim()}>{$t('admin_players_modal_reset_btn')}</button>
							</div>
						</form>
						<div class="ps-row">
							<span class="ps-row-label"><Icon name="message" size={15} /> {$t('player_sheet_message_label')}</span>
							<div class="ps-row-actions">
								<button class="btn-secondary ps-btn" on:click={() => { onClose(); goto(`/dashboard/players?chat=${player.id}`); }}>{$t('regie_message_player')}</button>
							</div>
						</div>
					</section>

					<!-- 3. Deleting (an organiser account cannot be deleted: its rights are removed first) -->
					{#if !player.is_admin}
						<section class="ps-sec ps-danger">
							{#if confirmDelete}
								<span class="ps-row-label">{$t('player_sheet_delete_confirm', { name: player.username })}</span>
								<div class="ps-row-actions">
									<button class="btn-secondary ps-btn" on:click={() => confirmDelete = false}>{$t('admin_settings_cancel')}</button>
									<button class="btn-danger-sm ps-btn" on:click={deletePlayer}>{$t('admin_players_action_delete')}</button>
								</div>
							{:else}
								<button class="btn-ghost-sm danger" on:click={() => confirmDelete = true}><Icon name="trash" size={14} /> {$t('admin_players_action_delete')}</button>
							{/if}
						</section>
					{/if}
				</div>
				<footer class="edit-modal-footer">
					<button class="btn-secondary" on:click={onClose}>{$t('admin_settings_cancel')}</button>
					<button class="btn-primary btn-ic" disabled={saving || !form.username.trim()} on:click={save}><Icon name="save" size={16} /> {$t('admin_players_modal_btn_save')}</button>
				</footer>
			{/if}
		</div>
	</div>
{/if}

<style>
	.ps-card { width: 540px; }
	.ps-avatar { width: 44px; height: 44px; border-radius: 50%; overflow: hidden; flex-shrink: 0; border: 1px solid var(--glass-border); display: inline-flex; }
	.ps-avatar img { width: 100%; height: 100%; object-fit: cover; }
	.ps-online { display: inline-block; width: 8px; height: 8px; border-radius: 50%; background: var(--success); margin-left: 0.4rem; vertical-align: middle; }
	.ps-note { margin: 0; color: var(--text-dim); line-height: 1.5; }
	.ps-sec { display: flex; flex-direction: column; gap: 0.75rem; }
	.ps-sec + .ps-sec { border-top: 1px solid var(--glass-border); padding-top: 1rem; }
	.ps-sec h4 { margin: 0; font-size: 0.8125rem; font-weight: 700; color: var(--text-dim); display: flex; align-items: baseline; gap: 0.5rem; flex-wrap: wrap; }
	.ps-hint { font-weight: 500; color: var(--text-muted); }
	.ps-toggles { display: flex; flex-direction: column; border: 1px solid var(--glass-border); border-radius: var(--radius-md); padding: 0 0.9rem; }
	.ps-toggle { display: flex; align-items: center; justify-content: space-between; gap: 1rem; padding: 0.6rem 0; cursor: pointer; font-size: 0.9rem; font-weight: 600; color: var(--text-main); }
	.ps-toggle > span:first-child { display: inline-flex; align-items: center; gap: 0.5rem; }
	.ps-toggle + .ps-toggle { border-top: 1px solid var(--glass-border); }
	.ps-line { display: flex; align-items: center; gap: 0.5rem; }
	.ps-row { display: flex; align-items: center; justify-content: space-between; gap: 0.5rem 0.75rem; flex-wrap: wrap; }
	.ps-row-label { display: inline-flex; align-items: center; gap: 0.45rem; font-size: 0.875rem; color: var(--text-main); font-weight: 600; }
	.ps-row-actions { display: flex; align-items: center; gap: 0.35rem; flex-wrap: wrap; }
	.ps-btn { padding: 0.35rem 0.75rem; font-size: 0.8125rem; white-space: nowrap; }
	.ps-pwd { width: 9rem; padding: 0.35rem 0.6rem; font-size: 0.875rem; }
	.ps-mute { display: flex; flex-direction: column; gap: 0.5rem; }
	.ps-mute.on { margin: -0.4rem -0.6rem; padding: 0.4rem 0.6rem; border-radius: var(--radius-md); background: color-mix(in srgb, var(--warning) 8%, transparent); border: 1px solid color-mix(in srgb, var(--warning) 30%, transparent); }
	.ps-btn.ps-on { background: color-mix(in srgb, var(--warning) 18%, transparent); border-color: var(--warning); color: var(--warning); }
	/* the light theme forces its buttons with !important */
	:global([data-theme="light"]) .ps-btn.ps-on { background: color-mix(in srgb, var(--warning) 18%, transparent) !important; border-color: var(--warning) !important; color: var(--warning) !important; }
	.ps-mute-state { display: flex; align-items: center; justify-content: space-between; gap: 0.25rem 0.75rem; flex-wrap: wrap; }
	.ps-mute-left { display: inline-flex; align-items: center; gap: 0.4rem; font-size: 0.8125rem; font-weight: 600; color: var(--warning); font-variant-numeric: tabular-nums; }
	.ps-unmute { display: inline-flex; align-items: center; gap: 0.35rem; }
	.ps-danger { flex-direction: row; align-items: center; justify-content: space-between; flex-wrap: wrap; }
	.btn-ghost-sm { display: inline-flex; align-items: center; gap: 0.35rem; background: none; border: none; padding: 0.3rem 0; font: inherit; font-size: 0.8125rem; font-weight: 600; color: var(--text-dim); cursor: pointer; }
	.btn-ghost-sm:hover { color: var(--text-main); }
	.btn-ghost-sm.danger { color: var(--danger); }
	.switch { position: relative; display: inline-block; width: 44px; height: 24px; min-width: 44px; flex-shrink: 0; }
	.switch input { position: absolute; opacity: 0; width: 100%; height: 100%; margin: 0; cursor: pointer; z-index: 1; }
	.slider { position: absolute; inset: 0; background-color: var(--text-muted); opacity: 0.45; transition: background-color 0.2s, opacity 0.2s; border-radius: 12px; pointer-events: none; }
	.slider:before { position: absolute; content: ""; height: 18px; width: 18px; left: 3px; top: 3px; background-color: #fff; transition: transform 0.2s; border-radius: 50%; box-shadow: 0 1px 3px rgba(0, 0, 0, 0.25); }
	input:checked + .slider { background-color: var(--accent-solid); opacity: 1; }
	input:checked + .slider:before { transform: translateX(20px); }
	input:focus-visible + .slider { outline: 2px solid var(--accent); outline-offset: 2px; }
	@media (max-width: 600px) {
		.ps-row { flex-direction: column; align-items: stretch; }
		.ps-pwd { flex: 1; width: auto; }
	}
</style>
