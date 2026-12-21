<script>
	import { t } from '$lib/i18nStore';
	import { api } from '$lib/api';
	import { onMount, onDestroy, createEventDispatcher } from 'svelte';
	import { wsMessageStore } from '$lib/ws';
	import AddGameModal from './AddGameModal.svelte';
	import Icon from '$lib/components/Icon.svelte';

	export let games = [];
	export let onSuccess = (tournament) => {};
	export let onCancel = null;
	export let onGameCreated = async (newGameId) => {};

	const dispatch = createEventDispatcher();
	let showAddGameModal = false;

	let defaultPts = { pts_winner: 1.5, pts_second: 1.3, pts_third: 1.0, pts_participation: 1.0, pts_per_match: 0.5 };
	
	// bindable: the guided setup reads it to warn before leaving a tournament half made
	export let step = 1;
	let creatingTournament = false;
	let errorMsg = '';

	let config = { 
		name: '', 
		game_id: null, 
		use_teams: false, 
		team_size: 2, 
		points_per_win: 3, 
		group_size: 4, 
		phases: 'single',
		advancers_count: 2,
		meet_twice: false,
		ffa_group_size: 4,
		ffa_advancers: 2,
		bracket_type: 'single_elim',
		pts_winner: defaultPts.pts_winner, 
		pts_second: defaultPts.pts_second, 
		pts_third: defaultPts.pts_third,
		pts_participation: defaultPts.pts_participation, 
		pts_per_match: defaultPts.pts_per_match,
		lower_score_is_better: false,
		boolean_mode: false,
		allow_draws: false
	};

	const PTS_KEYS = ['pts_winner', 'pts_second', 'pts_third', 'pts_participation', 'pts_per_match'];

	// Applies the saved default points; a value the admin already changed in this form is kept
	async function loadDefaultPts() {
		try {
			const dpCfg = await api.get('/admin/config/default_tournament_pts');
			if (!dpCfg?.value) return;
			const parsed = typeof dpCfg.value === 'string' ? JSON.parse(dpCfg.value) : dpCfg.value;
			const previous = defaultPts;
			defaultPts = { ...defaultPts, ...parsed };
			const next = { ...config };
			for (const k of PTS_KEYS) {
				if (Number(config[k]) === Number(previous[k])) next[k] = defaultPts[k];
			}
			config = next;
		} catch {}
	}

	let wsUnsub = null;
	onMount(async () => {
		await loadDefaultPts();
		if (games.length > 0 && !config.game_id) {
			config.game_id = games[0].id;
		}
		// Defaults changed elsewhere (settings, guided setup) while this form is open
		wsUnsub = wsMessageStore.subscribe(msg => {
			if (msg?.type === 'config_updated') loadDefaultPts();
		});
	});
	onDestroy(() => { if (wsUnsub) wsUnsub(); });

	async function saveTournament() {
		try {
			creatingTournament = true;
			errorMsg = '';
			const payload = {
				name: config.name || null,
				game_id: Number(config.game_id),
				points_per_win: Number(config.points_per_win),
				config: {
					use_teams: config.use_teams,
					team_size: Number(config.team_size),
					points_per_win: Number(config.points_per_win),
					group_size: Number(config.group_size),
					meet_twice: config.meet_twice,
					ffa_group_size: Number(config.ffa_group_size),
					ffa_advancers: Number(config.ffa_advancers),
					bracket_type: config.bracket_type,
					phases: (config.bracket_type === 'single_elim' || config.bracket_type === 'double_elim') && config.phases === 'double' ? 'double' : 'single',
					advancers_count: Number(config.advancers_count),
					pts_winner: Number(config.pts_winner),
					pts_second: Number(config.pts_second),
					pts_third: Number(config.pts_third),
					pts_participation: Number(config.pts_participation),
					pts_per_match: Number(config.pts_per_match),
					lower_score_is_better: config.lower_score_is_better,
					boolean_mode: config.boolean_mode,
					allow_draws: config.allow_draws
				}
			};
			const res = await api.post('/tournaments', payload);
			onSuccess(res);
			setTimeout(() => {
				step = 1;
				config = { name: '', game_id: games.length > 0 ? games[0].id : null, use_teams: false, team_size: 2, points_per_win: 3, group_size: 4, phases: 'single', advancers_count: 2, meet_twice: false, ffa_group_size: 4, ffa_advancers: 2, bracket_type: 'single_elim', pts_winner: defaultPts.pts_winner, pts_second: defaultPts.pts_second, pts_third: defaultPts.pts_third, pts_participation: defaultPts.pts_participation, pts_per_match: defaultPts.pts_per_match, lower_score_is_better: false, boolean_mode: false, allow_draws: false };
			}, 1000);
		} catch (e) {
			errorMsg = e.message || $t('wizard_create_error');
		} finally {
			creatingTournament = false;
		}
	}

	async function handleGameCreated(event) {
		const newGame = event.detail;
		// Proactively add new game to local games list if not already present
		if (newGame && newGame.id && !games.some(g => g.id === newGame.id)) {
			games = [...games, newGame];
		}
		if (onGameCreated) {
			await onGameCreated(newGame.id);
		}
		config.game_id = newGame.id;
		showAddGameModal = false;
	}
</script>

<div class="steps-indicator">
	<span class={step === 1 ? 'active' : ''}>{$t('admin_tourneys_wizard_general')}</span>
	<span class={step === 2 ? 'active' : ''}>{$t('admin_tourneys_wizard_format')}</span>
	<span class={step === 3 ? 'active' : ''}>{$t('admin_tourneys_wizard_brackets')}</span>
</div>

<div class="step-box">
	{#if step === 1}
		<div class="flex-col">
			<label>{$t('admin_tourneys_wizard_name_lbl')} <span class="opt-label">{$t('admin_tourneys_wizard_name_hint')}</span></label>
			<input type="text" bind:value={config.name} placeholder="{$t('admin_tourneys_wizard_game_placeholder')}" />
			
			<label>{$t('admin_tourneys_wizard_game_lbl')}</label>
			<div class="game-select-row">
				<select bind:value={config.game_id}>
					<option value={null}>{$t('admin_tourneys_wizard_select_game')}</option>
					{#each games as g}
						<option value={g.id}>{g.name}</option>
					{/each}
				</select>
				<button type="button" class="btn-add-game-inline" on:click={() => showAddGameModal = true} title="{$t('admin_games_add')}" aria-label="{$t('admin_games_add')}"><Icon name="plus" size={18} /></button>
			</div>
			
			{#if errorMsg}
				<div class="error-banner">{errorMsg}</div>
			{/if}

			<div class="nav-btns">
				{#if onCancel}
					<button class="btn-secondary" on:click={onCancel}>{$t('info_btn_cancel')}</button>
				{/if}
				<button class="btn-primary" on:click={() => step = 2} disabled={!config.game_id}>{$t('admin_tourneys_wizard_next')}</button>
			</div>
		</div>
	{:else if step === 2}
		<div class="flex-col">
			<label>{$t('admin_tourneys_wizard_mode_lbl')}</label>
			<div class="bracket-graphics-grid" style="grid-template-columns: 1fr 1fr;">
				<button class="graphic-card {!config.use_teams ? 'active' : ''}" on:click={() => config.use_teams = false}>
					<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
						<path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"></path>
						<circle cx="12" cy="7" r="4"></circle>
					</svg>
					<span>{$t('admin_tourneys_wizard_mode_solo')}</span>
				</button>
				<button class="graphic-card {config.use_teams ? 'active' : ''}" on:click={() => config.use_teams = true}>
					<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
						<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"></path>
						<circle cx="9" cy="7" r="4"></circle>
						<path d="M23 21v-2a4 4 0 0 0-3-3.87"></path>
						<path d="M16 3.13a4 4 0 0 1 0 7.75"></path>
					</svg>
					<span>{$t('admin_tourneys_wizard_mode_teams')}</span>
				</button>
			</div>

			{#if config.use_teams}
				<label>{$t('admin_tourneys_wizard_team_size')}</label>
				<input type="number" bind:value={config.team_size} min="2" max="16" />
			{/if}

			{#if errorMsg}
				<div class="error-banner">{errorMsg}</div>
			{/if}

			<div class="nav-btns">
				<button class="btn-secondary" on:click={() => step = 1}>{$t('admin_tourneys_wizard_prev')}</button>
				<button class="btn-primary" on:click={() => step = 3}>{$t('admin_tourneys_wizard_next')}</button>
			</div>
		</div>
	{:else}
		<div class="flex-col">
			<label>{$t('admin_tourneys_wizard_format_lbl')}</label>
			<div class="bracket-graphics-grid">
				<button class="graphic-card {config.bracket_type === 'single_elim' ? 'active' : ''}" on:click={() => config.bracket_type = 'single_elim'}>
					<svg viewBox="0 0 100 60" fill="none" stroke="currentColor" stroke-width="3">
						<path d="M10 10h20v20H10m20-10h20v30H30m20-15h20m-60 30h20"/>
					</svg>
					<span>{$t('admin_tourneys_wizard_format_single')}</span>
				</button>
				<button class="graphic-card {config.bracket_type === 'double_elim' ? 'active' : ''}" on:click={() => config.bracket_type = 'double_elim'}>
					<svg viewBox="0 0 100 60" fill="none" stroke="currentColor" stroke-width="3">
						<path d="M10 10h20v20H10m20-10h20v20m-20 20h20v-20m-40 30h20m30-30h20"/>
						<path d="M40 35l10-15" stroke-dasharray="2 2"/>
					</svg>
					<span>{$t('admin_tourneys_wizard_format_double')}</span>
				</button>
				<button class="graphic-card {config.bracket_type === 'round_robin' ? 'active' : ''}" on:click={() => config.bracket_type = 'round_robin'}>
					<svg viewBox="0 0 100 60" fill="none" stroke="currentColor" stroke-width="3">
						<circle cx="50" cy="30" r="15"/>
						<path d="M30 30a20 20 0 0 1 40 0"/>
						<path d="M70 30a20 20 0 0 1-40 0" stroke-dasharray="4 4"/>
					</svg>
					<span>{$t('admin_tourneys_wizard_format_championship')}</span>
				</button>
				<button class="graphic-card {config.bracket_type === 'ffa' ? 'active' : ''}" on:click={() => config.bracket_type = 'ffa'}>
					<svg viewBox="0 0 100 60" fill="none" stroke="currentColor" stroke-width="3">
						<rect x="15" y="32" width="14" height="23" rx="2"/>
						<rect x="43" y="17" width="14" height="38" rx="2"/>
						<rect x="71" y="40" width="14" height="15" rx="2"/>
						<circle cx="22" cy="26" r="4"/><circle cx="50" cy="11" r="4"/><circle cx="78" cy="34" r="4"/>
					</svg>
					<span>{$t('tourneys_format_ffa')}</span>
				</button>
			</div>

			{#if config.bracket_type === 'single_elim' || config.bracket_type === 'double_elim'}
				<label>{$t('wizard_phases_lbl')}</label>
				<div class="phases-row">
					<button type="button" class="phase-opt {config.phases !== 'double' ? 'active' : ''}" on:click={() => config.phases = 'single'}>{$t('wizard_phases_direct')}</button>
					<button type="button" class="phase-opt {config.phases === 'double' ? 'active' : ''}" on:click={() => config.phases = 'double'}>{$t('wizard_phases_groups')}</button>
				</div>
				{#if config.phases === 'double'}
					<div class="glass-inner p-4 mt-2">
						<div class="grid-2">
							<div><label for="wiz-group-size">{$t('admin_tourneys_wizard_group_size')}</label><input id="wiz-group-size" type="number" bind:value={config.group_size} min="2" max="16" /></div>
							<div><label for="wiz-advancers">{$t('admin_tourneys_wizard_advancers')}</label><input id="wiz-advancers" type="number" bind:value={config.advancers_count} min="1" max="8" /></div>
						</div>
						{#if Number(config.advancers_count) === 1}
							<p class="wiz-hint">{$t('wizard_one_advancer_hint', { min: (Number(config.group_size) || 4) + 2 })}</p>
						{/if}
						<label class="score-invert-label mt-2">
							<input type="checkbox" bind:checked={config.meet_twice} />
							{$t('tournaments.config.meet_twice')}
						</label>
						<label class="score-invert-label">
							<input type="checkbox" bind:checked={config.allow_draws} />
							{$t('admin_tourneys_wizard_opt_draws')}
						</label>
					</div>
				{/if}
			{/if}

			{#if config.bracket_type === 'round_robin'}
				<div class="glass-inner p-4 mt-2">
					<div class="grid-2">
						<div><label>{$t('tournaments.config.group_size')}</label><input type="number" bind:value={config.group_size} min="2" /></div>
					</div>
					<label class="score-invert-label mt-2">
						<input type="checkbox" bind:checked={config.meet_twice} />
						{$t('tournaments.config.meet_twice')}
					</label>
				</div>
			{/if}

			{#if config.bracket_type === 'ffa'}
				<div class="glass-inner p-4 mt-2">
					<div class="grid-2">
						<div><label>{$t('tournaments.config.ffa_group_size')}</label><input type="number" bind:value={config.ffa_group_size} min="2" /></div>
						<div><label>{$t('tournaments.config.ffa_advancers')}</label><input type="number" bind:value={config.ffa_advancers} min="1" /></div>
					</div>
				</div>
			{/if}

			<!-- win / loss buttons and "the lower score wins" contradict each other: one turns the other off -->
			<label class="score-invert-label">
				<input type="checkbox" bind:checked={config.lower_score_is_better} on:change={() => { if (config.lower_score_is_better) config.boolean_mode = false; }} />
				{$t('admin_tourneys_wizard_opt_reverse')} <span class="text-dim text-xs">{$t('admin_tourneys_wizard_opt_reverse_desc')}</span>
			</label>

			<label class="score-invert-label">
				<input type="checkbox" bind:checked={config.boolean_mode} on:change={() => { if (config.boolean_mode) config.lower_score_is_better = false; }} />
				{$t('admin_tourneys_wizard_opt_boolean')} <span class="text-dim text-xs">{$t('admin_tourneys_wizard_opt_boolean_desc')}</span>
			</label>

			{#if config.bracket_type === 'round_robin'}
			<label class="score-invert-label">
				<input type="checkbox" bind:checked={config.allow_draws} />
				{$t('admin_tourneys_wizard_opt_draws')} <span class="text-dim text-xs">{$t('admin_tourneys_wizard_opt_draws_desc')}</span>
			</label>
			{/if}

			<details class="pts-config glass-inner" open>
				<summary><Icon name="medal" size={16} /> {$t('admin_tourneys_wizard_points_lbl')}</summary>
				<div class="pts-grid">
					<div class="pts-field">
						<label>{$t('admin_tourneys_wizard_points_1st')}</label>
						<input type="number" bind:value={config.pts_winner} min="0" />
					</div>
					<div class="pts-field">
						<label>{$t('admin_tourneys_wizard_points_2nd')}</label>
						<input type="number" bind:value={config.pts_second} min="0" />
					</div>
					<div class="pts-field">
						<label>{$t('admin_tourneys_wizard_points_3rd')}</label>
						<input type="number" bind:value={config.pts_third} min="0" />
					</div>
					<div class="pts-field">
						<label>{$t('admin_tourneys_wizard_points_part')}</label>
						<input type="number" bind:value={config.pts_participation} min="0" />
					</div>
					<div class="pts-field">
						<label>{$t('admin_tourneys_wizard_points_bonus')}</label>
						<input type="number" bind:value={config.pts_per_match} min="0" step="0.1" />
					</div>
				</div>
				<p class="pts-hint">{$t('admin_tourneys_wizard_points_hint')}</p>
			</details>

			{#if errorMsg}
				<div class="error-banner">{errorMsg}</div>
			{/if}

			<div class="nav-btns">
				<button class="btn-secondary" on:click={() => step = 2}>{$t('admin_tourneys_wizard_prev')}</button>
				<button class="btn-primary btn-ic {creatingTournament ? 'btn-success-anim' : ''}" on:click={saveTournament} disabled={creatingTournament}>
					<Icon name={creatingTournament ? 'hourglass' : 'check'} size={16} /> {creatingTournament ? $t('distillation_loading') : $t('admin_tourneys_wizard_submit')}
				</button>
			</div>
		</div>
	{/if}
</div>

<AddGameModal 
	show={showAddGameModal} 
	on:close={() => showAddGameModal = false} 
	on:success={handleGameCreated} 
	on:toast={(e) => dispatch('toast', e.detail)}
/>

<style>
	.flex-col { display: flex; flex-direction: column; gap: 0.8rem; }
	.opt-label { font-weight: 400; font-size: 0.75rem; color: var(--text-muted); }
	.steps-indicator { display: flex; gap: 1rem; margin-bottom: 1.5rem; justify-content: center; }
	.steps-indicator span { font-size: 0.8125rem; color: var(--text-dim); font-weight: 600; padding: 0.35rem 0.8rem; border-radius: var(--radius-md); border: 1px solid transparent; transition: color 0.15s, background 0.15s; }
	.steps-indicator span.active { color: var(--accent); border-color: var(--accent); background: var(--accent-soft); }
	
	.step-box { display: flex; flex-direction: column; }
	
	.bracket-graphics-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 0.6rem; margin-bottom: 0.5rem; }
	.graphic-card {
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		gap: 0.5rem;
		padding: 0.8rem;
		background: rgba(255, 255, 255, 0.02);
		border: 1px solid var(--glass-border);
		border-radius: var(--radius-lg);
		cursor: pointer;
		transition: all 0.2s;
		color: var(--text-dim);
	}
	.graphic-card svg { width: 36px; height: 36px; stroke: currentColor; opacity: 0.6; transition: all 0.2s; }
	.graphic-card span { font-size: 0.8125rem; font-weight: 600; }
	.graphic-card:hover { border-color: color-mix(in srgb, var(--accent) 40%, transparent); color: var(--text-main); }
	.graphic-card:hover svg { opacity: 0.9; }
	.graphic-card.active {
		background: var(--accent-soft);
		border-color: var(--accent);
		color: var(--accent);
	}
	.graphic-card.active svg { stroke: var(--accent); opacity: 1; }

	.score-invert-label { display: flex; align-items: flex-start; flex-wrap: wrap; gap: 0.5rem; font-size: 0.875rem; font-weight: 600; color: var(--text-main); cursor: pointer; margin: 0.4rem 0; text-transform: none; letter-spacing: 0; }
	.score-invert-label input[type="checkbox"] { width: 16px; height: 16px; margin-top: 0.15rem; accent-color: var(--accent); cursor: pointer; }

	.phases-row { display: flex; gap: 2px; padding: 3px; background: var(--surface-sunken); border: 1px solid var(--glass-border); border-radius: var(--radius-md); }
	.phase-opt { flex: 1; padding: 0.45rem 0.7rem; font-size: 0.8125rem; font-weight: 600; font-family: var(--font-main); border: 1px solid transparent; border-radius: calc(var(--radius-md) - 2px); background: transparent; color: var(--text-dim); cursor: pointer; }
	.phase-opt:hover { color: var(--text-main); }
	.wiz-hint { margin: 0.5rem 0 0; font-size: 0.75rem; line-height: 1.4; color: var(--text-muted); }
	.phase-opt.active { background: var(--accent-soft); border-color: var(--accent); color: var(--accent); }
	.glass-inner { background: var(--surface-sunken); border: 1px solid var(--glass-border); border-radius: var(--radius-lg); padding: 0.8rem; }
	.grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 0.8rem; }
	.p-4 { padding: 1rem; }
	.mt-2 { margin-top: 0.5rem; }

	/* Points Config */
	.pts-config { margin-top: 0.75rem; padding: 0.75rem; border-radius: var(--radius-lg); }
	.pts-config summary { cursor: pointer; display: flex; align-items: center; gap: 0.4rem; font-weight: 700; font-size: 0.875rem; color: var(--text-main); margin-bottom: 0.6rem; outline: none; }
	.pts-config summary :global(svg) { color: var(--accent); }
	.pts-grid { display: grid; grid-template-columns: repeat(5, 1fr); gap: 0.5rem; }
	.pts-field { display: flex; flex-direction: column; gap: 0.3rem; }
	.pts-field label { 
		font-size: 0.75rem; 
		font-weight: 600; 
		color: var(--text-dim); 
		text-align: center; 
		text-transform: none; 
		letter-spacing: 0; 
		display: flex; 
		align-items: center; 
		justify-content: center; 
		gap: 0.25rem;
		white-space: nowrap;
	}
	.pts-field input { width: 100%; padding: 0.4rem; text-align: center; font-size: 0.875rem; font-weight: 800; background: var(--surface-sunken); border: 1px solid var(--glass-border); border-radius: 6px; color: var(--accent); outline: none; }
	.pts-field input:focus { border-color: var(--accent); }
	.pts-hint { font-size: 0.75rem; color: var(--text-dim); margin-top: 0.4rem; font-style: italic; line-height: 1.3; }

	.error-banner { background: rgba(239, 68, 68, 0.15); border: 1px solid rgba(239, 68, 68, 0.3); color: var(--danger); padding: 0.6rem; border-radius: var(--radius-md); font-size: 0.8125rem; font-weight: 600; text-align: center; margin-top: 0.5rem; }

	.nav-btns { display: flex; justify-content: flex-end; gap: 0.6rem; margin-top: 1rem; }
	.btn-ic { display: inline-flex; align-items: center; gap: 0.4rem; }

	/* Success animation on create button */
	.btn-success-anim { background: #15803d !important; box-shadow: var(--btn-inset) !important; }

	label { font-size: 0.8125rem; font-weight: 600; color: var(--text-dim); }
	input[type="text"],
	input[type="number"],
	select {
		width: 100%;
		padding: 0.5rem 0.75rem;
		border-radius: var(--radius-md);
		border: 1px solid var(--glass-border);
		background: var(--input-bg);
		color: var(--input-color);
		font-size: 0.875rem;
		outline: none;
		transition: border-color 0.15s;
	}
	input:focus,
	select:focus {
		border-color: var(--accent);
	}

	.game-select-row { display: flex; gap: 0.5rem; }
	.game-select-row select { flex: 1; }
	.btn-add-game-inline {
		width: 38px;
		height: 38px;
		display: flex;
		align-items: center;
		justify-content: center;
		background: var(--accent-soft);
		border: 1px dashed color-mix(in srgb, var(--accent) 30%, transparent);
		color: var(--accent);
		border-radius: var(--radius-md);
		cursor: pointer;
		transition: all 0.2s;
		flex-shrink: 0;
	}
	.btn-add-game-inline:hover {
		background: color-mix(in srgb, var(--accent) 20%, transparent);
		border-style: solid;
	}
</style>
