<script>
	// Unified desktop tournament header (Option 1): ~92px illustrated game banner + controls
	import { createEventDispatcher } from 'svelte';
	import Icon from '$lib/components/Icon.svelte';
	import { t } from '$lib/i18nStore';

	export let selected;
	export let gameName = '';
	export let gameImage = '';
	export let formatSummary = '';
	export let playerCount = 0;
	export let tournamentCount = 0;
	export let hasStandings = false;
	export let standingsShown = false;
	export let isAdmin = false;
	export let listOpen = false;
	export let adminOpen = false;
	export let isParticipant = false;

	// leaving asks once more, in place
	let confirmingLeave = false;
	$: if (selected?.id) confirmingLeave = false;

	$: isOpen = selected?.status === 'OPEN';
	$: isClosed = selected?.status === 'CLOSED';

	const dispatch = createEventDispatcher();
</script>

<div class="tree-bar-box">
	<header
		class="tree-header"
		class:has-art={!!gameImage}
		style={gameImage ? `background-image: url(${gameImage})` : ''}
	>
		{#if isClosed}<div class="header-checkered" aria-hidden="true"></div>{/if}
		<div class="header-inner">
			<!-- Row 1: Game cover + Title + Status + Subtitle | Join / Leave CTA when OPEN -->
			<div class="hdr-top">
				<div class="hdr-identity">
					<span
						class="hdr-cover"
						class:empty={!gameImage}
						style={gameImage ? `background-image: url(${gameImage})` : ''}
						aria-hidden="true"
					>
						{#if !gameImage}<Icon name="gamepad" size={18} />{/if}
					</span>
					<div class="hdr-titles">
						<div class="hdr-title-row">
							<h1 class="hdr-name">{selected.name}</h1>
							<span class="tree-status {selected.status.toLowerCase()}">
								{isOpen ? $t('tourneys_status_open') : selected.status === 'RUNNING' ? $t('tourneys_status_running') : isClosed ? $t('tourneys_status_closed') : $t('tourneys_status_done')}
							</span>
							{#if selected.is_hidden}
								<span class="hidden-pill"><Icon name="eye-off" size={12} /> {$t('tourneys_hidden_badge')}</span>
							{/if}
						</div>
						{#if gameName || formatSummary}
							<div class="hdr-sub">
								{#if gameName}<span>{gameName}</span>{/if}
								{#if gameName && formatSummary}<span class="hdr-dot" aria-hidden="true">·</span>{/if}
								{#if formatSummary}<span>{formatSummary}</span>{/if}
							</div>
						{/if}
					</div>
				</div>

				{#if isOpen}
					<div class="hdr-cta">
						{#if !isParticipant}
							<button class="btn-success cta-join" on:click={() => dispatch('join')}>
								<Icon name="gamepad" size={15} /> {$t('tourneys_btn_join_text')}
							</button>
						{:else if confirmingLeave}
							<span class="tree-confirm">
								{$t('tourneys_confirm_leave')}
								<button class="tree-chip leave" on:click={() => { confirmingLeave = false; dispatch('leave'); }}>
									<Icon name="check" size={13} /> {$t('tourneys_confirm_yes')}
								</button>
								<button class="tree-chip" on:click={() => confirmingLeave = false} aria-label={$t('common_close')}>
									<Icon name="x" size={13} />
								</button>
							</span>
						{:else}
							<span class="tree-joined"><Icon name="check-circle" size={14} /> {$t('tourneys_hero_joined')}</span>
							<button class="tree-chip leave" on:click={() => confirmingLeave = true}>
								<Icon name="x-circle" size={13} /> {$t('tourneys_btn_leave')}
							</button>
						{/if}
					</div>
				{/if}
			</div>

			<!-- Row 2: Tournaments rail toggle (left) | Rules, Players, Standings, Admin (right) -->
			<div class="hdr-bottom">
				<button class="tree-list-btn" class:on={listOpen} aria-pressed={listOpen} on:click={() => dispatch('list')} title={$t('tourneys_switch_hint')}>
					<Icon name="trophy" size={14} />
					<span class="tree-list-lbl">{$t('tourneys_title')}</span>
					<span class="tree-count">{tournamentCount}</span>
					<Icon name={listOpen ? 'chevron-left' : 'chevron-right'} size={13} />
				</button>

				<div class="tree-actions">
					{#if !isOpen}
						<button class="tree-chip" on:click={() => dispatch('rules')} title={$t('tourneys_mobile_rules_info')}>
							<Icon name="info" size={13} /> <span>{$t('tourneys_tab_rules')}</span>
						</button>
						<button class="tree-chip" on:click={() => dispatch('players')} title={$t('tourneys_mobile_players_teams')}>
							<Icon name="users" size={13} /> <span>{$t('dash_stat_players')} ({playerCount})</span>
						</button>
						{#if hasStandings}
							<button class="tree-chip" class:on={standingsShown} aria-pressed={standingsShown} on:click={() => dispatch('standings')} title={$t('tourneys_show_standings')}>
								<Icon name="trophy" size={13} /> <span>{$t('tourneys_show_standings')}</span>
							</button>
						{/if}
					{/if}
					{#if isAdmin}
						<button class="tree-chip admin" class:on={adminOpen} aria-pressed={adminOpen} on:click={() => dispatch('admin')} title={$t('nav_administration')}>
							<Icon name="gear" size={13} /> <span>{$t('tourneys_mobile_admin_chip')}</span>
						</button>
					{/if}
				</div>
			</div>
		</div>
	</header>
</div>

<style>
	/* Size controls on the bar's own width, not the window's, because the rail beside it can open/close */
	.tree-bar-box { container-type: inline-size; flex-shrink: 0; }

	.tree-header {
		position: relative;
		min-height: 92px;
		border-radius: var(--radius-lg);
		border: 1px solid var(--glass-border);
		background-color: var(--bg-secondary);
		background-size: cover;
		background-position: center 35%;
		overflow: hidden;
		display: flex;
		align-items: stretch;
	}

	/* Directional scrim over the game artwork — high contrast in both dark and light themes */
	.tree-header.has-art::before {
		content: '';
		position: absolute;
		inset: 0;
		z-index: 1;
		pointer-events: none;
		background:
			linear-gradient(90deg, rgba(15, 23, 42, 0.90) 0%, rgba(15, 23, 42, 0.62) 50%, rgba(15, 23, 42, 0.80) 100%),
			linear-gradient(180deg, rgba(15, 23, 42, 0.16) 0%, rgba(15, 23, 42, 0.56) 100%);
	}
	:global([data-theme="light"]) .tree-header.has-art::before {
		background:
			linear-gradient(90deg, rgba(255, 255, 255, 0.94) 0%, rgba(255, 255, 255, 0.72) 52%, rgba(255, 255, 255, 0.88) 100%),
			linear-gradient(180deg, rgba(255, 255, 255, 0.14) 0%, rgba(248, 250, 252, 0.58) 100%);
	}

	.header-checkered {
		position: absolute;
		top: 0; right: 0; bottom: 0;
		width: 110px;
		z-index: 1;
		opacity: 0.13;
		pointer-events: none;
		color: var(--text-main);
		background-image:
			linear-gradient(45deg, currentColor 25%, transparent 25%),
			linear-gradient(-45deg, currentColor 25%, transparent 25%),
			linear-gradient(45deg, transparent 75%, currentColor 75%),
			linear-gradient(-45deg, transparent 75%, currentColor 75%);
		background-size: 16px 16px;
		background-position: 0 0, 0 8px, 8px -8px, -8px 0;
		mask-image: linear-gradient(90deg, transparent, black 75%);
		-webkit-mask-image: linear-gradient(90deg, transparent, black 75%);
	}

	.header-inner {
		position: relative;
		z-index: 2;
		width: 100%;
		display: flex;
		flex-direction: column;
		justify-content: space-between;
		gap: 0.55rem;
		padding: 0.62rem 0.85rem;
		min-width: 0;
	}

	.hdr-top {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 0.75rem;
		min-width: 0;
	}

	.hdr-identity {
		display: flex;
		align-items: center;
		gap: 0.65rem;
		min-width: 0;
	}

	.hdr-cover {
		width: 42px;
		height: 42px;
		border-radius: var(--radius-md);
		background-size: cover;
		background-position: center;
		border: 1px solid var(--border-strong);
		flex-shrink: 0;
		display: inline-flex;
		align-items: center;
		justify-content: center;
	}
	.hdr-cover.empty {
		background: var(--surface-sunken);
		color: var(--text-dim);
		border-color: var(--glass-border);
	}

	.hdr-titles {
		display: flex;
		flex-direction: column;
		gap: 2px;
		min-width: 0;
	}

	.hdr-title-row {
		display: flex;
		align-items: center;
		gap: 0.45rem;
		flex-wrap: wrap;
		min-width: 0;
	}

	.hdr-name {
		margin: 0;
		font-size: 1.18rem;
		font-weight: 800;
		line-height: 1.15;
		letter-spacing: -0.015em;
		color: var(--text-main);
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
		max-width: 100%;
	}

	.hdr-sub {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		font-size: 0.78rem;
		font-weight: 600;
		color: var(--text-dim);
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}
	.hdr-dot { opacity: 0.55; }

	.tree-status {
		flex-shrink: 0;
		padding: 0.14rem 0.48rem;
		border-radius: var(--radius-sm);
		font-size: 0.68rem;
		font-weight: 700;
		text-transform: uppercase;
		letter-spacing: 0.04em;
	}
	.tree-status.open { background: rgba(34, 197, 94, 0.16); color: var(--success); border: 1px solid color-mix(in srgb, var(--success) 42%, transparent); }
	.tree-status.running { background: var(--accent-soft); color: var(--accent); border: 1px solid color-mix(in srgb, var(--accent) 42%, transparent); }
	.tree-status.done { background: var(--surface-sunken); color: var(--text-dim); border: 1px solid var(--glass-border); }
	.tree-status.closed { background: var(--surface-sunken); color: var(--text-dim); border: 1px solid var(--glass-border); }

	.hidden-pill {
		display: inline-flex;
		align-items: center;
		gap: 0.25rem;
		padding: 0.12rem 0.45rem;
		border-radius: var(--radius-sm);
		font-size: 0.66rem;
		font-weight: 700;
		background: color-mix(in srgb, var(--warning) 16%, var(--bg-secondary));
		color: var(--warning);
		border: 1px solid color-mix(in srgb, var(--warning) 42%, transparent);
	}

	.hdr-cta {
		display: flex;
		align-items: center;
		gap: 0.45rem;
		flex-shrink: 0;
	}
	.cta-join {
		display: inline-flex;
		align-items: center;
		gap: 0.4rem;
		padding: 0.46rem 0.92rem;
		font-size: 0.82rem;
		font-weight: 700;
		white-space: nowrap;
	}

	.hdr-bottom {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 0.5rem;
		flex-wrap: wrap;
	}

	.tree-list-btn {
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
		flex-shrink: 0;
		padding: 0.34rem 0.58rem;
		border-radius: var(--radius-md);
		border: 1px solid color-mix(in srgb, var(--accent) 45%, var(--glass-border));
		background: color-mix(in srgb, var(--accent-soft) 88%, var(--bg-secondary));
		color: var(--accent);
		font-size: 0.76rem;
		font-weight: 700;
		cursor: pointer;
		white-space: nowrap;
		transition: background-color 0.15s ease, color 0.15s ease, border-color 0.15s ease;
	}
	.tree-list-btn:hover, .tree-list-btn.on {
		background: var(--accent-solid);
		border-color: var(--accent-solid);
		color: #fff;
		box-shadow: var(--btn-inset);
	}
	.tree-count {
		min-width: 1.2rem;
		padding: 0 0.3rem;
		border-radius: var(--radius-sm);
		background: var(--accent-solid);
		color: #fff;
		font-family: var(--font-mono);
		font-variant-numeric: tabular-nums;
		font-size: 0.68rem;
		line-height: 1.2rem;
		text-align: center;
	}
	.tree-list-btn:hover .tree-count, .tree-list-btn.on .tree-count {
		background: rgba(255, 255, 255, 0.22);
		color: #fff;
	}

	.tree-actions {
		display: flex;
		align-items: center;
		gap: 0.35rem;
		margin-left: auto;
		flex-wrap: wrap;
	}
	.tree-chip {
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
		padding: 0.34rem 0.62rem;
		border-radius: var(--radius-md);
		border: 1px solid var(--border-strong);
		background: color-mix(in srgb, var(--bg-secondary) 88%, transparent);
		color: var(--text-main);
		font-size: 0.76rem;
		font-weight: 600;
		cursor: pointer;
		white-space: nowrap;
		transition: border-color 0.15s ease, color 0.15s ease, background-color 0.15s ease;
	}
	.tree-chip:hover, .tree-chip.on {
		border-color: var(--accent);
		color: var(--accent);
		background: color-mix(in srgb, var(--accent-soft) 85%, var(--bg-secondary));
	}
	.tree-chip.admin.on {
		border-color: var(--warning);
		color: var(--warning);
		background: color-mix(in srgb, var(--warning) 14%, var(--bg-secondary));
	}
	.tree-chip.leave {
		border-color: var(--danger, #ef4444);
		color: var(--danger, #ef4444);
	}
	.tree-chip.leave:hover {
		background: color-mix(in srgb, var(--danger) 14%, var(--bg-secondary));
		border-color: var(--danger, #ef4444);
		color: var(--danger, #ef4444);
	}
	.tree-joined {
		display: inline-flex;
		align-items: center;
		gap: 0.3rem;
		padding: 0.3rem 0.55rem;
		border-radius: var(--radius-md);
		background: color-mix(in srgb, var(--success) 14%, var(--bg-secondary));
		border: 1px solid color-mix(in srgb, var(--success) 38%, transparent);
		color: var(--success, #22c55e);
		font-size: 0.78rem;
		font-weight: 700;
		white-space: nowrap;
	}
	.tree-confirm {
		display: inline-flex;
		align-items: center;
		gap: 0.4rem;
		font-size: 0.78rem;
		font-weight: 600;
		color: var(--text-main);
		white-space: nowrap;
	}

	@container (max-width: 720px) {
		.tree-chip span { display: none; }
		.tree-chip { padding: 0.34rem 0.48rem; }
		.tree-list-lbl { display: none; }
	}

	@media (max-width: 900px) {
		.tree-bar-box { display: none; }
	}
</style>
