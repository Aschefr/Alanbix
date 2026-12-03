<script>
	import { t } from '$lib/i18nStore';
	import { get } from 'svelte/store';
	import { api } from '$lib/api';
	import { onMount, onDestroy } from 'svelte';
	import { goto } from '$app/navigation';
	import Modal from '$lib/components/Modal.svelte';
	import { wsMessageStore } from '$lib/ws';
	import { fmtPts } from '$lib/utils';
	import { profanityFilterEnabled, toggleProfanityFilter } from '$lib/profanity';
	import { resolveMediaUrl } from '$lib/config';
	import Icon from '$lib/components/Icon.svelte';
	import { authStore } from '$lib/auth';
	import { stopNativePushService, revokeCurrentDeviceToken } from '$lib/push';

	let user = null;
	let confirmLogout = false;

	async function logout() {
		await stopNativePushService();
		await revokeCurrentDeviceToken();
		authStore.logout();
		goto('/');
	}
	let teamName = '';
	let saving = false;
	let saved = false;
	let pointsData = null;
	let existingTeams = [];
	let wsUnsub = null;
	let uploadingAvatar = false;

	let pendingFile = null;
	let showCropModal = false;
	let cropZoom = 1.0;
	let cropX = 0;
	let cropY = 0;
	let isDraggingCrop = false;
	let dragStartX = 0;
	let dragStartY = 0;
	let selectedShape = 'circle';
	let cropCanvasElement;
	let cropImageObj = null;
	let bgColor = 'transparent';

	let showModal = false;
	let modalTitle = '';
	let modalMessage = '';
	let modalType = 'info';
	let modalConfirmCallback = null;

	function askConfirm(title, message, type, callback) {
		modalTitle = title;
		modalMessage = message;
		modalType = type;
		modalConfirmCallback = callback;
		showModal = true;
	}

	async function handleAvatarUpload(event) {
		const file = event.target.files[0];
		if (!file) return;

		if (file.size > 10 * 1024 * 1024) {
			askConfirm(get(t)('error'), get(t)('profile_avatar_too_large'), 'error', null);
			return;
		}

		pendingFile = file;
		
		const reader = new FileReader();
		reader.onload = (e) => {
			cropImageObj = new Image();
			cropImageObj.onload = () => {
				cropZoom = 1.0;
				cropX = 0;
				cropY = 0;
				bgColor = 'transparent';
				selectedShape = user.avatar_shape || 'circle';
				showCropModal = true;
				setTimeout(drawCropCanvas, 50);
			};
			cropImageObj.src = e.target.result;
		};
		reader.readAsDataURL(file);
	}

	function openEditorWithCurrentAvatar() {
		if (!user || !user.avatar_url) return;
		cropImageObj = new Image();
		cropImageObj.crossOrigin = 'anonymous';
		cropImageObj.onload = () => {
			cropZoom = 1.0;
			cropX = 0;
			cropY = 0;
			bgColor = 'transparent';
			selectedShape = user.avatar_shape || 'circle';
			showCropModal = true;
			setTimeout(drawCropCanvas, 50);
		};
		cropImageObj.src = resolveMediaUrl(user.avatar_url);
	}

	function handleAvatarChangeInModal(event) {
		const file = event.target.files[0];
		if (!file) return;
		if (file.size > 10 * 1024 * 1024) {
			askConfirm(get(t)('error'), get(t)('profile_avatar_too_large'), 'error', null);
			return;
		}
		pendingFile = file;
		const reader = new FileReader();
		reader.onload = (e) => {
			cropImageObj = new Image();
			cropImageObj.onload = () => {
				cropZoom = 1.0;
				cropX = 0;
				cropY = 0;
				bgColor = 'transparent';
				selectedShape = selectedShape || user.avatar_shape || 'circle';
				drawCropCanvas();
			};
			cropImageObj.src = e.target.result;
		};
		reader.readAsDataURL(file);
	}

	function drawCropCanvas() {
		if (!cropCanvasElement || !cropImageObj) return;
		const ctx = cropCanvasElement.getContext('2d');
		const width = cropCanvasElement.width;
		const height = cropCanvasElement.height;
		
		ctx.clearRect(0, 0, width, height);
		
		const centerX = width / 2;
		const centerY = height / 2;
		const r = width / 2 - 10;

		// 1. Draw solid background color clipped to shape
		if (bgColor !== 'transparent') {
			ctx.save();
			ctx.beginPath();
			if (selectedShape === 'circle') {
				ctx.arc(centerX, centerY, r, 0, Math.PI * 2);
			} else if (selectedShape === 'rounded') {
				const rx = centerX - r;
				const ry = centerY - r;
				const size = r * 2;
				const radius = 16;
				ctx.moveTo(rx + radius, ry);
				ctx.arcTo(rx + size, ry, rx + size, ry + size, radius);
				ctx.arcTo(rx + size, ry + size, rx, ry + size, radius);
				ctx.arcTo(rx, ry + size, rx, ry, radius);
				ctx.arcTo(rx, ry, rx + size, ry, radius);
			} else {
				const rx = centerX - r;
				const ry = centerY - r;
				const size = r * 2;
				ctx.rect(rx, ry, size, size);
			}
			ctx.closePath();
			ctx.fillStyle = bgColor;
			ctx.fill();
			ctx.restore();
		}
		
		// 2. Draw the image (clipped to the shape as well)
		ctx.save();
		ctx.beginPath();
		if (selectedShape === 'circle') {
			ctx.arc(centerX, centerY, r, 0, Math.PI * 2);
		} else if (selectedShape === 'rounded') {
			const rx = centerX - r;
			const ry = centerY - r;
			const size = r * 2;
			const radius = 16;
			ctx.moveTo(rx + radius, ry);
			ctx.arcTo(rx + size, ry, rx + size, ry + size, radius);
			ctx.arcTo(rx + size, ry + size, rx, ry + size, radius);
			ctx.arcTo(rx, ry + size, rx, ry, radius);
			ctx.arcTo(rx, ry, rx + size, ry, radius);
		} else {
			const rx = centerX - r;
			const ry = centerY - r;
			const size = r * 2;
			ctx.rect(rx, ry, size, size);
		}
		ctx.closePath();
		ctx.clip();
		
		const imgRatio = cropImageObj.width / cropImageObj.height;
		let imgW = width;
		let imgH = height;
		if (cropImageObj.width > cropImageObj.height) {
			imgH = width / imgRatio;
		} else {
			imgW = height * imgRatio;
		}
		
		const sw = imgW * cropZoom;
		const sh = imgH * cropZoom;
		const x = centerX - sw / 2 + cropX;
		const y = centerY - sh / 2 + cropY;
		
		ctx.drawImage(cropImageObj, x, y, sw, sh);
		ctx.restore();
		
		// 3. Draw semi-transparent overlay outside the shape
		ctx.fillStyle = 'rgba(15, 23, 42, 0.7)';
		ctx.beginPath();
		ctx.rect(width, 0, -width, height);
		
		if (selectedShape === 'circle') {
			ctx.arc(centerX, centerY, r, 0, Math.PI * 2, false);
		} else if (selectedShape === 'rounded') {
			const rx = centerX - r;
			const ry = centerY - r;
			const size = r * 2;
			const radius = 16;
			ctx.moveTo(rx + radius, ry);
			ctx.arcTo(rx + size, ry, rx + size, ry + size, radius);
			ctx.arcTo(rx + size, ry + size, rx, ry + size, radius);
			ctx.arcTo(rx, ry + size, rx, ry, radius);
			ctx.arcTo(rx, ry, rx + size, ry, radius);
		} else {
			const rx = centerX - r;
			const ry = centerY - r;
			const size = r * 2;
			ctx.rect(rx, ry, size, size);
		}
		ctx.closePath();
		ctx.fill();
		
		ctx.strokeStyle = '#3b82f6';
		ctx.lineWidth = 2;
		ctx.beginPath();
		if (selectedShape === 'circle') {
			ctx.arc(centerX, centerY, r, 0, Math.PI * 2);
		} else if (selectedShape === 'rounded') {
			const rx = centerX - r;
			const ry = centerY - r;
			const size = r * 2;
			const radius = 16;
			ctx.moveTo(rx + radius, ry);
			ctx.arcTo(rx + size, ry, rx + size, ry + size, radius);
			ctx.arcTo(rx + size, ry + size, rx, ry + size, radius);
			ctx.arcTo(rx, ry + size, rx, ry, radius);
			ctx.arcTo(rx, ry, rx + size, ry, radius);
		} else {
			const rx = centerX - r;
			const ry = centerY - r;
			const size = r * 2;
			ctx.rect(rx, ry, size, size);
		}
		ctx.stroke();
	}

	function handleMouseDown(e) {
		e.preventDefault();
		isDraggingCrop = true;
		dragStartX = e.clientX - cropX;
		dragStartY = e.clientY - cropY;
	}
	function handleMouseMove(e) {
		if (!isDraggingCrop) return;
		cropX = e.clientX - dragStartX;
		cropY = e.clientY - dragStartY;
		drawCropCanvas();
	}
	function handleMouseUp() {
		isDraggingCrop = false;
	}
	function handleTouchStart(e) {
		if (e.touches.length === 1) {
			isDraggingCrop = true;
			dragStartX = e.touches[0].clientX - cropX;
			dragStartY = e.touches[0].clientY - cropY;
		}
	}
	function handleTouchMove(e) {
		if (!isDraggingCrop || e.touches.length !== 1) return;
		cropX = e.touches[0].clientX - dragStartX;
		cropY = e.touches[0].clientY - dragStartY;
		drawCropCanvas();
	}

	function handleWheel(e) {
		const zoomFactor = 0.05;
		if (e.deltaY < 0) {
			cropZoom = Math.min(4.0, cropZoom + zoomFactor);
		} else {
			cropZoom = Math.max(0.5, cropZoom - zoomFactor);
		}
		drawCropCanvas();
	}

	function generateCroppedBlob() {
		return new Promise((resolve, reject) => {
			const exportCanvas = document.createElement('canvas');
			exportCanvas.width = 128;
			exportCanvas.height = 128;
			const ctx = exportCanvas.getContext('2d');
			
			// Fill background color if not transparent
			if (bgColor !== 'transparent') {
				ctx.fillStyle = bgColor;
				ctx.fillRect(0, 0, 128, 128);
			}
			
			const scaleFactor = 128 / 280;
			const imgRatio = cropImageObj.width / cropImageObj.height;
			let imgW = 300;
			let imgH = 300;
			if (cropImageObj.width > cropImageObj.height) {
				imgH = 300 / imgRatio;
			} else {
				imgW = 300 * imgRatio;
			}
			
			const sw = imgW * cropZoom * scaleFactor;
			const sh = imgH * cropZoom * scaleFactor;
			const x = 64 - sw / 2 + cropX * scaleFactor;
			const y = 64 - sh / 2 + cropY * scaleFactor;
			
			ctx.drawImage(cropImageObj, x, y, sw, sh);
			
			exportCanvas.toBlob((blob) => {
				if (blob) resolve(blob);
				else reject(new Error("Export failed"));
			}, 'image/png');
		});
	}

	async function saveCroppedAvatar() {
		uploadingAvatar = true;
		showCropModal = false;
		try {
			const croppedBlob = await generateCroppedBlob();
			const formData = new FormData();
			const filename = pendingFile ? (pendingFile.name.split('.').slice(0, -1).join('.') + '.png') : 'avatar.png';
			formData.append('file', croppedBlob, filename);
			
			const uploadRes = await api.upload('/me/avatar', formData);
			await api.put('/me/profile', { avatar_shape: selectedShape });
			
			user.avatar_url = uploadRes.avatar_url;
			user.avatar_shape = selectedShape;
			user = { ...user };
			
			window.dispatchEvent(new CustomEvent('user-updated'));
		} catch (err) {
			askConfirm(get(t)('error'), get(t)('profile_avatar_save_error') + err.message, 'error', null);
		} finally {
			uploadingAvatar = false;
			pendingFile = null;
		}
	}

	function deleteAvatar() {
		askConfirm(
			get(t)('profile_avatar_delete_title'),
			get(t)('profile_avatar_delete_confirm'),
			'error',
			async () => {
				try {
					await api.delete('/me/avatar');
					user.avatar_url = null;
					user = { ...user };
					window.dispatchEvent(new CustomEvent('user-updated'));
				} catch (err) {
					askConfirm(get(t)('error'), get(t)('profile_avatar_delete_error') + err.message, 'error', null);
				}
			}
		);
	}

	onMount(async () => {
		user = await api.get('/me');
		teamName = user.team_name || '';
		try {
			pointsData = await api.get('/me/points-history');
		} catch { pointsData = { total_points: 0, history: [] }; }
		try {
			existingTeams = await api.get('/players/teams');
		} catch { existingTeams = []; }

		wsUnsub = wsMessageStore.subscribe(async msg => {
			if (!msg) return;
			if (msg.type === 'tournament_closed' || msg.type === 'tournament_reopened' || msg.type === 'users_updated') {
				try {
					user = await api.get('/me');
					pointsData = await api.get('/me/points-history');
				} catch {}
			}
		});
	});

	onDestroy(() => {
		if (wsUnsub) wsUnsub();
	});

	async function saveProfile() {
		saving = true;
		await api.put('/me/profile', { team_name: teamName });
		user.team_name = teamName;
		
		const trimmedTeam = teamName.trim();
		if (trimmedTeam && !existingTeams.includes(trimmedTeam)) {
			existingTeams = [...existingTeams, trimmedTeam];
		}
		
		saving = false;
		saved = true;
		setTimeout(() => saved = false, 2000);
	}

	// the rank as a number; the podium's medal colour comes from the rank-N class
	function rankText(rank) {
		return rank ? String(rank) : '—';
	}

	function goToTournament(id) {
		goto(`/dashboard/tournaments?select=${id}`);
	}

	function getAwardEmoji(key) {
		const map = {
			premier: '🏆',
			team: '🛡️',
			bourreau: '⚔️',
			coop: '🤝',
			loup: '🐺',
			participate: '🕊️',
			marathon: '🏃',
			gachette: '🎯',
			passoire: '🥅',
			bye: '🍀',
			suisse: '🇨🇭',
			lb: '🩹'
		};
		return map[key] || '🎁';
	}

	function deleteOwnAccount() {
		askConfirm(
			get(t)('profile_delete_account_title'),
			get(t)('profile_delete_account_desc'),
			'error',
			async () => {
				try {
					await api.delete('/me');
					localStorage.removeItem('alanbix_token');
					window.location.href = '/';
				} catch (err) {
					askConfirm(get(t)('error'), err.message || get(t)('profile_delete_account_err'), 'error', null);
				}
			}
		);
	}

	function _unused_placeholder() {
	}
</script>

{#if user}
<div class="profile-page animate-in">
	<header class="profile-header glass">
		<div class="avatar-container">
			<div class="avatar-lg avatar-shape-{user.avatar_shape || 'circle'}">
				{#if user.avatar_url}
					<img src={resolveMediaUrl(user.avatar_url)} alt={user.username} class="avatar-img" />
				{:else}
					{user.username[0].toUpperCase()}
				{/if}
				{#if user.avatar_url}
					<button class="avatar-upload-overlay" class:uploading={uploadingAvatar} on:click={openEditorWithCurrentAvatar} disabled={uploadingAvatar} type="button">
						<span>{uploadingAvatar ? '⏳...' : '✏️'}</span>
					</button>
				{:else}
					<label class="avatar-upload-overlay" class:uploading={uploadingAvatar}>
						<span>{uploadingAvatar ? '⏳...' : '✏️'}</span>
						<input type="file" accept="image/*" on:change={handleAvatarUpload} style="display: none;" disabled={uploadingAvatar} />
					</label>
				{/if}
			</div>
			{#if user.avatar_url}
				<button class="btn-danger-icon" on:click={deleteAvatar} title="{$t('profile_avatar_delete_tooltip')}" type="button">🗑️</button>
			{/if}
		</div>
		<div class="header-info">
			<h1 class="title-premium">{user.username}</h1>
			<span class="role-badge {user.is_admin ? 'admin' : 'player'}">
				<Icon name={user.is_admin ? 'crown' : 'gamepad'} size={14} /> {user.is_admin ? $t('role_admin') : $t('role_player')}
			</span>
		</div>
		<div class="logout-zone">
			{#if confirmLogout}
				<span class="logout-ask">{$t('profile_logout_confirm')}</span>
				<button class="btn-danger btn-compact" on:click={logout}>{$t('profile_logout_yes')}</button>
				<button class="btn-secondary btn-compact" on:click={() => confirmLogout = false}>{$t('common_cancel')}</button>
			{:else}
				<button class="btn-secondary btn-compact btn-logout" on:click={() => confirmLogout = true}>
					<Icon name="logout" size={15} /> {$t('settings_btn_logout')}
				</button>
			{/if}
		</div>
		{#if pointsData}
			<div class="total-pts-badge">
				<span class="pts-number">{$fmtPts(pointsData.history.reduce((s, h) => s + (h.total || 0), 0))}</span>
				<span class="pts-label">{$t("profile_pts_points")}</span>
			</div>
		{/if}
	</header>

	<!-- Achievements & Awards Section -->
	{#if pointsData}
		<section class="profile-card glass achievements-card">
			<div class="achievements-header">
				<h2 class="card-title"><Icon name="trophy" size={16} /> {$t('profile_achievements_title')}</h2>
				{#if pointsData.awards && pointsData.awards.length > 0}
					<span class="badge-pill">{$t('profile_achievements_unlocked', { count: pointsData.awards.length, suffix: pointsData.awards.length > 1 ? 's' : '' })}</span>
				{/if}
			</div>

			{#if pointsData.awards && pointsData.awards.length > 0}
				<div class="awards-grid">
					{#each pointsData.awards as award}
						<div class="award-card glass" title={award.description || ''}>
							<span class="award-card-icon">{getAwardEmoji(award.award_key)}</span>
							<div class="award-card-content">
								<span class="award-card-title">{award.title}</span>
								{#if award.description}
									<p class="award-card-desc">{award.description}</p>
								{/if}
							</div>
						</div>
					{/each}
				</div>
			{:else}
				<div class="awards-empty">
					<span class="awards-empty-icon">🎖️</span>
					<p>{$t('profile_achievements_empty')}</p>
				</div>
			{/if}
		</section>
	{/if}

	<div class="profile-grid">
		<section class="profile-card glass">
			<h2 class="card-title">{$t("profile_team_title")}</h2>
			<p class="text-dim text-sm mb-4">{$t("profile_team_desc")}</p>
			<div class="input-row">
				<input 
					type="text" class="input" placeholder="{$t('profile_team_placeholder')}"
					bind:value={teamName}
				/>
				<button class="btn-primary" on:click={saveProfile} disabled={saving}>
					{#if saving}
						⏳
					{:else if saved}
						{$t("profile_saved_toast")}
					{:else}
						{$t("profile_btn_save")}
					{/if}
				</button>
			</div>

			{#if existingTeams.length > 0}
				<div class="existing-teams-wrap" style="margin-top: 1rem;">
					<span class="existing-teams-label">{$t("profile_join_existing_team")}</span>
					<div class="existing-teams-list">
						{#each existingTeams as t}
							<button 
								type="button"
								class="btn-team-select {teamName === t ? 'active' : ''}" 
								on:click={() => teamName = t}
							>
								👥 {t}
							</button>
						{/each}
					</div>
				</div>
			{/if}
		</section>

		<section class="profile-card glass">
			<h2 class="card-title">{$t("info_title")}</h2>
			<div class="info-grid">
				<div class="info-item">
					<span class="info-label">{$t("profile_lbl_username")}</span>
					<span class="info-value">{user.username}</span>
				</div>
				<div class="info-item">
					<span class="info-label">{$t("profile_lbl_role")}</span>
					<span class="info-value">{user.is_admin ? $t("role_admin") : $t("role_player")}</span>
				</div>
				<div class="info-item">
					<span class="info-label">{$t("profile_lbl_seat")}</span>
					<span class="info-value">{user.seat_id || $t('profile_no_seat')}</span>
				</div>
				<div class="info-item">
					<span class="info-label">{$t("profile_lbl_team")}</span>
					<span class="info-value">{user.team_name || $t('profile_no_team')}</span>
				</div>
			</div>
			<!-- User Preferences -->
			<div class="user-prefs-card" style="margin-top: 1.25rem; padding: 0.85rem 1rem; border-radius: var(--radius-md); background: var(--surface-sunken); border: 1px solid var(--glass-border);">
				<div style="display:flex; justify-content:space-between; align-items:center;">
					<div>
						<span style="font-weight: 700; font-size: 0.85rem; display: block;">🛡️ {$t("profanity_filter_label")}</span>
						<span class="text-dim" style="font-size: 0.75rem;">{$t("profanity_filter_desc")}</span>
					</div>
					<label class="switch">
						<input type="checkbox" checked={$profanityFilterEnabled} on:change={() => toggleProfanityFilter()} />
						<span class="switch-track"><span class="switch-thumb"></span></span>
					</label>
				</div>
			</div>

			<div style="margin-top: 1.5rem; text-align: right;">
				<a href="/dashboard/settings" class="btn-secondary" style="font-size: 0.8rem; padding: 0.5rem 1rem; text-decoration: none; display: inline-flex; align-items: center; gap: 0.3rem;">⚙️ {$t('settings_page_title')}</a>
				<button class="btn-secondary" on:click={() => goto('/dashboard/welcome')} style="font-size: 0.8rem; padding: 0.5rem 1rem;">{$t("profile_btn_tutorial")}</button>
				{#if !user.is_admin}
					<button type="button" class="btn-secondary" on:click={deleteOwnAccount} style="font-size: 0.8rem; padding: 0.5rem 1rem; margin-left: 0.5rem; color: var(--danger); border-color: rgba(239, 68, 68, 0.35);">🗑️ {$t('profile_btn_delete_account')}</button>
				{/if}
				<button type="button" style="display:none">
					{$t("profile_btn_tutorial")}
				</button>
			</div>
		</section>
	</div>

	<!-- Points History -->
	{#if pointsData}
		<section class="points-history glass">
			<h2 class="card-title">{$t("profile_pts_history")}</h2>
			{#if pointsData.history.length === 0}
				<p class="text-dim text-sm">{$t("profile_pts_empty")}</p>
			{:else}
				<!-- Mobile stacked cards (<= 900px) -->
				<div class="history-cards-mobile">
					{#each pointsData.history as h}
						<div class="hcard glass">
							<div class="hcard-top">
								<span class="hcard-rank rank-{h.rank}">{#if h.rank && h.rank <= 3}<Icon name="medal" size={13} /> {/if}{rankText(h.rank)}</span>
								<div class="hcard-title-col">
									<span class="hcard-title">{h.tournament_name}</span>
									<div class="hcard-meta">
										{#if h.game_name}<span class="hcard-game"><Icon name="gamepad" size={13} /> {h.game_name}</span>{/if}
										{#if h.team_name}<span class="hcard-team">👥 {h.team_name}</span>{/if}
										{#if h.live}<span class="live-badge">{$t("profile_pts_running")}</span>{/if}
									</div>
								</div>
								<span class="hcard-pts"><strong>{h.live ? '~' : '+'}{$fmtPts(h.total)}</strong> {$t('common_pts')}</span>
							</div>
							<div class="hcard-bottom">
								<div class="hcard-breakdown">
									{#if h.placement_pts > 0}<span class="ph-bp ph-bp-place"><Icon name="medal" size={12} />+{$fmtPts(h.placement_pts)}</span>{/if}
									<span class="ph-bp ph-bp-parti"><Icon name="user" size={12} />+{$fmtPts(h.participation_pts)}</span>
									{#if h.score_pts > 0}<span class="ph-bp ph-bp-score"><Icon name="zap" size={12} />+{$fmtPts(h.score_pts)}</span>{/if}
								</div>
								<button class="btn-goto-mobile" on:click={() => goToTournament(h.tournament_id)}>
									{$t('profile_pts_tooltip_view')} →
								</button>
							</div>
						</div>
					{/each}
				</div>

				<!-- Desktop table (> 900px) -->
				<div class="history-table-wrap">
					<table class="history-table">
						<thead>
							<tr>
								<th>{$t("profile_pts_rank")}</th>
								<th>{$t("profile_pts_tournament")}</th>
								<th class="pts-col">{$t("profile_pts_details")}</th>
								<th class="pts-col total-col">{$t("dash_modal_points_total")}</th>
								<th></th>
							</tr>
						</thead>
						<tbody>
							{#each pointsData.history as h}
								<tr class="history-row">
									<td class="rank-cell">
										<span class="rank-badge rank-{h.rank}">{#if h.rank && h.rank <= 3}<Icon name="medal" size={13} /> {/if}{rankText(h.rank)}</span>
									</td>
									<td class="tourney-cell">
										<div class="tourney-name">
											{h.tournament_name}
											{#if h.live}<span class="live-badge">{$t("profile_pts_running")}</span>{/if}
										</div>
										{#if h.game_name}<div class="tourney-game">{h.game_name}</div>{/if}
										{#if h.team_name}<div class="tourney-team">👥 {h.team_name}</div>{/if}
									</td>
									<td class="pts-col">
										<div class="ph-breakdown">
											{#if h.placement_pts > 0}<span class="ph-bp ph-bp-place" title={$t('profile_pts_tooltip_placement', { rank: h.rank })}><Icon name="medal" size={12} />+{$fmtPts(h.placement_pts)}</span>{/if}
											<span class="ph-bp ph-bp-parti" title={$t('profile_pts_tooltip_participation')}><Icon name="user" size={12} />+{$fmtPts(h.participation_pts)}</span>
											{#if h.score_pts > 0}<span class="ph-bp ph-bp-score" title={$t('profile_pts_tooltip_bonus')}><Icon name="zap" size={12} />+{$fmtPts(h.score_pts)}</span>{/if}
										</div>
									</td>
									<td class="pts-col total-col"><strong>{h.live ? '~' : '+'}{$fmtPts(h.total)}</strong></td>
									<td>
										<button class="btn-goto" on:click={() => goToTournament(h.tournament_id)} title="{$t('profile_pts_tooltip_view')}">
											→
										</button>
									</td>
								</tr>
							{/each}
						</tbody>
					</table>
				</div>
			{/if}
		</section>
	{/if}
</div>
{/if}

<style>
	.profile-page { display: flex; flex-direction: column; gap: 1.5rem; font-family: var(--font-main); }
	.profile-header { display: flex; align-items: center; gap: 1.5rem; padding: 2rem; border-radius: var(--radius-lg); }
	.avatar-container { display: flex; align-items: center; gap: 1rem; position: relative; }
	.avatar-lg { width: 64px; height: 64px; background: var(--bg-tertiary); border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 1.8rem; font-weight: 800; color: var(--accent); border: 2px solid var(--accent-soft); position: relative; overflow: hidden; cursor: pointer; }
	.avatar-img { width: 100%; height: 100%; object-fit: cover; border-radius: 50%; }
	.avatar-upload-overlay { position: absolute; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0, 0, 0, 0.6); color: white; font-size: 0.75rem; font-weight: 700; display: flex; align-items: center; justify-content: center; opacity: 0; transition: opacity 0.2s; border-radius: 50%; cursor: pointer; pointer-events: none; border: none; padding: 0; outline: none; }
	.avatar-upload-overlay.uploading { opacity: 1; pointer-events: auto; }
	.avatar-lg:hover .avatar-upload-overlay { opacity: 1; pointer-events: auto; }
	.btn-danger-icon { background: rgba(239, 68, 68, 0.1); border: 1px solid rgba(239, 68, 68, 0.2); color: #ef4444; width: 32px; height: 32px; border-radius: 50%; display: flex; align-items: center; justify-content: center; cursor: pointer; transition: all 0.15s; font-size: 0.9rem; margin-left: -0.5rem; }
	.btn-danger-icon:hover { background: rgba(239, 68, 68, 0.2); transform: scale(1.08); }
	.header-info { flex: 1; }
	.header-info h1 { margin-bottom: 0.3rem; font-family: var(--font-title); letter-spacing: -0.02em; }
	.logout-zone { display: flex; align-items: center; justify-content: center; flex-wrap: wrap; gap: 0.5rem; }
	.logout-ask { flex-basis: 100%; text-align: center; font-size: 0.875rem; color: var(--text-main); }
	.btn-compact { padding: 0.4rem 0.8rem; font-size: 0.8125rem; }
	.btn-logout { display: inline-flex; align-items: center; gap: 0.4rem; }
	.role-badge { display: inline-flex; align-items: center; gap: 0.35rem; padding: 0.3rem 0.8rem; border-radius: var(--radius-md); font-size: 0.75rem; font-weight: 700; font-family: var(--font-main); }
	.role-badge.admin { background: rgba(251, 191, 36, 0.1); color: #fbbf24; border: 1px solid rgba(251, 191, 36, 0.2); }
	:global([data-theme="light"]) .role-badge.admin { color: #b45309; background: rgba(180, 83, 9, 0.08); border-color: rgba(180, 83, 9, 0.2); }
	.role-badge.player { background: rgba(59, 130, 246, 0.1); color: var(--accent); border: 1px solid rgba(59, 130, 246, 0.2); }

	.total-pts-badge { display: flex; flex-direction: column; align-items: center; padding: 0.8rem 1.5rem; background: linear-gradient(135deg, rgba(251,191,36,0.15), rgba(245,158,11,0.08)); border: 1px solid rgba(251,191,36,0.3); border-radius: var(--radius-lg); }
	.pts-number { font-size: 2rem; font-weight: 900; color: #fbbf24; line-height: 1; font-family: var(--font-title); }
	.pts-label { font-size: 0.75rem; font-weight: 700; color: var(--text-dim); margin-top: 0.2rem; font-family: var(--font-main); }

	.profile-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 1.5rem; }
	.profile-card { padding: 1.5rem; border-radius: var(--radius-lg); }
	.card-title { display: flex; align-items: center; gap: 0.4rem; font-size: 0.9rem; font-weight: 800; margin-bottom: 0.75rem; color: var(--text-main); font-family: var(--font-title); }

	/* grid items and the field may shrink: at 320 px the card was wider than the screen */
	.profile-grid > :global(*) { min-width: 0; }
	.input-row { display: flex; gap: 0.75rem; }
	.input-row .input { min-width: 0; }
	.input { flex-grow: 1; padding: 0.7rem 1rem; background: var(--input-bg); border: 1px solid var(--glass-border); border-radius: var(--radius-md); color: var(--input-color); font-size: 0.9rem; font-family: var(--font-main); }
	.input:focus { outline: none; border-color: var(--accent); box-shadow: 0 0 0 3px var(--accent-soft); }

	.existing-teams-wrap { display: flex; flex-direction: column; gap: 0.5rem; }
	.existing-teams-label { font-size: 0.8rem; color: var(--text-dim); }
	.existing-teams-list { display: flex; flex-wrap: wrap; gap: 0.5rem; }
	.btn-team-select {
		padding: 0.4rem 0.8rem; font-size: 0.8rem; border-radius: var(--radius-md);
		border: 1px solid var(--glass-border); background: var(--surface-raised);
		color: var(--text-dim); cursor: pointer; transition: all 0.2s; display: inline-flex; align-items: center; gap: 0.3rem;
	}
	.btn-team-select:hover { border-color: var(--accent); color: var(--text-main); }
	.btn-team-select.active { background: var(--accent); border-color: var(--accent); color: white; }

	.info-grid { display: flex; flex-direction: column; gap: 0.75rem; }
	.info-item { display: flex; justify-content: space-between; padding: 0.6rem 0; border-bottom: 1px solid var(--glass-border); }
	.info-item:last-child { border-bottom: none; }
	.info-label { font-size: 0.8rem; color: var(--text-muted); }
	.info-value { font-size: 0.85rem; font-weight: 700; }

	/* Points History */
	.points-history { padding: 1.5rem; border-radius: var(--radius-lg); }
	.history-table-wrap { overflow-x: auto; }
	.history-table { width: 100%; border-collapse: collapse; font-size: 0.85rem; }
	.history-table thead th { font-size: 0.75rem; font-weight: 800; color: var(--text-dim); padding: 0.5rem 0.75rem; text-align: left; border-bottom: 2px solid var(--glass-border); }
	.history-table .pts-col { text-align: center; color: var(--text-dim); font-size: 0.8rem; }
	.history-table .total-col { color: #fbbf24; font-weight: 800; }
	.history-row { transition: background 0.15s; }
	.history-row:hover { background: rgba(59,130,246,0.05); }
	.history-row td { padding: 0.75rem; border-bottom: 1px solid var(--glass-border); vertical-align: middle; }

	.rank-cell { text-align: center; }
	.rank-badge { font-size: 1.2rem; }

	.tourney-cell { min-width: 180px; }
	.tourney-name { font-weight: 700; color: var(--text-main); display: flex; align-items: center; gap: 0.5rem; }
	.tourney-game { font-size: 0.75rem; color: var(--text-dim); margin-top: 0.15rem; }
	.tourney-team { font-size: 0.7rem; color: var(--accent); margin-top: 0.1rem; }

	.live-badge { font-size: 0.75rem; font-weight: 800; color: #22c55e; background: rgba(34,197,94,0.1); border: 1px solid rgba(34,197,94,0.2); padding: 0.1rem 0.4rem; border-radius: var(--radius-sm); white-space: nowrap; }
	@keyframes pulse-live { 0%, 100% { opacity: 1; } 50% { opacity: 0.5; } }

	.btn-goto { background: rgba(59,130,246,0.1); border: 1px solid rgba(59,130,246,0.2); color: var(--accent); padding: 0.3rem 0.6rem; border-radius: 6px; cursor: pointer; font-weight: 800; font-size: 0.8rem; transition: all 0.15s; }
	.btn-goto:hover { background: rgba(59,130,246,0.2); transform: translateX(2px); }

	/* Points history breakdown chips */
	.ph-breakdown { display: flex; gap: 0.3rem; flex-wrap: wrap; justify-content: center; }
	.ph-bp { display: inline-flex; align-items: center; gap: 0.15rem; font-size: 0.75rem; font-weight: 700; padding: 0.1rem 0.4rem; border-radius: 4px; cursor: help; white-space: nowrap; }
	.ph-bp-place { color: #fbbf24; background: rgba(251,191,36,0.1); }
	.ph-bp-score { color: #818cf8; background: rgba(129,140,248,0.1); }
	.ph-bp-parti { color: var(--text-muted); background: var(--surface-sunken); }

	/* Crop Modal Styling */
	.crop-modal-overlay {
		position: fixed;
		top: 0; left: 0; right: 0; bottom: 0;
		background: rgba(0, 0, 0, 0.75);
		display: flex;
		align-items: center;
		justify-content: center;
		z-index: 1000;
		user-select: none;
		-webkit-user-select: none;
		-moz-user-select: none;
		-ms-user-select: none;
	}
	.crop-modal-content {
		padding: 2rem;
		border-radius: var(--radius-xl);
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 1.5rem;
		max-width: 420px;
		width: 90%;
		max-height: calc(100dvh - 1.5rem);
		overflow-y: auto;
		box-sizing: border-box;
		background: var(--surface-raised, rgba(17, 24, 39, 0.95));
		border: 1px solid var(--glass-border);
		box-shadow: 0 20px 50px rgba(0, 0, 0, 0.5);
	}
	@media (max-width: 600px) {
		.crop-modal-content { padding: 1rem; gap: 0.9rem; width: calc(100% - 1rem); }
		.canvas-wrapper canvas { max-width: 100%; height: auto; }
	}
	.crop-modal-title {
		font-size: 1.25rem;
		font-weight: 800;
		font-family: var(--font-title);
		color: var(--text-main);
		margin: 0;
	}
	.canvas-wrapper {
		background-color: var(--surface-sunken);
		background-image: 
			linear-gradient(45deg, rgba(128, 128, 128, 0.15) 25%, transparent 25%), 
			linear-gradient(-45deg, rgba(128, 128, 128, 0.15) 25%, transparent 25%), 
			linear-gradient(45deg, transparent 75%, rgba(128, 128, 128, 0.15) 75%), 
			linear-gradient(-45deg, transparent 75%, rgba(128, 128, 128, 0.15) 75%);
		background-size: 16px 16px;
		background-position: 0 0, 0 8px, 8px -8px, -8px 0px;
		border-radius: var(--radius-lg);
		overflow: hidden;
		border: 2px solid var(--glass-border);
		box-shadow: inset 0 0 20px rgba(0,0,0,0.3);
		width: 300px;
		height: 300px;
		display: flex;
		align-items: center;
		justify-content: center;
	}
	.crop-controls {
		width: 100%;
		display: flex;
		flex-direction: column;
		gap: 1.2rem;
	}
	.control-group {
		display: flex;
		flex-direction: column;
		gap: 0.5rem;
	}
	.control-group label {
		font-size: 0.75rem;
		font-weight: 800;
		color: var(--text-dim);
		font-family: var(--font-main);
	}
	.control-group input[type="range"] {
		width: 100%;
		accent-color: var(--accent);
		background: var(--surface-sunken);
		height: 6px;
		border-radius: 3px;
		outline: none;
		border: none;
		padding: 0;
	}
	.shape-selector {
		display: grid;
		grid-template-columns: 1fr 1fr 1fr;
		gap: 0.5rem;
	}
	.shape-btn {
		background: var(--surface-sunken);
		border: 1px solid var(--glass-border);
		color: var(--text-dim);
		padding: 0.6rem 0.3rem;
		border-radius: var(--radius-md);
		cursor: pointer;
		font-size: 0.75rem;
		font-weight: 700;
		font-family: var(--font-main);
		transition: all 0.2s;
		display: flex;
		align-items: center;
		justify-content: center;
		gap: 0.3rem;
	}
	.shape-btn:hover {
		background: var(--hover-tint);
		color: var(--text-main);
		border-color: var(--text-muted);
	}
	.shape-btn.active {
		background: var(--accent-soft);
		border-color: var(--accent);
		color: var(--accent);
		box-shadow: 0 0 10px rgba(59, 130, 246, 0.2);
	}
	.crop-actions {
		display: flex;
		gap: 1rem;
		width: 100%;
		margin-top: 0.5rem;
	}
	.crop-actions button {
		flex: 1;
		padding: 0.8rem;
		font-weight: 700;
		font-family: var(--font-main);
	}
	.bg-color-selector {
		display: flex;
		align-items: center;
		gap: 0.6rem;
		flex-wrap: wrap;
	}
	.color-btn {
		width: 32px;
		height: 32px;
		border-radius: 50%;
		border: 2px solid var(--glass-border);
		cursor: pointer;
		padding: 0;
		transition: all 0.2s;
		box-shadow: 0 2px 6px rgba(0,0,0,0.15);
	}
	.color-btn:hover {
		transform: scale(1.1);
		border-color: var(--text-muted);
	}
	.color-btn.active {
		transform: scale(1.1);
		border-color: var(--accent);
		box-shadow: 0 0 0 2px var(--focus-ring);
	}
	.transparent-btn {
		background: var(--surface-sunken);
		color: var(--text-muted);
		font-size: 1.1rem;
		display: flex;
		align-items: center;
		justify-content: center;
	}
	.color-picker-label {
		width: 32px;
		height: 32px;
		border-radius: 50%;
		border: 2px solid var(--glass-border);
		background: var(--surface-sunken);
		cursor: pointer;
		display: flex;
		align-items: center;
		justify-content: center;
		font-size: 1.1rem;
		position: relative;
		transition: all 0.2s;
		box-shadow: 0 2px 6px rgba(0,0,0,0.15);
	}
	.color-picker-label:hover {
		transform: scale(1.1);
		border-color: var(--text-muted);
	}
	.color-picker-input {
		position: absolute;
		opacity: 0;
		width: 100%;
		height: 100%;
		cursor: pointer;
		top: 0;
		left: 0;
		padding: 0;
		border: none;
	}

	/* Achievements & Awards */
	.achievements-card { padding: 1.5rem; }
	.achievements-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem; }
	.badge-pill { font-size: 0.72rem; font-weight: 700; padding: 0.2rem 0.6rem; border-radius: var(--radius-md); background: rgba(251,191,36,0.15); color: #fbbf24; border: 1px solid rgba(251,191,36,0.3); }
	.awards-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 0.8rem; }
	.award-card { display: flex; align-items: center; gap: 0.8rem; padding: 0.8rem 1rem; border-radius: var(--radius-lg); border: 1px solid rgba(251,191,36,0.2); background: rgba(251,191,36,0.04); transition: transform 0.2s, border-color 0.2s; }
	.award-card:hover { transform: translateY(-2px); border-color: rgba(251,191,36,0.4); }
	.award-card-icon { font-size: 1.8rem; flex-shrink: 0; }
	.award-card-content { display: flex; flex-direction: column; gap: 0.15rem; min-width: 0; }
	.award-card-title { font-weight: 800; font-size: 0.88rem; color: var(--text-main); }
	.award-card-desc { font-size: 0.72rem; color: var(--text-dim); margin: 0; line-height: 1.3; }
	.awards-empty { display: flex; align-items: center; justify-content: center; gap: 0.75rem; padding: 0.5rem 1rem 0.25rem; color: var(--text-dim); }
	.awards-empty-icon { font-size: 1.6rem; opacity: 0.6; flex-shrink: 0; }
	.awards-empty p { font-size: 0.82rem; margin: 0; }

	/* Mobile history cards */
	/* Toggle switch: the thumb is drawn from the track so it cannot leave it in any browser */
	.switch { position: relative; display: inline-block; flex-shrink: 0; width: 44px; height: 24px; margin: 0; cursor: pointer; }
	.switch input { position: absolute; opacity: 0; inset: 0; width: 100%; height: 100%; margin: 0; cursor: pointer; }
	.switch-track { position: absolute; inset: 0; box-sizing: border-box; border-radius: 24px; background: color-mix(in srgb, var(--text-dim) 35%, transparent); transition: background 0.2s; }
	.switch-thumb { position: absolute; top: 3px; left: 3px; width: 18px; height: 18px; border-radius: 50%; background: #fff; box-shadow: 0 1px 3px rgba(0,0,0,0.3); transition: transform 0.2s; }
	.switch input:checked + .switch-track { background: var(--accent); }
	.switch input:checked + .switch-track .switch-thumb { transform: translateX(20px); }
	.switch input:focus-visible + .switch-track { outline: 2px solid var(--accent); outline-offset: 2px; }

	.history-cards-mobile { display: none; }
	.hcard { padding: 0.9rem 1rem; border-radius: var(--radius-lg); display: flex; flex-direction: column; gap: 0.6rem; background: var(--surface-sunken); border: 1px solid color-mix(in srgb, var(--text-dim) 40%, transparent); box-shadow: none; }
	.hcard-top { display: flex; align-items: center; gap: 0.7rem; }
	.hcard-rank { font-size: 1.3rem; flex-shrink: 0; }
	.hcard-title-col { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 0.15rem; }
	.hcard-title { font-weight: 700; font-size: 0.88rem; color: var(--text-main); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
	.hcard-meta { display: flex; align-items: center; gap: 0.5rem; font-size: 0.75rem; color: var(--text-dim); flex-wrap: wrap; }
	.hcard-pts { font-size: 0.85rem; color: #fbbf24; flex-shrink: 0; }
	.hcard-bottom { display: flex; justify-content: space-between; align-items: center; gap: 0.5rem; padding-top: 0.5rem; border-top: 1px dashed var(--glass-border); }
	.hcard-breakdown { display: flex; gap: 0.35rem; flex-wrap: wrap; }
	.btn-goto-mobile { background: var(--accent-soft); color: var(--accent); border: 1px solid rgba(59,130,246,0.3); border-radius: var(--radius-md); padding: 0.25rem 0.6rem; font-size: 0.75rem; font-weight: 700; cursor: pointer; white-space: nowrap; }

	@media (max-width: 900px) {
		.profile-page { gap: 0.5rem; }
		.profile-header { flex-direction: column; text-align: center; padding: 0.75rem 0.5rem; gap: 0.5rem; }
		.avatar-container { justify-content: center; }
		.profile-grid { grid-template-columns: 1fr !important; gap: 0.5rem; }
		.history-table-wrap { display: none !important; }
		.history-cards-mobile { display: flex !important; flex-direction: column; gap: 0.6rem; }
		.total-pts-badge { width: 100%; max-width: 240px; }
		.awards-grid { grid-template-columns: 1fr !important; }
	}

</style>

{#if showCropModal}
<div class="crop-modal-overlay">
	<div class="crop-modal-content glass animate-in">
		<h3 class="crop-modal-title">{$t("profile_crop_title")}</h3>
		
		<div class="canvas-wrapper">
			<canvas 
				bind:this={cropCanvasElement}
				width="300"
				height="300"
				on:mousedown={handleMouseDown}
				on:mousemove={handleMouseMove}
				on:mouseup={handleMouseUp}
				on:mouseleave={handleMouseUp}
				on:touchstart|preventDefault={handleTouchStart}
				on:touchmove|preventDefault={handleTouchMove}
				on:touchend={handleMouseUp}
				on:wheel|preventDefault={handleWheel}
				style="cursor: move;"
			></canvas>
		</div>
		
		<div class="crop-controls">
			<div class="control-group">
				<label for="zoom-slider">{$t("profile_crop_zoom")}</label>
				<input 
					type="range" 
					id="zoom-slider"
					min="0.5" 
					max="4" 
					step="0.05" 
					bind:value={cropZoom}
					on:input={drawCropCanvas}
				/>
			</div>
			
			<div class="control-group">
				<label>{$t("profile_crop_shape")}</label>
				<div class="shape-selector">
					<button 
						class="shape-btn" 
						class:active={selectedShape === 'circle'} 
						on:click={() => { selectedShape = 'circle'; drawCropCanvas(); }}
						type="button"
					>
						{$t("profile_crop_shape_circle")}
					</button>
					<button 
						class="shape-btn" 
						class:active={selectedShape === 'rounded'} 
						on:click={() => { selectedShape = 'rounded'; drawCropCanvas(); }}
						type="button"
					>
						⬜ {$t("profile_crop_shape_rounded")}
					</button>
					<button 
						class="shape-btn" 
						class:active={selectedShape === 'square'} 
						on:click={() => { selectedShape = 'square'; drawCropCanvas(); }}
						type="button"
					>
						⬛ {$t("profile_crop_shape_square")}
					</button>
				</div>
			</div>

			<div class="control-group">
				<label>{$t("profile_crop_bg")}</label>
				<div class="bg-color-selector">
					<button 
						class="color-btn transparent-btn" 
						class:active={bgColor === 'transparent'} 
						on:click={() => { bgColor = 'transparent'; drawCropCanvas(); }}
						type="button"
						title="{$t('profile_crop_bg_transparent')}"
					>
						🏁
					</button>
					<button 
						class="color-btn" 
						class:active={bgColor === '#ffffff'} 
						style="background-color: #ffffff;"
						on:click={() => { bgColor = '#ffffff'; drawCropCanvas(); }}
						type="button"
						title="{$t('profile_crop_bg_white')}"
					></button>
					<button 
						class="color-btn" 
						class:active={bgColor === '#000000'} 
						style="background-color: #000000;"
						on:click={() => { bgColor = '#000000'; drawCropCanvas(); }}
						type="button"
						title="{$t('profile_crop_bg_black')}"
					></button>
					<button 
						class="color-btn" 
						class:active={bgColor === '#3b82f6'} 
						style="background-color: #3b82f6;"
						on:click={() => { bgColor = '#3b82f6'; drawCropCanvas(); }}
						type="button"
						title="{$t('profile_crop_bg_blue')}"
					></button>
					<button 
						class="color-btn" 
						class:active={bgColor === '#1e293b'} 
						style="background-color: #1e293b;"
						on:click={() => { bgColor = '#1e293b'; drawCropCanvas(); }}
						type="button"
						title="{$t('profile_crop_bg_dark')}"
					></button>
					
					<label class="color-picker-label" title="{$t('profile_crop_bg_custom')}">
						🎨
						<input 
							type="color" 
							bind:value={bgColor} 
							on:input={drawCropCanvas}
							class="color-picker-input"
						/>
					</label>
				</div>
			</div>
			
			<div class="control-group">
				<label>{$t("profile_crop_change_image")}</label>
				<label class="shape-btn" style="cursor: pointer; width: 100%; display: flex; align-items: center; justify-content: center; gap: 0.5rem; box-sizing: border-box;">
					📁 {$t("profile_crop_choose_file")}
					<input 
						type="file" 
						accept="image/*" 
						on:change={handleAvatarChangeInModal} 
						style="display: none;" 
					/>
				</label>
			</div>
		</div>
		
		<div class="crop-actions">
			<button class="btn-secondary" on:click={() => showCropModal = false} type="button">{$t("info_btn_cancel")}</button>
			<button class="btn-primary" on:click={saveCroppedAvatar} type="button">{$t("profile_crop_btn_save")}</button>
		</div>
	</div>
</div>
{/if}

<Modal
	bind:show={showModal}
	title={modalTitle}
	message={modalMessage}
	type={modalType}
	onConfirm={modalConfirmCallback}
/>
