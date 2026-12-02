<script>
	import { t, initI18n } from '$lib/i18nStore';
	import Icon from '$lib/components/Icon.svelte';
	import { furnitureIcon } from '$lib/roomLayout';
	import { initTheme } from '$lib/theme';
	import { get } from 'svelte/store';
	import { onMount, onDestroy } from 'svelte';
	import { wsMessageStore } from '$lib/ws';
	import { connectWS } from '$lib/ws';
	import { API_URL, resolveMediaUrl } from '$lib/config';
	import { formatPoints } from '$lib/utils';
	import { renderMarkdown } from '$lib/markdown';
	import SpectatorMatches from './SpectatorMatches.svelte';

	const VIEWS = ['leaderboard', 'teams', 'map', 'bracket', 'matches', 'info'];
	// Views whose content can be taller than the screen: it scrolls slowly, then the next view comes
	const SCROLL_VIEWS = ['leaderboard', 'teams', 'bracket', 'matches', 'info'];
	const FIT_VIEWS = ['leaderboard', 'teams', 'matches', 'info'];
	let currentIdx = 0;
	let paused = false;
	let data = { leaderboard: [], event_name: 'Alanbix LAN' };
	let teamLeaderboard = [];
	let roomLayout = { seats: [], tables: [] };
	let allUsers = [];
	let tournaments = [];
	let games = [];
	let participants = [];
	let specTeams = [];
	let spectatorInfo = '';
	let toPlay = []; // the matches the players are called to now, with their server when they have one
	let slideTimeout;
	let bracketScrollTimeout;
	let viewportHeight = 0;
	let contentHeight = 0;
	let translateY = 0;
	let isAnimating = false;
	let scrollDuration = 0;
	let hasStartedScrollForCurrent = false;
	// Content height the scroll decision was based on: data that arrives later changes it
	let decidedHeight = -1;
	let lastView = '';
	let lastTourneyIdx = -1;
	let transClass = 'slide-in';

	async function fetchPublic(path) {
		const res = await fetch(`${API_URL}${path}`);
		if (!res.ok) return null;
		return res.json();
	}

	async function refreshData() {
		try {
			const stats = await fetchPublic('/dashboard/stats');
			if (stats) {
				data.leaderboard = stats.leaderboard || [];
				data.event_name = stats.event_name || 'Alanbix LAN';
			}
			const t = await fetchPublic('/tournaments');
			if (t) tournaments = t;
			const tl = await fetchPublic('/dashboard/team-leaderboard');
			if (tl) teamLeaderboard = tl;
			const layout = await fetchPublic('/room/layout');
			if (layout) {
				roomLayout = layout.layout || { seats: [], tables: [], furniture: [] };
				if (!roomLayout.tables) roomLayout.tables = [];
				if (!roomLayout.seats) roomLayout.seats = [];
				if (!roomLayout.furniture) roomLayout.furniture = [];
			}
			const users = await fetchPublic('/room/users');
			if (users) allUsers = users;
			try { games = (await fetchPublic('/tournaments/games')) || []; } catch { games = []; }
			// Load participants for all active tournaments (RUNNING + DONE)
			let allParticipants = [];
			for (const run of tournaments.filter(t => t.status === 'RUNNING' || t.status === 'DONE')) {
				try {
					const p = (await fetchPublic(`/tournaments/${run.id}/participants`)) || [];
					allParticipants = [...allParticipants, ...p];
				} catch {}
			}
			participants = allParticipants;
			// Load teams for running tournaments (for bracket name resolution)
			let allTeams = [];
			for (const run of tournaments.filter(t => t.status === 'RUNNING' || t.status === 'DONE')) {
				try {
					const t = (await fetchPublic(`/tournaments/${run.id}/teams`)) || [];
					allTeams = [...allTeams, ...t];
				} catch {}
			}
			specTeams = allTeams;
			try { toPlay = (await fetchPublic('/dashboard/matches-to-play'))?.matches || []; } catch { toPlay = []; }
			// Fetch info page content for spectator
			try {
				const info = await fetchPublic('/dashboard/info');
				if (info) spectatorInfo = info.spectator_content || '';
			} catch {}
		} catch (e) { console.error(e); }
	}

	function getOccupant(seatId, usersList) {
		return usersList.find(u => u.seat_id === seatId);
	}

	function getPlayerName(userId) {
		if (userId === 0) return 'TBD';
		// Check team_map for negative IDs (team bracket)
		if (userId < 0) {
			// Primary: config._team_map
			const tmName = runningTournament?.config?._team_map?.[String(userId)];
			if (tmName) return tmName;
			// Fallback: live teams data
			const team = specTeams.find(t => t.id === Math.abs(userId));
			if (team) return team.name;
			return get(t)('spec_team_fallback', { num: Math.abs(userId) });
		}
		const p = participants.find(pp => pp.user_id === userId);
		return p ? p.username : `#${userId}`;
	}

	function getRounds(bracket) {
		if (!bracket || !Array.isArray(bracket)) return [];
		const rounds = {};
		bracket.forEach(m => { if (!rounds[m.id.r]) rounds[m.id.r] = []; rounds[m.id.r].push(m); });
		return Object.keys(rounds).sort((a,b) => a-b).map(k => rounds[k]);
	}

	function getFFAMatchRank(match, scoreIndex, lowerIsBetter) {
		const score = match.score?.[scoreIndex];
		if (!score || score <= 0) return null;
		const validScores = [...match.score].filter(s => s > 0).sort((a, b) => lowerIsBetter ? a - b : b - a);
		let rank = 1;
		let prevScore = validScores[0];
		for (let i = 0; i < validScores.length; i++) {
			if (validScores[i] !== prevScore) { rank++; prevScore = validScores[i]; }
			if (validScores[i] === score) return rank;
		}
		return null;
	}

	function viewHasData(viewName) {
		switch (viewName) {
			case 'leaderboard': return data.leaderboard.length > 0;
			case 'teams': return teamLeaderboard.length > 0;
			case 'map': return roomLayout.seats.length > 0;
			case 'bracket': return runningTournaments.length > 0;
			case 'matches': return toPlay.length > 0;
			case 'info': return spectatorInfo.length > 0;
			default: return true;
		}
	}

	function nextView() {
		transClass = '';
		setTimeout(() => {
			// If on bracket with multiple tournaments, cycle tournament first
			if (VIEWS[currentIdx] === 'bracket' && runningTournaments.length > 1) {
				if (bracketTourneyIdx < runningTournaments.length - 1) {
					bracketTourneyIdx++;
					transClass = 'slide-in';
					return;
				} else {
					bracketTourneyIdx = 0;
				}
			}
			let attempts = 0;
			do {
				currentIdx = (currentIdx + 1) % VIEWS.length;
				attempts++;
			} while (!viewHasData(VIEWS[currentIdx]) && attempts < VIEWS.length);
			transClass = 'slide-in';
			if (VIEWS[currentIdx] === 'leaderboard') refreshData();
		}, 50);
	}

	function prevView() {
		transClass = '';
		setTimeout(() => {
			let attempts = 0;
			do {
				currentIdx = (currentIdx - 1 + VIEWS.length) % VIEWS.length;
				attempts++;
			} while (!viewHasData(VIEWS[currentIdx]) && attempts < VIEWS.length);
			transClass = 'slide-in';
		}, 50);
	}

	function handleKey(e) {
		if (e.key === 'ArrowRight') nextView();
		else if (e.key === 'ArrowLeft') prevView();
		else if (e.key === ' ') { e.preventDefault(); paused = !paused; }
	}

	onMount(async () => {
		// Apply theme
		initTheme();

		await initI18n();

		connectWS();
		refreshData();

		startSlideshow(12000);

		let refreshDebounceTimer = null;
		let isRefreshing = false;
		let pendingRefresh = false;

		function scheduleRefreshData() {
			if (refreshDebounceTimer) clearTimeout(refreshDebounceTimer);
			refreshDebounceTimer = setTimeout(async () => {
				if (isRefreshing) {
					pendingRefresh = true;
					return;
				}
				isRefreshing = true;
				try {
					await refreshData();
				} finally {
					isRefreshing = false;
					if (pendingRefresh) {
						pendingRefresh = false;
						scheduleRefreshData();
					}
				}
			}, 300);
		}

		const relevantTypes = [
			'tournament_created', 'tournament_updated', 'tournament_deleted',
			'tournament_started', 'tournament_closed', 'tournament_reopened',
			'score_updated', 'ffa_advanced', 'ffa_rolled_back',
			'participant_joined', 'participant_left',
			'room_updated', 'users_updated', 'teams_updated', 'games_updated',
			'config_updated', 'knockout_started', 'lancommander_servers_updated'
		];

		const unsubscribe = wsMessageStore.subscribe(msg => {
			if (msg && msg.type && relevantTypes.includes(msg.type)) {
				scheduleRefreshData();
			}
		});

		return () => {
			if (refreshDebounceTimer) clearTimeout(refreshDebounceTimer);
			clearTimeout(slideTimeout);
			clearTimeout(bracketScrollTimeout);
			unsubscribe();
		};
	});

	$: currentView = VIEWS[currentIdx];
	$: runningTournaments = tournaments.filter(t => t.status === 'RUNNING' || t.status === 'DONE');
	let bracketTourneyIdx = 0;
	$: if (runningTournaments.length > 0 && bracketTourneyIdx >= runningTournaments.length) bracketTourneyIdx = 0;
	$: runningTournament = runningTournaments.length > 0 ? runningTournaments[bracketTourneyIdx] : null;
	$: bracketRounds = runningTournament ? getRounds(runningTournament.config?.stage === 'knockout' ? (runningTournament.bracket || []).filter(m => m.id.s < 100) : runningTournament.bracket) : [];
	$: bracketType = runningTournament?.config?.bracket_type || 'single_elim';
	$: specLowerIsBetter = runningTournament?.config?.lower_score_is_better || false;
	
	$: wbRounds = bracketType === 'double_elim' ? getRounds((runningTournament?.bracket || []).filter(m => m.id.s === 1)) : bracketRounds;
	$: lbRoundsRaw = bracketType === 'double_elim' ? getRounds((runningTournament?.bracket || []).filter(m => m.id.s === 2)) : [];
	$: lbRounds = lbRoundsRaw.map((roundMatches, ri) => {
		const hasVisible = roundMatches.some(m => {
			const isBye = m.p[0] === 0 && m.p[1] === 0;
			const s0 = m.score?.[0] ?? null, s1 = m.score?.[1] ?? null;
			const isAutoWin = (m.p[0] === 0 || m.p[1] === 0) && (s0 > 0 || s1 > 0);
			return !isBye && !isAutoWin;
		});
		return hasVisible ? { matches: roundMatches, originalIndex: ri } : null;
	}).filter(Boolean);
	$: runningGame = runningTournament ? games.find(g => g.id === runningTournament.game_id) : null;
	$: rrGroups = (() => {
		if (bracketType !== 'round_robin' || !runningTournament) return [];
		const groups = {};
		(runningTournament.bracket || []).forEach(m => {
			const g = m.id.s >= 100 ? m.id.s - 100 : m.id.s;
			if (!groups[g]) groups[g] = [];
			groups[g].push(m);
		});
		return Object.keys(groups).sort((a,b) => a-b).map(k => ({
			id: k,
			rounds: getRounds(groups[k])
		}));
	})();
	$: occupiedSeats = roomLayout.seats.filter(s => getOccupant(s.id, allUsers)).length;
	$: totalSeats = roomLayout.seats.length;
	$: mapViewBox = (() => {
		const items = [...(roomLayout.seats || []).map(s => ({ x: s.x, y: s.y, w: 50, h: 50 })),
			...(roomLayout.tables || []).map(t => ({ x: t.x, y: t.y, w: t.w, h: t.h })),
			...(roomLayout.furniture || []).map(f => ({ x: f.x, y: f.y, w: f.w, h: f.h }))];
		if (items.length === 0) return '0 0 900 600';
		const pad = 15;
		const minX = Math.min(...items.map(i => i.x)) - pad;
		const minY = Math.min(...items.map(i => i.y)) - pad;
		const maxX = Math.max(...items.map(i => i.x + i.w)) + pad;
		const maxY = Math.max(...items.map(i => i.y + i.h)) + pad;
		return `${minX} ${minY} ${maxX - minX} ${maxY - minY}`;
	})();

	// Progress bar under the header: shows how long before the next screen
	let progressKey = 0, progressMs = 0;
	function startSlideshow(delay = 12000) {
		clearTimeout(slideTimeout);
		if (paused) return;
		progressMs = delay; progressKey += 1;
		slideTimeout = setTimeout(() => {
			nextView();
		}, delay);
	}

	function measureScroll() {
		const frame = document.querySelector('.spec-content .spec-bracket-viewport, .spec-content .spec-scroll-viewport');
		const content = frame?.querySelector(':scope > .spec-bracket-content, :scope > .spec-scroll-content');
		return { frame: frame ? frame.clientHeight : 0, content: content ? content.clientHeight : 0 };
	}

	function handleAutoScroll() {
		clearTimeout(bracketScrollTimeout);
		clearTimeout(slideTimeout);

		if (!SCROLL_VIEWS.includes(currentView)) return;

		// Wait a small delay for the DOM to render, then measure the frame and its content directly:
		// the bound heights can be stale (the bracket frame is the same element from one tournament to the next)
		bracketScrollTimeout = setTimeout(() => {
			const { frame, content } = measureScroll();
			console.log('[AutoScroll] content:', content, 'frame:', frame);
			if (frame > 0 && content > frame + 10) {
				if (hasStartedScrollForCurrent) return;
				hasStartedScrollForCurrent = true;
				decidedHeight = content;

				const overflowY = content - frame;
				// Scroll at 35px per second for incredibly smooth reading speed
				scrollDuration = Math.max(3, overflowY / 35);
				console.log('[AutoScroll] Starting scroll, duration:', scrollDuration, 'overflowY:', overflowY);
				
				// Initial wait: 3 seconds to read the top matches
				bracketScrollTimeout = setTimeout(() => {
					isAnimating = true;
					translateY = -overflowY;

					// Wait for scroll to complete + 3 seconds to read the bottom matches
					const totalWait = (scrollDuration * 1000) + 3000;
					bracketScrollTimeout = setTimeout(() => {
						nextView();
					}, totalWait);
				}, 3000);
			} else {
				if (hasStartedScrollForCurrent) return;
				hasStartedScrollForCurrent = true;
				decidedHeight = content;
				console.log('[AutoScroll] Content fits. Scheduling normal slide transition.');
				// If it fits, just schedule the normal slide duration (12 seconds)
				startSlideshow(12000);
			}
		}, 450);
	}

	$: scrollStyle = `transform: translateY(${translateY}px) translateZ(0); transition: ${isAnimating ? 'transform ' + scrollDuration + 's linear' : 'none'};`;

	// Reactive slideshow scheduler
	$: if (currentView !== undefined || bracketTourneyIdx !== undefined || paused !== undefined || contentHeight !== undefined || viewportHeight !== undefined) {
		if (!paused) {
			if (SCROLL_VIEWS.includes(currentView)) {
				if (currentView !== lastView || bracketTourneyIdx !== lastTourneyIdx) {
					// Reset scroll state on tournament or view change; the new view measures itself again
					hasStartedScrollForCurrent = false;
					translateY = 0;
					isAnimating = false;
					scrollDuration = 0;
					decidedHeight = -1;
					clearTimeout(bracketScrollTimeout);
					clearTimeout(slideTimeout);
					lastView = currentView;
					lastTourneyIdx = bracketTourneyIdx;
					console.log('[AutoScroll] View/tournament changed, resetting scroll state.');
				}
				// The list may load after the first measure: decide again while the scroll has not started
				if (hasStartedScrollForCurrent && !isAnimating && Math.abs(contentHeight - decidedHeight) > 10) {
					hasStartedScrollForCurrent = false;
				}
				if (!hasStartedScrollForCurrent) {
					handleAutoScroll();
				}
			} else {
				hasStartedScrollForCurrent = false;
				translateY = 0;
				isAnimating = false;
				scrollDuration = 0;
				clearTimeout(bracketScrollTimeout);
				startSlideshow(12000);
				lastView = currentView;
				lastTourneyIdx = bracketTourneyIdx;
			}
		} else {
			clearTimeout(slideTimeout);
			clearTimeout(bracketScrollTimeout);
		}
	}
</script>

<svelte:window on:keydown={handleKey} />

<div class="spectator-mode" class:bracket-active={currentView === 'bracket' && runningGame?.image_url}>
	{#if currentView === 'bracket' && runningGame?.image_url}
		<div class="game-fullscreen-bg" style="background-image: url({resolveMediaUrl(runningGame.image_url)})"></div>
		<div class="game-fullscreen-vignette"></div>
	{/if}
	<div class="spec-header">
		<h2 class="spec-event">{data.event_name}</h2>
		<div class="spec-nav">
			{#each VIEWS as v, i}
				<span class="nav-dot {currentIdx === i ? 'active' : ''}" on:click={() => { currentIdx = i; transClass = 'slide-in'; }}></span>
			{/each}
			{#if paused}<span class="pause-badge">⏸ {$t('spec_pause_badge')}</span>{/if}
		</div>
		{#if !paused && progressMs}
			{#key progressKey}<div class="spec-progress" style="animation-duration: {progressMs}ms"></div>{/key}
		{/if}
	</div>

	<div class="spec-content {transClass}" class:fit-view={FIT_VIEWS.includes(currentView)}>
		{#if currentView === 'leaderboard'}
			<div class="spec-view spec-view-fit">
				<h1 class="spec-title">{$t("spec_tab_general")}</h1>
				<div class="spec-scroll-viewport" bind:clientHeight={viewportHeight}>
				<div class="spec-scroll-content" bind:clientHeight={contentHeight} style={scrollStyle}>
				<div class="spec-lb">
					{#each data.leaderboard as entry, i}
						<div class="spec-row {entry.rank && entry.rank <= 3 ? 'spec-top' : ''}">
							<span class="spec-rank {entry.rank === 1 ? 'gold' : entry.rank === 2 ? 'silver' : entry.rank === 3 ? 'bronze' : ''}">{entry.rank || '—'}</span>
							{#if entry.avatar_url}
								<div class="spec-avatar avatar-shape-{entry.avatar_shape || 'circle'}"><img src={entry.avatar_url} alt="" /></div>
							{:else}
								<div class="spec-avatar avatar-shape-{entry.avatar_shape || 'circle'}">{entry.username[0].toUpperCase()}</div>
							{/if}
							<span class="spec-name">{entry.username}</span>
							{#if entry.team_name}<span class="spec-team">{entry.team_name}</span>{/if}
							<span class="spec-pts">{formatPoints(entry.points)} {$t('common_pts')}</span>
						</div>
					{:else}
						<p class="spec-empty">{$t("spec_empty_leaderboard")}</p>
					{/each}
				</div>
				</div>
				</div>
			</div>

		{:else if currentView === 'teams'}
			<div class="spec-view spec-view-fit">
				<h1 class="spec-title">{$t("spec_tab_teams")}</h1>
				<div class="spec-scroll-viewport" bind:clientHeight={viewportHeight}>
				<div class="spec-scroll-content" bind:clientHeight={contentHeight} style={scrollStyle}>
				<div class="spec-lb">
					{#each teamLeaderboard as team, i}
						<div class="spec-row {team.rank && team.rank <= 3 ? 'spec-top' : ''}">
							<span class="spec-rank {team.rank === 1 ? 'gold' : team.rank === 2 ? 'silver' : team.rank === 3 ? 'bronze' : ''}">{team.rank || '—'}</span>
							<span class="spec-name">{team.team_name}</span>
							<span class="spec-members">{$t("spec_players_count", { count: team.member_count })}</span>
							<span class="spec-pts">{formatPoints(team.score)} {$t('common_pts')}</span>
						</div>
					{:else}
						<p class="spec-empty">{$t("spec_empty_teams")}</p>
					{/each}
				</div>
				</div>
				</div>
			</div>

		{:else if currentView === 'map'}
			<div class="spec-view map-view">
				<h1 class="spec-title">{$t("spec_tab_map")}</h1>
				<div class="spec-map-wrap">
					<svg viewBox={mapViewBox} class="spec-map">
						<defs>
							<pattern id="spec-grid" width="40" height="40" patternUnits="userSpaceOnUse">
								<path d="M 40 0 L 0 0 0 40" fill="none" stroke="var(--map-grid-stroke)" stroke-width="1"/>
							</pattern>
						</defs>
						<rect width="100%" height="100%" fill="url(#spec-grid)"/>
						{#each roomLayout.tables as table}
							{@const cx = table.x + table.w / 2}
							{@const cy = table.y + table.h / 2}
							<g transform="rotate({table.rotation || 0}, {cx}, {cy})">
								<rect x={table.x} y={table.y} width={table.w} height={table.h} rx="6" fill="var(--map-table-fill)" stroke="var(--map-table-stroke)" stroke-width="1.5"/>
								<text x={cx} y={cy + 4} text-anchor="middle" fill="var(--text-muted)" font-size="12" font-weight="700">{table.label}</text>
							</g>
						{/each}
						{#each (roomLayout.furniture || []) as furn}
							{@const fcx = furn.x + furn.w / 2}
							{@const fcy = furn.y + furn.h / 2}
							<g transform="rotate({furn.rotation || 0}, {fcx}, {fcy})">
								<rect x={furn.x} y={furn.y} width={furn.w} height={furn.h} rx="5"
									fill="rgba(245,158,11,0.1)" stroke="rgba(245,158,11,0.4)" stroke-width="1.5" stroke-dasharray="5 2"/>
								<foreignObject x={furn.x} y={furn.y} width={furn.w} height={furn.h} style="pointer-events:none">
									<div style="display:flex;flex-direction:column;align-items:center;justify-content:center;width:100%;height:100%;line-height:1.1;">
										<span style="display:inline-flex;color:#f59e0b;"><Icon name={furnitureIcon(furn)} size={furn.h <= 40 ? 16 : 24} /></span>
										<span style="font-size: {furn.h <= 40 ? '10px' : '12px'};font-weight:700;color:#f59e0b;margin-top:2px;text-align:center;word-break:break-all;padding:0 4px;">{furn.label}</span>
									</div>
								</foreignObject>
							</g>
						{/each}
						{#each roomLayout.seats as seat}
						{@const occ = getOccupant(seat.id, allUsers)}
						{@const scx = seat.x + 25}
						{@const scy = seat.y + 25}
						<g transform="rotate({seat.rotation || 0}, {scx}, {scy})">
							<clipPath id="spec-clip-{seat.id}">
								<rect x={seat.x + 2} y={seat.y} width="46" height="50"/>
							</clipPath>
							<rect x={seat.x} y={seat.y} width="50" height="50" rx="6"
								fill={occ ? 'var(--map-seat-mine-fill)' : 'var(--map-seat-fill)'}
								stroke={occ ? 'var(--accent)' : 'var(--map-seat-stroke)'} stroke-width="1.5"/>
							<g clip-path="url(#spec-clip-{seat.id})">
								{#if occ}
									{#if occ.avatar_url}
										<text x={scx} y={seat.y + 9} text-anchor="middle" fill="var(--text-muted)" font-size="5" font-weight="800">{seat.id}</text>
										<clipPath id="spec-avatar-clip-{seat.id}">
											{#if occ.avatar_shape === 'rounded'}
												<rect x={scx - 9} y={seat.y + 11} width="18" height="18" rx="3" ry="3" />
											{:else if occ.avatar_shape === 'square'}
												<rect x={scx - 9} y={seat.y + 11} width="18" height="18" />
											{:else}
												<circle cx={scx} cy={seat.y + 20} r="9" />
											{/if}
										</clipPath>
										<image href={occ.avatar_url} x={scx - 9} y={seat.y + 11} width="18" height="18" clip-path="url(#spec-avatar-clip-{seat.id})" />
										<text x={scx} y={seat.y + 39} text-anchor="middle" fill="var(--map-seat-player-fill)" font-size="6" font-weight="700"
											textLength={occ.username.length > 7 ? 44 : null}
											lengthAdjust="spacingAndGlyphs"
										>{occ.username}</text>
										{#if occ.team_name}
											<text x={scx} y={seat.y + 46} text-anchor="middle" fill="var(--accent)" font-size="4.5" opacity="0.7"
												textLength={occ.team_name.length > 8 ? 42 : null}
												lengthAdjust="spacingAndGlyphs"
											>{occ.team_name}</text>
										{/if}
									{:else}
										<text x={scx} y={seat.y + 13} text-anchor="middle" fill="var(--text-muted)" font-size="7" font-weight="800">{seat.id}</text>
										<text x={scx} y={seat.y + 27} text-anchor="middle" fill="var(--map-seat-player-fill)" font-size="9" font-weight="700"
											textLength={occ.username.length > 7 ? 44 : null}
											lengthAdjust="spacingAndGlyphs"
										>{occ.username}</text>
										{#if occ.team_name}
											<text x={scx} y={seat.y + 38} text-anchor="middle" fill="var(--accent)" font-size="7" font-weight="600"
												textLength={occ.team_name.length > 8 ? 42 : null}
												lengthAdjust="spacingAndGlyphs"
											>{occ.team_name}</text>
										{/if}
									{/if}
								{:else}
									<text x={scx} y={seat.y + 13} text-anchor="middle" fill="var(--text-muted)" font-size="7" font-weight="800">{seat.id}</text>
									<text x={scx} y={scy + 4} text-anchor="middle" fill="var(--text-muted)" font-size="8">{$t("spec_seat_free")}</text>
								{/if}
							</g>
						</g>
					{/each}
					</svg>
				</div>
				<div class="spec-map-legend">
					<span>{$t("spec_map_occupied")} ({occupiedSeats})</span>
					<span>{$t("spec_map_free")} ({totalSeats - occupiedSeats})</span>
				</div>
			</div>

		{:else if currentView === 'bracket'}
			<div class="spec-view spec-view-wide">
				<!-- Tournament nav if multiple running -->
				{#if runningTournaments.length > 1}
					<div class="spec-tourney-nav">
						{#each runningTournaments as rt, ti}
							<button class="spec-tourney-tab {ti === bracketTourneyIdx ? 'active' : ''}" on:click={() => bracketTourneyIdx = ti}>
								{rt.name}
							</button>
						{/each}
					</div>
				{/if}
				<div class="bracket-top-info">
					<h1 class="spec-title hero-title">{runningTournament?.name || $t("spec_bracket_waiting")}</h1>
					{#if runningGame}<span class="hero-game-name">{runningGame.name}</span>{/if}
				</div>
				{#if bracketRounds.length > 0}
					<div class="spec-bracket-viewport" bind:clientHeight={viewportHeight}>
						<div class="spec-bracket-content" bind:clientHeight={contentHeight} style={scrollStyle}>
							{#if bracketType === 'ffa'}
								<!-- FFA View (Block Layout) -->
								<div class="spec-ffa-area">
									{#each bracketRounds as roundMatches, ri}
										{@const isLatest = ri === bracketRounds.length - 1}
										<div class="spec-ffa-round-block {isLatest ? 'current' : 'past'}">
											<div class="spec-ffa-hdr">
												<span>{$t("spec_round_num", { num: ri + 1 })}</span>
												<span class="spec-ffa-match-count">{$t('spec_matches_count', { count: roundMatches.length })}</span>
											</div>
											<div class="spec-ffa-matches-wrap">
											{#each roundMatches as match, mi}
												<div class="spec-ffa-match-card">
													<div class="spec-ffa-match-hdr">
														<span>{$t('tourneys_ffa_match_label', { n: mi + 1 })}</span>
														<span>{$t("spec_players_count", { count: match.p.length })}</span>
													</div>
													<div class="spec-ffa-players">
														{#each match.p as playerId, pi}
															{@const mRank = getFFAMatchRank(match, pi, specLowerIsBetter)}
															<div class="spec-ffa-row {mRank === 1 ? 'gold' : mRank === 2 ? 'silver' : mRank === 3 ? 'bronze' : ''}">
																<span class="spec-ffa-rank">{#if mRank}#{mRank}{:else}—{/if}</span>
																<span class="spec-ffa-name">{getPlayerName(playerId)}</span>
																{#if match.score?.[pi] > 0}
																	<span class="spec-ffa-score">{match.score[pi]}</span>
																{/if}
															</div>
														{/each}
													</div>
												</div>
											{/each}
											</div>
										</div>
									{/each}
								</div>
							{:else if bracketType === 'round_robin'}
								<!-- Round Robin -->
								<div class="spec-rr-area">
									{#each rrGroups as group}
										<div class="spec-rr-group">
											{#if rrGroups.length > 1}
												<h2 class="spec-group-title">{$t('spec_group_num', { group: String.fromCharCode(64 + parseInt(group.id)) })}</h2>
											{/if}
											<div class="spec-rr-group-rounds">
												{#each group.rounds as roundMatches, ri}
													<div class="spec-rr-round">
														<div class="spec-round-hdr">{$t("spec_matchday_num", { num: ri + 1 })}</div>
														{#each roundMatches as match}
															{@const s0 = match.score?.[0] ?? null}
															{@const s1 = match.score?.[1] ?? null}
															{@const isDone = s0 !== null && s1 !== null && (s0 !== 0 || s1 !== 0) && (s0 !== s1 || runningTournament?.config?.allow_draws)}
															<div class="spec-rr-match {isDone ? 'done' : ''}">
																<span class="spec-rr-p {isDone && (specLowerIsBetter ? s0 < s1 : s0 > s1) ? 'winner' : ''}">{getPlayerName(match.p[0])}</span>
																{#if runningTournament?.config?.boolean_mode}
																	<span class="spec-rr-score">{#if isDone}{(specLowerIsBetter ? (s0??0) < (s1??0) : (s0??0) > (s1??0)) ? '✅' : ((s0??0)===(s1??0) && (s0??0)!==0 ? '🤝' : '❌')} - {(specLowerIsBetter ? (s1??0) < (s0??0) : (s1??0) > (s0??0)) ? '✅' : ((s0??0)===(s1??0) && (s0??0)!==0 ? '🤝' : '❌')}{:else}—{/if}</span>
																{:else}
																	<span class="spec-rr-score">{s0 ?? 0} - {s1 ?? 0}</span>
																{/if}
																<span class="spec-rr-p {isDone && (specLowerIsBetter ? s1 < s0 : s1 > s0) ? 'winner' : ''}">{getPlayerName(match.p[1])}</span>
															</div>
														{/each}
													</div>
												{/each}
											</div>
										</div>
									{/each}
								</div>
							{:else}
								<!-- Duel bracket (single/double elim) -->
								<div class="spec-bracket-area spec-bracket-duel">
									<div class="spec-rounds">
										{#each wbRounds as roundMatches, ri}
											<div class="spec-round-col">
												<div class="spec-round-hdr">{ri === wbRounds.length - 1 && wbRounds.length > 1 ? $t('spec_tab_bracket') : $t('spec_round_label', { num: ri + 1 })}</div>
												<div class="spec-matches">
													{#each roundMatches as match}
														{@const s0 = match.score?.[0] ?? null}
														{@const s1 = match.score?.[1] ?? null}
														{@const isDone = s0 !== null && s1 !== null && (s0 !== 0 || s1 !== 0) && s0 !== s1}
														{@const isBye = match.p[0] === 0 && match.p[1] === 0}
														{@const isAutoWin = (match.p[0] === 0 || match.p[1] === 0) && (s0 > 0 || s1 > 0)}
														{#if !isBye && !isAutoWin}
															<div class="spec-match {isDone ? 'done' : ''}">
																<div class="spec-player {isDone && (specLowerIsBetter ? s0 < s1 : s0 > s1) ? 'winner' : ''} {isDone && (specLowerIsBetter ? s0 > s1 : s0 < s1) ? 'loser' : ''}">
																	<span class="spec-pname">{getPlayerName(match.p[0])}</span>
																	<span class="spec-pscore">{#if runningTournament?.config?.boolean_mode}{#if isDone && (specLowerIsBetter ? (s0??0) < (s1??0) : (s0??0) > (s1??0))}✅{:else if isDone}❌{:else}{s0 ?? 0}{/if}{:else}{s0 ?? 0}{/if}</span>
																</div>
																<div class="spec-match-div"></div>
																<div class="spec-player {isDone && (specLowerIsBetter ? s1 < s0 : s1 > s0) ? 'winner' : ''} {isDone && (specLowerIsBetter ? s1 > s0 : s1 < s0) ? 'loser' : ''}">
																	<span class="spec-pname">{getPlayerName(match.p[1])}</span>
																	<span class="spec-pscore">{#if runningTournament?.config?.boolean_mode}{#if isDone && (specLowerIsBetter ? (s1??0) < (s0??0) : (s1??0) > (s0??0))}✅{:else if isDone}❌{:else}{s1 ?? 0}{/if}{:else}{s1 ?? 0}{/if}</span>
																</div>
															</div>
														{/if}
													{/each}
												</div>
											</div>
										{/each}
									</div>
									{#if bracketType === 'double_elim' && lbRounds.length > 0}
										<div class="spec-lb-wrap">
											<div class="spec-lb-divider"></div>
											<h3 class="spec-lb-title">{$t('spec_losers_bracket')}</h3>
											<div class="spec-rounds">
												{#each lbRounds as lbRound, ri}
													<div class="spec-round-col">
														<div class="spec-round-hdr">{lbRound.originalIndex === lbRoundsRaw.length - 1 ? $t('spec_lb_finale') : $t('tourneys_bracket_lb_round', { n: lbRound.originalIndex + 1 })}</div>
														<div class="spec-matches">
															{#each lbRound.matches as match}
																{@const s0 = match.score?.[0] ?? null}
																{@const s1 = match.score?.[1] ?? null}
																{@const isDone = s0 !== null && s1 !== null && (s0 !== 0 || s1 !== 0) && s0 !== s1}
																{@const isBye = match.p[0] === 0 && match.p[1] === 0}
																{@const isAutoWin = (match.p[0] === 0 || match.p[1] === 0) && (s0 > 0 || s1 > 0)}
																{#if !isBye && !isAutoWin}
																	<div class="spec-match {isDone ? 'done' : ''}" style="opacity: 0.9;">
																		<div class="spec-player {isDone && (specLowerIsBetter ? s0 < s1 : s0 > s1) ? 'winner' : ''} {isDone && (specLowerIsBetter ? s0 > s1 : s0 < s1) ? 'loser' : ''}">
																			<span class="spec-pname">{getPlayerName(match.p[0])}</span>
																			<span class="spec-pscore">{#if runningTournament?.config?.boolean_mode}{#if isDone && (specLowerIsBetter ? (s0??0) < (s1??0) : (s0??0) > (s1??0))}✅{:else if isDone}❌{:else}{s0 ?? 0}{/if}{:else}{s0 ?? 0}{/if}</span>
																		</div>
																		<div class="spec-match-div"></div>
																		<div class="spec-player {isDone && (specLowerIsBetter ? s1 < s0 : s1 > s0) ? 'winner' : ''} {isDone && (specLowerIsBetter ? s1 > s0 : s1 < s0) ? 'loser' : ''}">
																			<span class="spec-pname">{getPlayerName(match.p[1])}</span>
																			<span class="spec-pscore">{#if runningTournament?.config?.boolean_mode}{#if isDone && (specLowerIsBetter ? (s1??0) < (s0??0) : (s1??0) > (s0??0))}✅{:else if isDone}❌{:else}{s1 ?? 0}{/if}{:else}{s1 ?? 0}{/if}</span>
																		</div>
																	</div>
																{/if}
															{/each}
														</div>
													</div>
												{/each}
											</div>
										</div>
									{/if}
								</div>
							{/if}
						</div>
					</div>
				{:else}
					<p class="spec-empty">{$t("spec_empty_bracket")}</p>
				{/if}
			</div>

		{:else if currentView === 'matches'}
			<div class="spec-view spec-view-fit">
				<h1 class="spec-title">{$t('spec_tab_matches')}</h1>
				<div class="spec-scroll-viewport" bind:clientHeight={viewportHeight}>
					<div class="spec-scroll-content" bind:clientHeight={contentHeight} style={scrollStyle}>
						<SpectatorMatches matches={toPlay} />
					</div>
				</div>
			</div>

		{:else if currentView === 'info'}
			<div class="spec-view spec-view-fit">
				<h1 class="spec-title"><span style="-webkit-text-fill-color:initial;background:none">📋</span> {$t("info_title")}</h1>
				<div class="spec-scroll-viewport" bind:clientHeight={viewportHeight}>
					<div class="spec-scroll-content" bind:clientHeight={contentHeight} style={scrollStyle}>
						<div class="spec-info-content">
							{@html renderMarkdown(spectatorInfo)}
						</div>
					</div>
				</div>
			</div>
		{/if}
	</div>
</div>

<style>
	/* Spectator inherits the active theme (dark/light) from :root / [data-theme] */
	:global(body) { overflow: hidden; }

	.spectator-mode {
		/* Blue text tuned for a projected image: >= 7:1 on its card */
		--spec-accent-text: #93c5fd;
		--spec-card: #172033;
		/* Same rule as the light theme: every surface is opaque, so the
		   brackets stand out from the game art whatever is behind them */
		--glass-bg: #172033;
		--surface-raised: #1e293b;
		--surface-sunken: #111a2c;
		position: relative;
		height: 100vh; width: 100vw; display: flex; flex-direction: column;
		background: radial-gradient(ellipse at 30% 20%, rgba(59,130,246,0.08) 0%, transparent 50%), radial-gradient(ellipse at 70% 80%, rgba(139,92,246,0.06) 0%, transparent 50%), var(--bg-primary, #020617);
		color: var(--text-main, white); font-family: var(--font-main);
	}
	.spectator-mode.bracket-active { background: transparent; }
	:global([data-theme="light"]) .spectator-mode { --spec-accent-text: #1d4ed8; --spec-card: #ffffff; --glass-bg: #ffffff; --surface-raised: #ffffff; --surface-sunken: #f8fafc; }

	.spec-header { position: relative; z-index: 1; display: flex; justify-content: space-between; align-items: center; padding: 1.5rem 3rem; border-bottom: 1px solid var(--glass-border, rgba(255,255,255,0.06)); }
	.spec-event { font-family: var(--font-title); font-size: 1.2rem; font-weight: 800; text-transform: uppercase; letter-spacing: 0.1em; color: var(--spec-accent-text); margin: 0; }
	.spec-progress { position: absolute; left: 0; bottom: -1px; height: 3px; width: 100%; background: var(--spec-accent-text); transform-origin: left; animation: specProgress linear forwards; }
	@keyframes specProgress { from { transform: scaleX(0); } to { transform: scaleX(1); } }
	.nav-dot { width: 14px !important; height: 14px !important; }
	.spec-nav { display: flex; align-items: center; gap: 0.75rem; }
	.nav-dot { width: 10px; height: 10px; border-radius: 50%; background: var(--text-muted); opacity: 0.35; cursor: pointer; transition: all 0.2s; border: 1px solid var(--glass-border); }
	.nav-dot.active { background: var(--accent, #3b82f6); opacity: 1; box-shadow: 0 0 10px rgba(59,130,246,0.5); transform: scale(1.3); border-color: transparent; }
	.pause-badge { font-family: var(--font-main); font-size: 0.6rem; font-weight: 800; color: #fbbf24; background: rgba(251,191,36,0.1); padding: 0.2rem 0.6rem; border-radius: 20px; border: 1px solid rgba(251,191,36,0.2); }

	.spec-content { flex-grow: 1; display: flex; flex-direction: column; align-items: center; justify-content: flex-start; padding: 2rem 4rem; min-height: 0; overflow-y: auto; }
	.bracket-active .spec-content { padding: 1rem; align-items: stretch; min-height: 0; height: 0; }
	.spec-content.slide-in { animation: specSlideIn 0.6s cubic-bezier(0.16,1,0.3,1) forwards; }
	@keyframes specSlideIn { from { opacity: 0; transform: translateY(30px); } to { opacity: 1; transform: translateY(0); } }

	.spec-view { width: 100%; max-width: 1100px; margin-top: auto; margin-bottom: auto; }
	.spec-view-wide { max-width: 100%; display: flex; flex-direction: column; height: 100%; min-height: 0; }
	/* Lists and info text: the view takes the screen height, its content scrolls inside (see handleAutoScroll) */
	.spec-content.fit-view { height: 0; overflow: hidden; }
	.spec-view-fit { display: flex; flex-direction: column; height: 100%; min-height: 0; margin: 0 auto; }
	.spec-scroll-viewport { flex: 1; min-height: 0; overflow: hidden; display: flex; flex-direction: column;
		/* soft edges: rows fade in and out instead of being cut under the title */
		-webkit-mask-image: linear-gradient(to bottom, transparent 0, #000 22px, #000 calc(100% - 22px), transparent 100%);
		mask-image: linear-gradient(to bottom, transparent 0, #000 22px, #000 calc(100% - 22px), transparent 100%); }
	/* auto margins centre the content when it fits and fall to 0 when it is taller */
	.spec-scroll-content { margin: auto 0; padding: 22px 0; }

	.spec-bracket-viewport { width: 100%; flex-grow: 1; overflow: hidden; position: relative; display: flex; flex-direction: column; min-height: 0; }
	.spec-bracket-content { width: 100%; display: flex; flex-direction: column; transform-origin: top center; }
	.spec-title { font-family: var(--font-title); font-size: 3rem; font-weight: 800; text-align: center; margin-bottom: 2.5rem; background: linear-gradient(135deg, var(--text-main) 30%, var(--accent) 100%); -webkit-background-clip: text; -webkit-text-fill-color: transparent; background-clip: text; }

	/* Leaderboard */
	.spec-lb { display: flex; flex-direction: column; gap: 0.8rem; }
	.spec-row { display: flex; align-items: center; gap: 1.2rem; padding: 1rem 1.8rem; background: var(--hover-tint, rgba(255,255,255,0.03)); border-radius: 14px; border: 1px solid var(--glass-border, rgba(255,255,255,0.05)); font-size: 1.6rem; transition: all 0.2s; }
	.spec-row.spec-top { border-left: 3px solid var(--accent); background: var(--accent-soft); }
	.spec-rank { width: 36px; height: 36px; display: flex; align-items: center; justify-content: center; font-weight: 800; border-radius: 10px; background: var(--hover-tint); font-size: 1.2rem; }
	.spec-rank.gold { background: rgba(255,215,0,0.15); color: #ffd700; }
	.spec-rank.silver { background: rgba(192,192,192,0.15); color: #c0c0c0; }
	.spec-rank.bronze { background: rgba(205,127,50,0.15); color: #cd7f32; }
	.spec-name { flex-grow: 1; font-weight: 700; }
	.spec-team { font-size: 0.9rem; color: var(--text-muted); font-weight: 600; }
	.spec-members { font-size: 0.9rem; color: var(--text-muted); }
	.spec-pts { font-weight: 800; color: #fbbf24; min-width: 100px; text-align: right; }
	/* Light theme: gold, silver and bronze darkened to stay readable on white */
	:global([data-theme="light"]) .spec-pts { color: #92400e; }
	:global([data-theme="light"]) .spec-rank.gold, :global([data-theme="light"]) .spec-ffa-row.gold .spec-ffa-rank { color: #92400e; }
	:global([data-theme="light"]) .spec-rank.silver, :global([data-theme="light"]) .spec-ffa-row.silver .spec-ffa-rank { color: #475569; }
	:global([data-theme="light"]) .spec-rank.bronze, :global([data-theme="light"]) .spec-ffa-row.bronze .spec-ffa-rank { color: #9a3412; }
	:global([data-theme="light"]) .pause-badge { color: #92400e; }
	.spec-empty { text-align: center; color: var(--text-muted); font-size: 1.5rem; padding: 3rem; }

	/* Map */
	.map-view { max-width: 100%; }
	.spec-map-wrap { width: 100%; aspect-ratio: 3/2; max-height: 65vh; }
	.spec-map { width: 100%; height: 100%; border-radius: 16px; background: var(--surface-sunken, rgba(0,0,0,0.2)); border: 1px solid var(--glass-border, rgba(255,255,255,0.06)); }
	.spec-map-legend { display: flex; justify-content: center; gap: 2rem; margin-top: 1rem; font-size: 1rem; color: var(--text-muted); }

	/* Bracket - Tournament-style */
	.game-fullscreen-bg { position: fixed; inset: 0; z-index: 0; background-size: cover; background-position: center; background-repeat: no-repeat; }
	/* Projectors wash colours out: the game art stays visible behind a lighter
	   veil, and the bracket cards are opaque so text contrast does not depend on it */
	.game-fullscreen-vignette { position: fixed; inset: 0; z-index: 0; pointer-events: none; background: radial-gradient(ellipse at center, rgba(15,23,42,0.45) 0%, rgba(15,23,42,0.65) 45%, rgba(15,23,42,0.85) 80%, rgba(15,23,42,0.92) 100%); }
	:global([data-theme="light"]) .game-fullscreen-vignette { background: radial-gradient(ellipse at center, rgba(241,245,249,0.55) 0%, rgba(241,245,249,0.75) 45%, rgba(241,245,249,0.9) 80%, rgba(241,245,249,0.95) 100%); }
	.bracket-top-info { position: relative; z-index: 1; text-align: center; padding: 0.5rem 0 0.8rem; }
	.hero-title { font-family: var(--font-title); margin: 0; font-size: 2.4rem; color: #ffffff !important; -webkit-text-fill-color: #ffffff !important; background: none !important; text-shadow: 0 2px 16px rgba(0,0,0,0.9), 0 0 40px rgba(0,0,0,0.5); }
	:global([data-theme="light"]) .hero-title { color: #0f172a !important; -webkit-text-fill-color: #0f172a !important; text-shadow: 0 1px 12px rgba(255,255,255,0.9); }
	.hero-game-name { font-size: 1.05rem; font-weight: 600; color: #e2e8f0; text-shadow: 0 1px 8px rgba(0,0,0,0.8); }
	:global([data-theme="light"]) .hero-game-name { color: #334155; text-shadow: none; }
	.spec-bracket-area { position: relative; z-index: 1; flex: 1; overflow-x: auto; overflow-y: hidden; display: flex; align-items: flex-start; justify-content: center; padding: 0.5rem 0; width: 100%; }
	.spec-bracket-duel { flex-direction: column; align-items: center; justify-content: flex-start; gap: 4rem; overflow-y: visible; padding-top: 2rem; padding-bottom: 4rem; }
	.spec-rounds { display: flex; gap: 2.5rem; align-items: flex-start; min-width: min-content; }
	.spec-round-col { display: flex; flex-direction: column; min-width: 240px; flex-shrink: 0; }
	.spec-round-hdr { font-family: var(--font-title); text-align: center; font-weight: 800; color: var(--spec-accent-text); font-size: 1.1rem; text-transform: uppercase; letter-spacing: 0.15em; margin-bottom: 1rem; padding: 0.4rem 1rem; background: var(--spec-card); border-radius: 8px; border: 1px solid var(--glass-border); }
	.spec-matches { display: flex; flex-direction: column; justify-content: space-around; flex-grow: 1; gap: 1rem; }
	.spec-match { background: var(--spec-card); border: 1px solid var(--glass-border); border-radius: 12px; overflow: hidden; transition: all 0.2s; }
	.spec-match.done { border-color: rgba(59,130,246,0.25); box-shadow: 0 0 15px rgba(59,130,246,0.05); }
	.spec-player { display: flex; justify-content: space-between; align-items: center; padding: 0.7rem 1rem; transition: all 0.2s; }
	.spec-player.winner { background: var(--accent-soft); }
	.spec-player.loser .spec-pname, .spec-player.loser .spec-pscore { color: var(--text-muted); }
	.spec-pname { font-size: 1.2rem; font-weight: 600; color: var(--text-dim); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
	.spec-player.winner .spec-pname { color: var(--text-main); font-weight: 800; }
	.spec-pscore { font-size: 1.3rem; font-weight: 900; color: var(--spec-accent-text); min-width: 2rem; text-align: right; }
	.spec-match-div { height: 1px; background: var(--glass-border); }

	/* Losers Bracket wrap */
	.spec-lb-wrap { display: flex; flex-direction: column; align-items: center; gap: 1.5rem; width: 100%; }
	.spec-lb-divider { width: 80%; height: 2px; background: var(--glass-border); }
	.spec-lb-title { font-family: var(--font-title); color: var(--text-muted); font-size: 1.5rem; font-weight: 800; letter-spacing: 0.2em; text-transform: uppercase; margin: 0; }

	/* Tournament nav tabs (multiple running) */
	.spec-tourney-nav { position: sticky; top: 0; z-index: 2; display: flex; gap: 0.3rem; justify-content: center; margin: 0 auto 1rem; padding: 0.3rem; background: var(--spec-card); border-radius: 10px; width: fit-content; }
	.spec-tourney-tab { font-family: var(--font-main); padding: 0.5rem 1.2rem; background: none; border: none; color: var(--text-muted); font-size: 1rem; font-weight: 700; cursor: pointer; border-radius: 8px; transition: all 0.2s; }
	.spec-tourney-tab.active { background: var(--accent-soft); color: var(--spec-accent-text); }

	/* FFA spectator */
	.spec-ffa-area { position: relative; z-index: 1; flex: 1; overflow-y: auto; display: block; width: 100%; max-width: 1600px; margin: 0 auto; padding: 2rem 0; }
	.spec-ffa-round-block { background: var(--glass-bg); border: 1px solid var(--glass-border); border-radius: 16px; overflow: hidden; margin-bottom: 2.5rem; transition: opacity 0.2s; }
	.spec-ffa-round-block.past { opacity: 0.6; }
	.spec-ffa-hdr { display: flex; justify-content: space-between; align-items: center; padding: 1rem 1.5rem; background: var(--surface-sunken); font-family: var(--font-title); font-weight: 800; font-size: 1.3rem; color: var(--accent); text-transform: uppercase; letter-spacing: 0.1em; border-bottom: 1px solid var(--glass-border); }
	.spec-ffa-match-count { font-size: 1rem; color: var(--text-muted); font-weight: 600; text-transform: none; letter-spacing: 0; }
	.spec-ffa-matches-wrap { display: flex; flex-wrap: wrap; gap: 1.5rem; padding: 1.5rem; align-items: flex-start; justify-content: center; }
	.spec-ffa-match-card { background: var(--surface-raised); border-radius: 12px; border: 1px solid var(--glass-border); overflow: hidden; flex: 1 1 320px; max-width: 600px; box-shadow: 0 4px 12px rgba(0,0,0,0.1); }
	.spec-ffa-match-hdr { padding: 0.6rem 1rem; background: var(--surface-sunken); font-weight: 700; font-size: 0.85rem; color: var(--text-dim); display: flex; justify-content: space-between; border-bottom: 1px solid var(--glass-border); }
	.spec-ffa-players { padding: 0.5rem; }
	.spec-ffa-row { display: flex; align-items: center; gap: 0.8rem; padding: 0.5rem 1rem; border-radius: 6px; transition: all 0.2s; margin-bottom: 0.25rem; }
	.spec-ffa-row:last-child { margin-bottom: 0; }
	.spec-ffa-row.gold { background: rgba(255,215,0,0.1); }
	.spec-ffa-row.silver { background: rgba(192,192,192,0.08); }
	.spec-ffa-row.bronze { background: rgba(205,127,50,0.08); }
	.spec-ffa-rank { font-size: 1rem; font-weight: 900; color: var(--text-muted); min-width: 2.5rem; text-align: center; }
	.spec-ffa-row.gold .spec-ffa-rank { color: #ffd700; }
	.spec-ffa-row.silver .spec-ffa-rank { color: #c0c0c0; }
	.spec-ffa-row.bronze .spec-ffa-rank { color: #cd7f32; }
	.spec-ffa-name { font-size: 1.1rem; font-weight: 600; flex: 1; color: var(--text-main); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
	.spec-ffa-score { font-size: 1.1rem; font-weight: 900; color: var(--accent); min-width: 2rem; text-align: right; }

	/* Round Robin spectator */
	.spec-rr-area { flex: 1; overflow-y: auto; display: flex; flex-wrap: wrap; gap: 1.5rem; justify-content: center; padding: 0 2rem; }
	.spec-rr-group { width: 100%; margin-bottom: 2rem; }
	.spec-group-title { font-family: var(--font-title); font-size: 1.5rem; text-align: center; color: var(--accent); margin-bottom: 1rem; font-weight: 800; }
	.spec-rr-group-rounds { display: flex; flex-wrap: wrap; gap: 1.5rem; justify-content: center; }
	.spec-rr-round { min-width: 300px; max-width: 420px; flex: 1; }
	.spec-rr-match { display: flex; align-items: center; gap: 0.5rem; padding: 0.6rem 1rem; background: var(--surface-raised); border: 1px solid var(--glass-border); border-radius: 8px; margin-bottom: 0.4rem; box-shadow: 0 2px 6px rgba(0,0,0,0.1); }
	.spec-rr-match.done { border-color: rgba(59,130,246,0.3); background: var(--surface-sunken); }
	.spec-rr-p { flex: 1; font-size: 1rem; color: var(--text-main); font-weight: 500; }
	.spec-rr-p:last-child { text-align: right; }
	.spec-rr-p.winner { color: var(--accent); font-weight: 800; text-shadow: 0 0 10px rgba(59,130,246,0.4); }
	.spec-rr-score { font-size: 1.1rem; font-weight: 900; color: var(--text-main); min-width: 3.5rem; text-align: center; background: var(--surface-sunken); border: 1px solid var(--glass-border); padding: 0.2rem 0.5rem; border-radius: 6px; }

	/* Info spectator */
	.spec-info-content {
		max-width: 800px; margin: 0 auto;
		font-size: 1.8rem; line-height: 1.6; color: var(--text-main, white);
		text-align: center; padding: 0 2rem;
		font-family: var(--font-main);
	}
	/* Projector text is Markdown: big, readable from the back of the room */
	.spec-info-content :global(p) { margin: 0 0 0.6em; }
	.spec-info-content :global(h1), .spec-info-content :global(h2), .spec-info-content :global(h3) { margin: 0.4em 0 0.3em; line-height: 1.25; }
	.spec-info-content :global(h1) { font-size: 1.6em; }
	.spec-info-content :global(h2) { font-size: 1.3em; }
	.spec-info-content :global(h3) { font-size: 1.1em; }
	.spec-info-content :global(ul), .spec-info-content :global(ol) { display: inline-block; text-align: left; margin: 0.2em 0 0.6em; }
	.spec-info-content :global(img) { max-width: 100%; border-radius: 12px; }
	.spec-info-content :global(table) { margin: 0.4em auto; border-collapse: collapse; }
	.spec-info-content :global(th), .spec-info-content :global(td) { border: 1px solid var(--glass-border, rgba(255,255,255,0.2)); padding: 0.2em 0.6em; }
	.spec-info-content :global(a) { color: var(--accent, #60a5fa); }
	.spec-avatar {
		width: 48px;
		height: 48px;
		border-radius: 50%;
		background: var(--bg-tertiary, rgba(255,255,255,0.05));
		border: 1px solid var(--accent-soft, rgba(59,130,246,0.2));
		display: flex;
		align-items: center;
		justify-content: center;
		font-weight: 800;
		color: var(--accent, #3b82f6);
		overflow: hidden;
		flex-shrink: 0;
	}
	.spec-avatar img {
		width: 100%;
		height: 100%;
		object-fit: cover;
		border-radius: 50%;
	}
</style>
