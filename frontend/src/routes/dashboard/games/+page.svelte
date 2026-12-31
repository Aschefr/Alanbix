<script>
	// "My games", when the LAN uses a LANCommander server (backend routers/lancommander.py): the player's
	// tournaments, their PC (Alanbix Pilote), and every game of the LAN with its state and size.
	import { onMount, onDestroy } from 'svelte';
	import { get } from 'svelte/store';
	import { api } from '$lib/api';
	import { t, currentLang } from '$lib/i18nStore';
	import { wsMessageStore } from '$lib/ws';
	import Icon from '$lib/components/Icon.svelte';
	import PiloteApproval from './PiloteApproval.svelte';
	import GamesTable from './GamesTable.svelte';
	import DiskBar from './DiskBar.svelte';

	let loading = true;
	let prep = null; // { enabled, server_url, account, games, other_games, pilote, share, disk }
	let sizes = {};  // LANCommander game id -> { download, installed } (bytes), or null when unknown
	let codeError = '';
	let asking = false;
	let downloaded = false;
	// Alanbix Pilote runs on the PC: on a phone, or on a system it has no version for, the page says so
	const agent = typeof navigator !== 'undefined' ? navigator.userAgent : '';
	const platform = /Windows/i.test(agent) ? 'windows' : (/Linux/i.test(agent) && !/Android/i.test(agent)) ? 'linux' : '';
	const onComputer = !/Android|iPhone|iPad/i.test(agent);
	const PILOTE_STEPS = ['network', 'launcher', 'games'];

	$: games = prep?.games || [];
	$: linked = games.filter(g => g.status !== 'unlinked');
	$: installed = linked.filter(g => g.status === 'installed').length;
	$: pcReady = linked.length > 0 && installed === linked.length;
	$: piloteSteps = PILOTE_STEPS.filter(step => prep?.pilote?.steps?.[step]).map(step => ({ step, ...prep.pilote.steps[step] }));

	async function load() {
		try { prep = await api.get('/lancommander/me'); } catch { prep = { enabled: false }; }
		loading = false;
		// Asked apart: LANCommander answers it, and a slow one must not hold the page
		if (prep?.enabled) api.get('/lancommander/me/sizes').then(res => (sizes = res.sizes || {})).catch(() => {});
	}

	onMount(load);

	const unsub = wsMessageStore.subscribe(msg => {
		if (msg?.type === 'lancommander_updated' && msg.paired) downloaded = false; // the script is at work: its steps show instead
		if (msg?.type === 'lancommander_updated' || msg?.type === 'config_updated' || msg?.type?.startsWith('tournament')) load();
	});
	onDestroy(unsub);

	function failureText(err, fallback) {
		const key = `lancommander_error_${(err?.code || '').replace('lancommander_', '')}`;
		const text = get(t)(key);
		return text !== key ? text : get(t)(fallback);
	}

	// The file comes with this site's address and a fresh code inside: nothing to type
	async function downloadPilote() {
		asking = true;
		codeError = '';
		try {
			const res = await api.post('/lancommander/pilote', { platform, origin: window.location.origin, lang: get(currentLang) });
			const link = document.createElement('a');
			link.href = URL.createObjectURL(new Blob([res.content], { type: 'application/octet-stream' }));
			link.download = res.filename;
			link.click();
			URL.revokeObjectURL(link.href);
			downloaded = true;
			load();
		} catch (err) {
			codeError = failureText(err, 'prep_code_error');
		} finally {
			asking = false;
		}
	}

</script>

<div class="prep-page animate-in">
	<header class="prep-header">
		<h1 class="title-premium page-title-icon"><Icon name="gamepad" size={22} /> {$t('prep_title')}</h1>
		<p class="prep-lead">{$t('prep_lead')}</p>
	</header>

	{#if loading}
		<p class="prep-note">{$t('common_loading')}</p>
	{:else if !prep?.enabled}
		<div class="prep-card glass"><p class="prep-note">{$t('prep_off')}</p></div>
	{:else}
		<PiloteApproval />
		<section class="prep-card glass" class:done={games.length > 0}>
			<div class="prep-step">
				<span class="prep-mark"><Icon name={games.length > 0 ? 'check-circle' : 'trophy'} size={18} /></span>
				<div class="prep-step-text">
					<h2>{$t('prep_step_tournaments')}</h2>
					<p>{games.length > 0 ? $t('prep_step_tournaments_done', { count: games.length }) : $t('prep_step_tournaments_todo')}</p>
				</div>
				<a class="btn-secondary prep-action" href="/dashboard/tournaments">{$t('prep_step_tournaments_btn')}</a>
			</div>
		</section>

		<section class="prep-card glass" class:done={pcReady}>
			<div class="prep-step">
				<span class="prep-mark"><Icon name={pcReady ? 'check-circle' : 'monitor'} size={18} /></span>
				<div class="prep-step-text">
					<h2>{$t('prep_step_pc')}</h2>
					<p>{pcReady ? $t('prep_step_pc_done') : $t('prep_step_pc_todo')}</p>
				</div>
				{#if platform}
					<button type="button" class="btn-primary prep-action" disabled={asking} on:click={downloadPilote}>
						<Icon name="download" size={15} /> {$t('prep_pilote_download')}
					</button>
				{/if}
			</div>
			{#if !platform}
				<p class="prep-note">{$t('prep_pilote_other_system')}</p>
			{:else if downloaded}
				<p class="prep-note prep-next"><Icon name="info" size={15} /> {$t(platform === 'linux' ? 'prep_pilote_downloaded_linux' : 'prep_pilote_downloaded')}</p>
			{/if}
			{#if platform === 'windows' && !pcReady}
				<!-- Said here because Smart App Control, when on, blocks Alanbix Pilote itself -->
				<details class="prep-smart">
					<summary>{$t('prep_smart_title')}</summary>
					<p>{$t('prep_smart_why')}</p>
					<p>{$t('prep_smart_where')}</p>
					<p>{$t('prep_smart_after')}</p>
				</details>
			{/if}
			{#if piloteSteps.length > 0}
				<ul class="prep-pilote" aria-label="Alanbix Pilote"> <!-- i18n-ignore: product name -->
					{#each piloteSteps as item (item.step)}
						<li class="state-{item.state}">
							<Icon name={item.state === 'done' ? 'check-circle' : item.state === 'failed' ? 'x-circle' : item.state === 'skipped' || item.state === 'removed' ? 'minus' : 'hourglass'} size={15} />
							<span class="prep-pilote-name">{$t(`prep_pilote_step_${item.step}`)}</span>
							<span class="prep-pilote-detail">{item.detail || $t(`prep_pilote_state_${item.state}`)}</span>
						</li>
					{/each}
				</ul>
			{/if}
			{#if prep.disk}
				<DiskBar disk={prep.disk} {games} otherGames={prep.other_games || []} {sizes} copies={prep.share?.copies || {}} />
			{/if}
			{#if codeError}
				<p class="prep-error"><Icon name="x-circle" size={15} /> {codeError}</p>
			{/if}
		</section>

		<section class="prep-card glass" class:done={pcReady}>
			<div class="prep-step">
				<span class="prep-mark"><Icon name={pcReady ? 'check-circle' : 'gamepad'} size={18} /></span>
				<div class="prep-step-text">
					<h2>{$t('prep_step_games')}</h2>
					<p>
						{#if games.length === 0}{$t('prep_step_games_none')}
						{:else if linked.length === 0}{$t('prep_step_games_unlinked_only')}
						{:else}{$t('prep_step_games_count', { done: installed, total: linked.length })}{/if}
					</p>
				</div>
			</div>
			{#if games.length > 0 || prep.other_games?.length}
				<GamesTable {games} otherGames={prep.other_games || []} {sizes} share={prep.share || {}} {onComputer} piloteLink={!!prep.pilote_link} onPilote={platform ? downloadPilote : () => {}} />
				{#if games.some(g => g.status === 'unlinked')}
					<p class="prep-note">{$t('prep_unlinked_hint')}</p>
				{/if}
			{/if}
		</section>
	{/if}
</div>

<style>
	.prep-page { display: flex; flex-direction: column; gap: 0.8rem; width: 100%; max-width: 1040px; margin: 0 auto; }
	.prep-header h1 { margin: 0; font-size: var(--fs-page); }
	.prep-lead { margin: 0.3rem 0 0; font-size: 0.85rem; color: var(--text-muted); line-height: 1.45; }
	.prep-card { border-radius: var(--radius-lg); border: 1px solid var(--glass-border); padding: 0.9rem 1rem; display: flex; flex-direction: column; gap: 0.7rem; }
	.prep-step { display: flex; align-items: center; gap: 0.75rem; flex-wrap: wrap; }
	.prep-mark { width: 34px; height: 34px; display: flex; align-items: center; justify-content: center; border-radius: var(--radius-md); background: var(--accent-soft); color: var(--accent); flex-shrink: 0; }
	.prep-card.done .prep-mark { background: rgba(16, 185, 129, 0.14); color: var(--success); }
	.prep-step-text { flex: 1; min-width: 12rem; }
	.prep-step-text h2 { margin: 0; font-family: var(--font-title); font-size: 0.98rem; font-weight: 700; color: var(--text-main); }
	.prep-step-text p { margin: 0.15rem 0 0; font-size: 0.8rem; color: var(--text-muted); line-height: 1.45; }
	.prep-action { flex-shrink: 0; text-decoration: none; }
	.prep-action { display: inline-flex; align-items: center; justify-content: center; gap: 0.4rem; }
	.prep-next { display: flex; align-items: flex-start; gap: 0.4rem; color: var(--text-main); }
	.prep-smart { font-size: 0.8rem; color: var(--text-muted); line-height: 1.45; }
	.prep-smart summary { cursor: pointer; font-weight: 700; color: var(--text-main); }
	.prep-smart p { margin: 0.4rem 0 0; }
	.prep-pilote { list-style: none; margin: 0; padding: 0.55rem 0.7rem; display: flex; flex-direction: column; gap: 0.35rem; border-radius: var(--radius-md); background: var(--surface-sunken); border: 1px solid var(--glass-border); }
	.prep-pilote li { display: flex; align-items: center; gap: 0.45rem; font-size: 0.8rem; color: var(--text-muted); min-width: 0; }
	.prep-pilote li.state-running { color: var(--accent); }
	.prep-pilote li.state-done { color: var(--success); }
	.prep-pilote li.state-failed { color: var(--danger); }
	.prep-pilote-name { font-weight: 700; color: var(--text-main); flex-shrink: 0; }
	.prep-pilote-detail { min-width: 0; overflow-wrap: anywhere; }
	.prep-note { margin: 0; font-size: 0.8rem; color: var(--text-muted); line-height: 1.45; }
	.prep-error { margin: 0; display: flex; align-items: flex-start; gap: 0.4rem; font-size: 0.8rem; color: var(--danger); line-height: 1.45; }

	@media (max-width: 480px) {
		.prep-action { width: 100%; text-align: center; }
	}
</style>
