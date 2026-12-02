<script>
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { api } from '$lib/api';
	import { startTutorial } from '$lib/tutorialStore';
	import { eventName, t } from '$lib/i18nStore';
	import Icon from '$lib/components/Icon.svelte';
	import { furnitureIcon } from '$lib/roomLayout';

	let step = 1;
	let user = null;
	// The LAN is linked to LANCommander: the player's PC has to be set up before the games
	let preparationEnabled = false;
	
	// Step 1: Team
	let teamName = '';
	let existingTeams = [];
	let savingTeam = false;

	// Step 2: Map
	let layout = { seats: [], tables: [], furniture: [] };
	let allUsers = [];
	let selectedSeat = null;
	let savingSeat = false;

	// Map rendering
	const SEAT_SIZE = 50;
	let vbX = 0, vbY = 0, vbW = 900, vbH = 600;
	let isPanning = false;
	let panMoved = false;
	let panStart = { x: 0, y: 0 };
	let panVbStart = { x: 0, y: 0 };

	onMount(async () => {
		user = await api.get('/me');
		teamName = user.team_name || '';
		selectedSeat = user.seat_id;

		try { existingTeams = await api.get('/players/teams'); } catch {}
		
		try {
			const res = await api.get('/room/layout');
			layout = res.layout || { seats: [], tables: [], furniture: [] };
			if (!layout.tables) layout.tables = [];
			if (!layout.seats) layout.seats = [];
			if (!layout.furniture) layout.furniture = [];
		} catch {}

		try { allUsers = await api.get('/room/users'); } catch {}
		try { preparationEnabled = !!(await api.get('/lancommander/me')).enabled; } catch {}
	});

	async function saveTeam() {
		savingTeam = true;
		try {
			await api.put('/me/profile', { team_name: teamName });
			if (user) user.team_name = teamName;
			step = 2;
		} catch (e) {
			console.error(e);
		}
		savingTeam = false;
	}

	function skipTeam() {
		step = 2;
	}

	// `users` is passed by the template so a seat change re-renders it (Svelte 5 {@const})
	function getOccupant(seatId, users = allUsers) {
		return users.find(u => u.seat_id === seatId);
	}

	async function claimSeat(seatId) {
		if (savingSeat) return;
		savingSeat = true;
		try {
			await api.post('/room/assign-seat', { seat_id: seatId });
			selectedSeat = seatId;
			await refreshUsers();
			setTimeout(() => { step = 3; savingSeat = false; }, 600);
		} catch (e) {
			console.error(e);
			savingSeat = false;
		}
	}

	async function refreshUsers() {
		try { allUsers = await api.get('/room/users'); } catch {}
	}

	function skipSeat() {
		step = 3;
	}

	function finishWizard() {
		goto('/dashboard').then(() => {
			startTutorial();
		});
	}

	// Map Pan Logic
	function onWheel(e) {
		e.preventDefault();
		const svg = document.querySelector('.wizard-canvas');
		if (!svg) return;
		const pt = svg.createSVGPoint();
		pt.x = e.clientX; pt.y = e.clientY;
		const svgPt = pt.matrixTransform(svg.getScreenCTM().inverse());
		
		const factor = e.deltaY > 0 ? 1.12 : 0.88;
		const newW = Math.max(200, Math.min(3000, vbW * factor));
		const newH = Math.max(133, Math.min(2000, vbH * factor));
		const ratio = newW / vbW;
		vbX = svgPt.x - (svgPt.x - vbX) * ratio;
		vbY = svgPt.y - (svgPt.y - vbY) * ratio;
		vbW = newW;
		vbH = newH;
	}

	let panCache = null;
	let panLiveVb = null;
	function capturePanCache() {
		const svg = document.querySelector('.wizard-canvas');
		if (!svg) return null;
		const ctm = svg.getScreenCTM();
		if (!ctm || !ctm.a || !ctm.d) return null;
		return { svg, a: ctm.a, d: ctm.d };
	}

	function onPanStart(e) {
		if (e.button !== 0) return;
		isPanning = true;
		panStart = { x: e.clientX, y: e.clientY };
		panVbStart = { x: vbX, y: vbY };
		panLiveVb = null;
		panCache = capturePanCache();
		panMoved = false;
	}

	function onPanMove(e) {
		if (!isPanning) return;
		const rawDx = e.clientX - panStart.x;
		const rawDy = e.clientY - panStart.y;
		if (Math.abs(rawDx) > 3 || Math.abs(rawDy) > 3) panMoved = true;
		const cache = panCache || (panCache = capturePanCache());
		if (!cache) return;
		const nx = panVbStart.x - rawDx / cache.a;
		const ny = panVbStart.y - rawDy / cache.d;
		panLiveVb = { x: nx, y: ny };
		cache.svg.setAttribute('viewBox', `${nx} ${ny} ${vbW} ${vbH}`);
	}

	function onMouseUp() {
		if (panLiveVb) { vbX = panLiveVb.x; vbY = panLiveVb.y; panLiveVb = null; }
		panCache = null;
		isPanning = false;
	}
</script>

<div class="welcome-wizard">
	<div class="wizard-header">
		<h1 class="title-premium">{$t('welcome_event_title', { event: $eventName })}</h1>
		<div class="steps-indicator">
			<div class="step-dot {step >= 1 ? 'active' : ''}">1</div>
			<div class="step-line {step >= 2 ? 'active' : ''}"></div>
			<div class="step-dot {step >= 2 ? 'active' : ''}">2</div>
			<div class="step-line {step >= 3 ? 'active' : ''}"></div>
			<div class="step-dot {step >= 3 ? 'active' : ''}">3</div>
		</div>
	</div>

	<div class="wizard-content glass animate-in {step === 2 ? 'wide' : ''}">
		{#if step === 1}
			<div class="step-panel">
				<h2>{$t("welcome_step1_title")}</h2>
				<p class="text-dim text-sm mb-4">{$t("welcome_step1_desc")}</p>
				
				<div class="input-group">
					<input 
						type="text" class="input-lg" placeholder={$t("welcome_team_placeholder")}
						bind:value={teamName}
						on:keydown={(e) => e.key === 'Enter' && saveTeam()}
					/>
				</div>

				{#if existingTeams.length > 0}
					<div class="existing-teams-wrap">
						<span class="existing-teams-label">{$t("welcome_team_join_existing")}</span>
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

				<div class="team-welcome-tip" style="margin-top: 1rem; padding: 0.7rem 0.9rem; border-radius: var(--radius-md); background: rgba(59,130,246,0.08); border: 1px solid rgba(59,130,246,0.2); font-size: 0.75rem; color: var(--text-dim); text-align: left; line-height: 1.45;">
					💡 <strong>{$t('welcome_team_tip_title')}</strong> {$t('welcome_team_tip_body')}
				</div>

				<div class="wizard-actions">
					<button class="btn-link" on:click={skipTeam}>{$t("welcome_btn_skip_step")}</button>
					<button class="btn-primary" on:click={saveTeam} disabled={savingTeam}>{$t("welcome_btn_next")}</button>
				</div>
			</div>

		{:else if step === 2}
			<div class="step-panel step-map">
				<h2>{$t("welcome_step2_title")}</h2>
				<p class="text-dim text-sm mb-2">{$t("welcome_step2_desc")}</p>
				
				<div class="map-container" on:mouseleave={onMouseUp} on:mouseup={onMouseUp} role="presentation">
					<!-- svelte-ignore a11y-no-static-element-interactions -->
					<svg 
						viewBox="{vbX} {vbY} {vbW} {vbH}" 
						class="wizard-canvas"
						class:panning={isPanning && panMoved}
						on:mousemove={onPanMove}
						on:mousedown={onPanStart}
						on:wheel|preventDefault={onWheel}
					>
						<defs>
							<pattern id="grid-wiz" width="40" height="40" patternUnits="userSpaceOnUse">
								<path d="M 40 0 L 0 0 0 40" fill="none" stroke="var(--map-grid-stroke)" stroke-width="1"/>
							</pattern>
						</defs>
						<rect width="100%" height="100%" fill="url(#grid-wiz)"/>

						{#each layout.tables as table}
							{@const cx = table.x + table.w / 2}
							{@const cy = table.y + table.h / 2}
							<g transform="rotate({table.rotation || 0}, {cx}, {cy})">
								<rect x={table.x} y={table.y} width={table.w} height={table.h} rx="8" fill="var(--map-table-fill)" stroke="var(--map-table-stroke)"/>
								<text x={cx} y={cy + 5} text-anchor="middle" fill="var(--text-dim)" font-size="14" font-weight="bold">{table.label}</text>
							</g>
						{/each}

						{#each layout.furniture as furn}
							{@const fcx = furn.x + furn.w / 2}
							{@const fcy = furn.y + furn.h / 2}
							<g transform="rotate({furn.rotation || 0}, {fcx}, {fcy})">
								<rect x={furn.x} y={furn.y} width={furn.w} height={furn.h} rx="6" fill="var(--map-table-fill)" stroke="var(--map-table-stroke)"/>
								<foreignObject x={fcx - 8} y={fcy - 18} width="16" height="16" style="pointer-events:none;color:var(--text-dim)"><Icon name={furnitureIcon(furn)} size={16} /></foreignObject>
								<text x={fcx} y={fcy + 12} text-anchor="middle" fill="var(--text-dim)" font-size="10">{furn.label}</text>
							</g>
						{/each}

						{#each layout.seats as seat}
							{@const occupant = getOccupant(seat.id, allUsers)}
							{@const isMine = selectedSeat === seat.id}
							{@const isOccupied = !!occupant}
							{@const isTeammate = !isMine && isOccupied && user?.team_name && occupant.team_name === user.team_name}
							{@const scx = seat.x + SEAT_SIZE / 2}
							{@const scy = seat.y + SEAT_SIZE / 2}
							<!-- svelte-ignore a11y-no-static-element-interactions -->
							<g 
								transform="rotate({seat.rotation || 0}, {scx}, {scy})"
								on:click={() => {
									if (panMoved || isOccupied) return;
									claimSeat(seat.id);
								}}
								style="cursor: {isOccupied && !isMine ? 'not-allowed' : 'pointer'}"
							>
								<rect x={seat.x} y={seat.y} width={SEAT_SIZE} height={SEAT_SIZE} rx="8" 
									fill={isMine ? 'var(--map-seat-mine-fill)' : isTeammate ? 'var(--map-seat-teammate-fill)' : isOccupied ? 'var(--map-seat-occupied-fill)' : 'var(--map-seat-drop-fill)'} 
									stroke={isMine ? 'var(--accent)' : isTeammate ? 'var(--map-seat-teammate-stroke)' : isOccupied ? 'var(--map-seat-occupied-stroke)' : 'var(--map-seat-drop-stroke)'}
									stroke-width={isMine || isTeammate ? "2" : "1"}
								/>
								<text x={scx} y={seat.y + 13} text-anchor="middle" fill={isMine ? "var(--map-seat-player-fill)" : "var(--text-dim)"} font-size="10" font-weight="bold">{seat.id}</text>
								{#if occupant}
									<text x={scx} y={seat.y + 28} text-anchor="middle" fill="var(--map-seat-player-fill)" font-size="10" font-weight="bold"
										textLength={occupant.username.length > 6 ? 44 : null}
										lengthAdjust="spacingAndGlyphs"
									>{occupant.username}</text>
									{#if occupant.team_name}
										<text x={scx} y={seat.y + 39} text-anchor="middle" fill="var(--accent)" font-size="7" opacity="0.8"
											textLength={occupant.team_name.length > 8 ? 42 : null}
											lengthAdjust="spacingAndGlyphs"
										>{occupant.team_name}</text>
									{/if}
								{:else}
									<text x={scx} y={seat.y + 32} text-anchor="middle" fill="var(--map-seat-drop-stroke)" font-size="10" font-weight="bold">{$t("welcome_seat_free")}</text>
								{/if}
							</g>
						{/each}
					</svg>
				</div>

				<div class="wizard-actions">
					<button class="btn-link" on:click={skipSeat}>{$t("welcome_btn_skip_step")}</button>
					<button class="btn-primary" on:click={skipSeat}>{$t("welcome_seat_btn_continue")}</button>
				</div>
			</div>

		{:else if step === 3}
			<div class="step-panel tutorial-panel" style="text-align: center;">
				<h2 style="font-size: 2rem; margin-bottom: 1rem;">{$t("welcome_step3_title")}</h2>
				<p class="text-dim mb-6" style="font-size: 1.1rem;">
					{$t("welcome_step3_desc")}
				</p>

				{#if preparationEnabled}
					<div class="prep-card">
						<span class="prep-icon"><Icon name="monitor" size={20} /></span>
						<div class="prep-text">
							<strong>{$t('welcome_prep_title')}</strong>
							<span>{$t('welcome_prep_desc')}</span>
						</div>
						<button class="btn-primary" on:click={() => goto('/dashboard/preparation')}>
							<Icon name="download" size={16} /> {$t('welcome_prep_btn')}
						</button>
					</div>
				{/if}

				<div class="wizard-actions mt-6" style="justify-content: center;">
					<button class="{preparationEnabled ? 'btn-secondary' : 'btn-primary'} btn-large" style="max-width: 300px;" on:click={finishWizard}>
						<Icon name="play" size={18} /> {$t("welcome_btn_guided")}
					</button>
				</div>
				<div style="margin-top: 1rem;">
					<button class="btn-link text-dim" on:click={() => goto('/dashboard')}>
						{$t("welcome_btn_skip")}
					</button>
				</div>
			</div>
		{/if}
	</div>
</div>

<style>
	.welcome-wizard { display: flex; flex-direction: column; align-items: center; justify-content: center; min-height: 80vh; padding: 2rem; }
	.wizard-header { text-align: center; margin-bottom: 2rem; }
	.steps-indicator { display: flex; align-items: center; justify-content: center; gap: 0.5rem; margin-top: 1rem; }
	.step-dot { width: 32px; height: 32px; border-radius: 50%; background: var(--bg-tertiary); color: var(--text-dim); display: flex; align-items: center; justify-content: center; font-weight: 800; border: 2px solid var(--glass-border); transition: all 0.3s; }
	.step-dot.active { background: var(--accent-solid); color: white; border-color: var(--accent-solid); }
	.step-line { width: 50px; height: 4px; background: var(--glass-border); border-radius: 2px; transition: all 0.3s; }
	.step-line.active { background: var(--accent); }

	.wizard-content { width: 100%; max-width: 600px; padding: 2.5rem; border-radius: var(--radius-lg); transition: max-width 0.3s ease; }
	.wizard-content.wide { max-width: 900px; }
	
	.step-panel h2 { margin-bottom: 0.5rem; font-size: 1.5rem; font-weight: 800; }
	.input-lg { width: 100%; padding: 1rem; background: var(--input-bg); border: 1px solid var(--glass-border); border-radius: var(--radius-md); color: var(--input-color); font-size: 1.1rem; margin-bottom: 1.5rem; }
	.input-lg:focus { outline: none; border-color: var(--accent); box-shadow: 0 0 0 2px var(--focus-ring); }
	
	.existing-teams-wrap { margin-bottom: 1.5rem; display: flex; flex-direction: column; gap: 0.5rem; }
	.existing-teams-label { font-size: 0.8rem; color: var(--text-dim); }
	.existing-teams-list { display: flex; flex-wrap: wrap; gap: 0.5rem; }
	.btn-team-select {
		padding: 0.4rem 0.8rem; font-size: 0.8rem; border-radius: var(--radius-md);
		border: 1px solid var(--glass-border); background: var(--surface-raised);
		color: var(--text-dim); cursor: pointer; transition: all 0.2s; display: inline-flex; align-items: center; gap: 0.3rem;
	}
	.btn-team-select:hover { border-color: var(--accent); color: var(--text-main); }
	.btn-team-select.active { background: var(--accent-solid); border-color: var(--accent-solid); color: white; box-shadow: var(--btn-inset); }

	.wizard-actions { display: flex; justify-content: space-between; align-items: center; margin-top: 1.5rem; }
	.btn-large { padding: 1rem 2rem; font-size: 1.1rem; width: 100%; display: inline-flex; align-items: center; justify-content: center; gap: 0.5rem; }

	.prep-card { display: flex; align-items: center; gap: 0.9rem; flex-wrap: wrap; text-align: left; padding: 1rem 1.1rem; border: 1px solid var(--accent); border-radius: var(--radius-lg); background: var(--accent-soft); margin-bottom: 0.5rem; }
	.prep-icon { flex-shrink: 0; width: 40px; height: 40px; border-radius: var(--radius-md); display: inline-flex; align-items: center; justify-content: center; background: var(--surface-raised); color: var(--accent); }
	.prep-text { flex: 1 1 14rem; display: flex; flex-direction: column; gap: 0.2rem; min-width: 0; }
	.prep-text strong { color: var(--text-main); }
	.prep-text span { font-size: 0.88rem; color: var(--text-dim); line-height: 1.45; }
	.prep-card .btn-primary { display: inline-flex; align-items: center; gap: 0.4rem; flex: 1 1 auto; justify-content: center; }

	.btn-link {
		background: transparent;
		border: 1px solid transparent;
		color: var(--text-dim);
		padding: 0.55rem 1.2rem;
		font-size: 0.9rem;
		font-weight: 600;
		border-radius: var(--radius-md);
		cursor: pointer;
		transition: all 0.2s;
	}
	.btn-link:hover {
		color: var(--text-main);
		background: var(--hover-tint);
		border-color: var(--glass-border);
	}

	/* Map step */
	.step-map { width: 100%; }
	.map-container { height: 450px; border-radius: var(--radius-lg); background: var(--map-canvas-bg); border: 1px solid var(--glass-border); overflow: hidden; position: relative; cursor: grab; }
	.map-container:active { cursor: grabbing; }
	.wizard-canvas { width: 100%; height: 100%; user-select: none; }
	.wizard-canvas.panning .seat-group { pointer-events: none; }

	/* Tutorial step removed static grid styles */

	@media (max-width: 640px) {
		.welcome-wizard { padding: 1rem; min-height: auto; }
		.wizard-content { padding: 1.25rem; }
		.map-container { height: 320px; }
	}
	@media (min-width: 768px) {
		.wizard-content { padding: 3rem; }
	}
</style>
