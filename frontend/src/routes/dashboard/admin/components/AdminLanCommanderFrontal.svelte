<script>
	// Game sharing between the PCs of the LAN, as the organiser chooses it (backend routers/lancommander_frontal.py):
	// off, verified (Alanbix Pilote's relay, with the archive's hash) or full (also the games installed from the
	// LANCommander client, through a frontal Caddy, without that hash check). The full level is to go away once
	// LANCommander shares games between its clients itself (its issue #150, planned for 2.3).
	import { onMount } from 'svelte';
	import { get } from 'svelte/store';
	import { api } from '$lib/api';
	import { t } from '$lib/i18nStore';
	import Icon from '$lib/components/Icon.svelte';

	let { toast = (msg, type) => {} } = $props();

	const MODES = ['off', 'verified', 'full'];

	let mode = $state('verified');
	let url = $state('');
	let saved = $state({ mode: 'verified', url: '' });
	let saving = $state(false);
	let error = $state('');
	let caddy = $state('');
	let copied = $state(false);

	let changed = $derived(mode !== saved.mode || (mode === 'full' && url.trim() !== saved.url));

	onMount(async () => {
		try { apply(await api.get('/lancommander/frontal')); } catch {}
		loadCaddy();
	});

	function apply(view) {
		saved = { mode: view.mode, url: view.url || '' };
		mode = saved.mode;
		url = saved.url;
	}

	async function loadCaddy() {
		try {
			caddy = (await api.get(`/lancommander/frontal/caddyfile?alanbix=${encodeURIComponent(window.location.origin)}`)).caddyfile;
		} catch {}
	}

	async function save() {
		saving = true;
		error = '';
		try {
			apply(await api.put('/lancommander/frontal', { mode, url: url.trim() }));
			toast(get(t)(`admin_lancommander_share_saved_${saved.mode}`), 'success');
			loadCaddy();
		} catch (err) {
			const key = `admin_lancommander_share_error_${err?.code || ''}`;
			const text = get(t)(key);
			error = text !== key ? text : get(t)('admin_error_save');
		} finally {
			saving = false;
		}
	}

	async function copy() {
		try {
			await navigator.clipboard.writeText(caddy);
			copied = true;
			setTimeout(() => { copied = false; }, 2000);
		} catch {}
	}
</script>

<div class="lc-block">
	<h4>{$t('admin_lancommander_share_title')}</h4>
	<p class="lc-hint">{$t('admin_lancommander_share_hint')}</p>
	<div class="lc-modes" role="radiogroup" aria-label={$t('admin_lancommander_share_title')}>
		{#each MODES as option}
			<label class="lc-mode" class:active={mode === option}>
				<input type="radio" name="lc-share-mode" value={option} bind:group={mode} />
				<span class="lc-mode-text">
					<strong>{$t(`admin_lancommander_share_${option}`)}</strong>
					<span>{$t(`admin_lancommander_share_${option}_desc`)}</span>
				</span>
			</label>
		{/each}
	</div>

	{#if mode === 'full'}
		<p class="lc-warning">
			<Icon name="alert-triangle" size={14} />
			<span>{$t('admin_lancommander_share_full_warning')}</span>
		</p>
		<label class="lc-field">
			<span>{$t('admin_lancommander_frontal_label')}</span>
			<input type="text" bind:value={url} placeholder={$t('admin_lancommander_frontal_placeholder')} />
		</label>
		<p class="lc-hint">{$t('admin_lancommander_frontal_url_hint')}</p>
	{/if}

	<div class="lc-row">
		<button type="button" class="btn-primary" disabled={saving || !changed} onclick={save}>
			{$t('admin_lancommander_frontal_save')}
		</button>
		{#if error}<span class="lc-error">{error}</span>{/if}
	</div>

	{#if mode === 'full'}
		<details class="lc-caddy">
			<summary>{$t('admin_lancommander_frontal_caddy')}</summary>
			<p class="lc-hint">{$t('admin_lancommander_frontal_caddy_hint')}</p>
			<div class="lc-caddy-box">
				<pre>{caddy}</pre>
				<button type="button" class="lc-copy-btn" onclick={copy} aria-label={$t('admin_lancommander_copy')} title={$t('admin_lancommander_copy')}>
					<Icon name={copied ? 'check' : 'copy'} size={14} />
				</button>
			</div>
			<p class="lc-hint">{$t('admin_lancommander_frontal_beacon')}</p>
			<p class="lc-hint">{$t('admin_lancommander_frontal_rollback')}</p>
		</details>
	{/if}
</div>

<style>
	.lc-block { display: flex; flex-direction: column; gap: 0.5rem; padding-top: 0.8rem; border-top: 1px solid var(--glass-border); }
	.lc-block h4 { margin: 0; font-family: var(--font-title); font-size: 0.88rem; font-weight: 700; color: var(--text-main); }
	.lc-hint { margin: 0; font-size: 0.76rem; color: var(--text-muted); line-height: 1.45; }
	.lc-modes { display: flex; flex-direction: column; gap: 0.4rem; }
	.lc-mode { display: flex; gap: 0.55rem; align-items: flex-start; padding: 0.55rem 0.65rem; border: 1px solid var(--glass-border); border-radius: var(--radius-md); cursor: pointer; }
	.lc-mode.active { border-color: var(--accent); background: var(--hover-tint); }
	.lc-mode input { margin-top: 0.2rem; flex-shrink: 0; }
	.lc-mode-text { display: flex; flex-direction: column; gap: 0.15rem; min-width: 0; }
	.lc-mode-text strong { font-size: 0.82rem; color: var(--text-main); }
	.lc-mode-text span { font-size: 0.76rem; color: var(--text-muted); line-height: 1.4; }
	.lc-warning { display: flex; gap: 0.45rem; align-items: flex-start; margin: 0; padding: 0.55rem 0.65rem; border-radius: var(--radius-md); border: 1px solid var(--warning); color: var(--text-main); font-size: 0.78rem; line-height: 1.45; }
	.lc-warning :global(svg) { color: var(--warning); flex-shrink: 0; margin-top: 0.1rem; }
	.lc-field { display: flex; flex-direction: column; gap: 0.25rem; font-size: 0.78rem; color: var(--text-dim); }
	.lc-row { display: flex; flex-wrap: wrap; gap: 0.5rem; align-items: center; }
	.lc-error { font-size: 0.78rem; color: var(--danger); }
	.lc-caddy summary { cursor: pointer; font-size: 0.8rem; font-weight: 600; color: var(--text-dim); }
	.lc-caddy[open] { display: flex; flex-direction: column; gap: 0.4rem; }
	.lc-caddy-box { position: relative; min-width: 0; }
	.lc-caddy-box pre { margin: 0; padding: 0.6rem 2.6rem 0.6rem 0.7rem; border-radius: var(--radius-md); background: var(--hover-tint); color: var(--text-main); font-size: 0.72rem; line-height: 1.45; overflow-x: auto; tab-size: 4; }
	.lc-copy-btn { position: absolute; top: 0.4rem; right: 0.4rem; display: inline-flex; align-items: center; justify-content: center; width: 1.9rem; height: 1.9rem; border-radius: 6px; border: 1px solid var(--glass-border); background: var(--glass-bg); color: var(--text-dim); cursor: pointer; }
	.lc-copy-btn:hover { color: var(--accent); border-color: var(--accent); }
</style>
