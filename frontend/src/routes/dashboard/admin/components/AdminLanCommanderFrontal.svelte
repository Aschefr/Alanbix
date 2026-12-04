<script>
	// Optional frontal before LANCommander (backend routers/lancommander_frontal.py): when the organiser runs one,
	// the games a player installs from the LANCommander client itself may come from a PC of the LAN that shares
	// them. Its address goes here; the Caddy lines to use are shown to copy. Empty = off, as by default.
	import { onMount } from 'svelte';
	import { get } from 'svelte/store';
	import { api } from '$lib/api';
	import { t } from '$lib/i18nStore';
	import Icon from '$lib/components/Icon.svelte';

	let { toast = (msg, type) => {} } = $props();

	let url = $state('');
	let saved = $state('');
	let saving = $state(false);
	let caddy = $state('');
	let copied = $state(false);

	onMount(async () => {
		try { saved = url = (await api.get('/lancommander/frontal')).url || ''; } catch {}
		loadCaddy();
	});

	async function loadCaddy() {
		try {
			caddy = (await api.get(`/lancommander/frontal/caddyfile?alanbix=${encodeURIComponent(window.location.origin)}`)).caddyfile;
		} catch {}
	}

	async function save(next = url) {
		saving = true;
		try {
			saved = url = (await api.put('/lancommander/frontal', { url: next.trim() })).url || '';
			toast(get(t)(saved ? 'admin_lancommander_frontal_saved' : 'admin_lancommander_frontal_off_saved'), 'success');
		} catch {
			toast(get(t)('admin_error_save'), 'error');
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
	<h4>{$t('admin_lancommander_frontal_title')}</h4>
	<p class="lc-hint">{$t('admin_lancommander_frontal_hint')}</p>
	<div class="lc-row">
		<input type="text" aria-label={$t('admin_lancommander_frontal_label')} bind:value={url} placeholder={$t('admin_lancommander_frontal_placeholder')} />
		<button type="button" class="btn-primary" disabled={saving || url.trim() === saved} onclick={() => save()}>
			{$t('admin_lancommander_frontal_save')}
		</button>
		{#if saved}
			<button type="button" class="btn-secondary" disabled={saving} onclick={() => save('')}>{$t('admin_lancommander_frontal_turn_off')}</button>
		{/if}
	</div>
	<p class="lc-state" class:on={!!saved}>
		<Icon name={saved ? 'check-circle' : 'info'} size={14} />
		<span>{saved ? $t('admin_lancommander_frontal_on', { url: saved }) : $t('admin_lancommander_frontal_off')}</span>
	</p>
	<details class="lc-caddy">
		<summary>{$t('admin_lancommander_frontal_caddy')}</summary>
		<p class="lc-hint">{$t('admin_lancommander_frontal_caddy_hint')}</p>
		<div class="lc-caddy-box">
			<pre>{caddy}</pre>
			<button type="button" class="lc-copy-btn" onclick={copy} aria-label={$t('admin_lancommander_copy')} title={$t('admin_lancommander_copy')}>
				<Icon name={copied ? 'check' : 'copy'} size={14} />
			</button>
		</div>
		<p class="lc-hint">{$t('admin_lancommander_frontal_limits')}</p>
	</details>
</div>

<style>
	.lc-block { display: flex; flex-direction: column; gap: 0.45rem; padding-top: 0.8rem; border-top: 1px solid var(--glass-border); }
	.lc-block h4 { margin: 0; font-family: var(--font-title); font-size: 0.88rem; font-weight: 700; color: var(--text-main); }
	.lc-hint { margin: 0; font-size: 0.76rem; color: var(--text-muted); line-height: 1.45; }
	.lc-row { display: flex; flex-wrap: wrap; gap: 0.5rem; align-items: center; }
	.lc-row input { flex: 1; min-width: 12rem; }
	.lc-state { display: flex; align-items: center; gap: 0.4rem; margin: 0; font-size: 0.78rem; color: var(--text-dim); }
	.lc-state.on { color: var(--success); }
	.lc-caddy summary { cursor: pointer; font-size: 0.8rem; font-weight: 600; color: var(--text-dim); }
	.lc-caddy[open] { display: flex; flex-direction: column; gap: 0.4rem; }
	.lc-caddy-box { position: relative; min-width: 0; }
	.lc-caddy-box pre { margin: 0; padding: 0.6rem 2.6rem 0.6rem 0.7rem; border-radius: var(--radius-md); background: var(--hover-tint); color: var(--text-main); font-size: 0.72rem; line-height: 1.45; overflow-x: auto; tab-size: 4; }
	.lc-copy-btn { position: absolute; top: 0.4rem; right: 0.4rem; display: inline-flex; align-items: center; justify-content: center; width: 1.9rem; height: 1.9rem; border-radius: 6px; border: 1px solid var(--glass-border); background: var(--glass-bg); color: var(--text-dim); cursor: pointer; }
	.lc-copy-btn:hover { color: var(--accent); border-color: var(--accent); }
</style>
