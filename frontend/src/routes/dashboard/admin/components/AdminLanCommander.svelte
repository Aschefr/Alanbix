<script>
	// Link with a LANCommander server (backend routers/lancommander.py): its address, the webhook to
	// declare there, and which LANCommander game each game of Alanbix is.
	import { onMount } from 'svelte';
	import { get } from 'svelte/store';
	import { api } from '$lib/api';
	import { t } from '$lib/i18nStore';
	import Icon from '$lib/components/Icon.svelte';
	import AdminLanCommanderServers from './AdminLanCommanderServers.svelte';
	import AdminLanCommanderCheck from './AdminLanCommanderCheck.svelte';
	import AdminLanCommanderFrontal from './AdminLanCommanderFrontal.svelte';

	export let toast = (msg, type) => {};

	let url = '';
	let enabled = false;
	let secret = '';
	let webhookPath = '';
	let webhookEvents = [];
	let saving = false;
	let result = null; // { ok, message } after a save
	let games = [];
	let lcGames = [];
	let gamesError = '';
	let copied = '';

	$: webhookUrl = webhookPath && typeof window !== 'undefined' ? window.location.origin + webhookPath : '';

	onMount(async () => {
		try { apply(await api.get('/lancommander/config')); } catch {}
		if (enabled) loadGames();
	});

	function apply(config) {
		url = config.url || '';
		enabled = !!config.enabled;
		secret = config.webhook_secret || '';
		webhookPath = config.webhook_path || '';
		webhookEvents = config.webhook_events || [];
	}

	function failure(err) {
		const key = `lancommander_error_${(err?.code || '').replace('lancommander_', '')}`;
		const text = get(t)(key);
		return text !== key ? text : (err?.message || get(t)('admin_error_save'));
	}

	async function save(nextEnabled = enabled) {
		saving = true;
		result = null;
		try {
			const saved = await api.put('/lancommander/config', { url, enabled: nextEnabled });
			apply(saved);
			if (saved.reachable === true) result = { ok: true, message: get(t)('admin_lancommander_reachable') };
			else if (saved.reachable === false) result = { ok: false, message: failure(saved.error) };
			else toast(get(t)('admin_lancommander_saved'), 'success');
			if (saved.reachable) await loadGames();
		} catch (err) {
			result = { ok: false, message: failure(err) };
		} finally {
			saving = false;
		}
	}

	async function loadGames() {
		gamesError = '';
		try {
			const data = await api.get('/lancommander/games');
			games = data.games;
			lcGames = data.lancommander_games;
		} catch (err) {
			gamesError = failure(err);
		}
	}

	async function link(game, lancommanderId) {
		try {
			const saved = await api.put(`/lancommander/games/${game.id}`, { lancommander_id: lancommanderId });
			games = games.map(g => g.id === game.id ? { ...g, lancommander_id: saved.lancommander_id } : g);
		} catch {
			toast(get(t)('admin_error_save'), 'error');
			games = games; // the list shows the stored choice again
		}
	}

	async function copy(what, text) {
		try {
			await navigator.clipboard.writeText(text);
			copied = what;
			setTimeout(() => { if (copied === what) copied = ''; }, 2000);
		} catch {}
	}
</script>

<div class="lc">
	<div class="lc-row">
		<input type="text" aria-label={$t('admin_lancommander_url_label')} bind:value={url} placeholder={$t('admin_lancommander_url_placeholder')} />
		<button type="button" class="lc-switch" role="switch" aria-checked={enabled} class:active={enabled} disabled={saving || !url.trim()} on:click={() => save(!enabled)}>
			<span class="lc-switch-dot"></span>
			<span>{enabled ? $t('admin_lancommander_on') : $t('admin_lancommander_off')}</span>
		</button>
		<button type="button" class="btn-primary" disabled={saving} on:click={() => save()}>
			{saving ? $t('admin_lancommander_saving') : $t('admin_lancommander_save')}
		</button>
	</div>

	{#if result}
		<div class="lc-result" class:ok={result.ok} role="status">
			<Icon name={result.ok ? 'check-circle' : 'x-circle'} size={16} />
			<span>{result.message}</span>
		</div>
	{/if}

	{#if enabled}
		<AdminLanCommanderCheck />

		<div class="lc-block">
			<h4>{$t('admin_lancommander_webhook_title')}</h4>
			<p class="lc-hint">{$t('admin_lancommander_webhook_hint')}</p>
			<div class="lc-copy">
				<span class="lc-copy-label">{$t('admin_lancommander_webhook_url')}</span>
				<code>{webhookUrl}</code>
				<button type="button" class="lc-copy-btn" on:click={() => copy('url', webhookUrl)} aria-label={$t('admin_lancommander_copy')} title={$t('admin_lancommander_copy')}>
					<Icon name={copied === 'url' ? 'check' : 'copy'} size={14} />
				</button>
			</div>
			<div class="lc-copy">
				<span class="lc-copy-label">{$t('admin_lancommander_webhook_secret')}</span>
				<code>{secret}</code>
				<button type="button" class="lc-copy-btn" on:click={() => copy('secret', secret)} aria-label={$t('admin_lancommander_copy')} title={$t('admin_lancommander_copy')}>
					<Icon name={copied === 'secret' ? 'check' : 'copy'} size={14} />
				</button>
			</div>
			<div class="lc-copy">
				<span class="lc-copy-label">{$t('admin_lancommander_webhook_events')}</span>
				<span class="lc-events">{#each webhookEvents as event}<code>{event}</code>{/each}</span>
			</div>
		</div>

		<div class="lc-block">
			<h4>{$t('admin_lancommander_games_title')}</h4>
			<p class="lc-hint">{$t('admin_lancommander_games_hint')}</p>
			{#if gamesError}
				<div class="lc-result" role="status"><Icon name="x-circle" size={16} /><span>{gamesError}</span></div>
			{:else if games.length === 0}
				<p class="lc-empty">{$t('admin_lancommander_games_none')}</p>
			{:else}
				<div class="lc-games">
					{#each games as game (game.id)}
						<label class="lc-game">
							<span class="lc-game-name">{game.name}</span>
							<select value={game.lancommander_id || ''} on:change={(e) => link(game, e.currentTarget.value)}>
								<option value="">{$t('admin_lancommander_games_unlinked')}</option>
								{#each lcGames as lcGame (lcGame.id)}
									<option value={lcGame.id}>{lcGame.title}</option>
								{/each}
								{#if game.lancommander_id && !lcGames.some(g => g.id === game.lancommander_id)}
									<option value={game.lancommander_id}>{$t('admin_lancommander_games_gone')}</option>
								{/if}
							</select>
						</label>
					{/each}
				</div>
			{/if}
		</div>

		<AdminLanCommanderServers {toast} />

		<AdminLanCommanderFrontal {toast} />
	{/if}
</div>

<style>
	.lc { display: flex; flex-direction: column; gap: 0.8rem; width: 100%; }
	.lc-row { display: flex; flex-wrap: wrap; gap: 0.5rem; align-items: center; }
	.lc-row input { flex: 1; min-width: 12rem; }
	.lc-switch { display: inline-flex; align-items: center; gap: 0.45rem; padding: 0.45rem 0.8rem; border-radius: var(--radius-md); border: 1px solid var(--glass-border); background: var(--glass-bg); color: var(--text-dim); font-size: 0.8rem; font-weight: 600; cursor: pointer; }
	.lc-switch:disabled { opacity: 0.5; cursor: default; }
	.lc-switch.active { border-color: var(--success); color: var(--success); }
	.lc-switch-dot { width: 0.55rem; height: 0.55rem; border-radius: 50%; background: currentColor; }
	.lc-result { display: flex; align-items: flex-start; gap: 0.5rem; padding: 0.6rem 0.8rem; border-radius: var(--radius-md); font-size: 0.82rem; line-height: 1.4; background: rgba(239, 68, 68, 0.1); border: 1px solid rgba(239, 68, 68, 0.3); color: var(--danger); }
	.lc-result.ok { background: rgba(16, 185, 129, 0.1); border-color: rgba(16, 185, 129, 0.3); color: var(--success); }
	.lc-block { display: flex; flex-direction: column; gap: 0.45rem; padding-top: 0.8rem; border-top: 1px solid var(--glass-border); }
	.lc-block h4 { margin: 0; font-family: var(--font-title); font-size: 0.88rem; font-weight: 700; color: var(--text-main); }
	.lc-hint, .lc-empty { margin: 0; font-size: 0.76rem; color: var(--text-muted); line-height: 1.45; }
	.lc-copy { display: flex; flex-wrap: wrap; align-items: center; gap: 0.4rem; min-width: 0; }
	.lc-copy-label { font-size: 0.75rem; font-weight: 700; color: var(--text-dim); min-width: 6.5rem; }
	.lc-copy code, .lc-events code { font-size: 0.74rem; padding: 0.2rem 0.4rem; border-radius: 6px; background: var(--hover-tint); color: var(--text-main); overflow-wrap: anywhere; min-width: 0; }
	.lc-events { display: flex; flex-wrap: wrap; gap: 0.3rem; min-width: 0; }
	.lc-copy-btn { display: inline-flex; align-items: center; justify-content: center; width: 1.9rem; height: 1.9rem; border-radius: 6px; border: 1px solid var(--glass-border); background: var(--glass-bg); color: var(--text-dim); cursor: pointer; flex-shrink: 0; }
	.lc-copy-btn:hover { color: var(--accent); border-color: var(--accent); }
	.lc-games { display: grid; grid-template-columns: repeat(auto-fill, minmax(15rem, 1fr)); gap: 0.5rem; }
	.lc-game { display: flex; flex-direction: column; gap: 0.25rem; min-width: 0; }
	.lc-game-name { font-size: 0.8rem; font-weight: 600; color: var(--text-main); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
	.lc-game select { width: 100%; min-width: 0; }
</style>
