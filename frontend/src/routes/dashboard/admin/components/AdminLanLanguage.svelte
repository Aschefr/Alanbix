<script>
	// Settings › Event: the LAN's language and whether each player may pick their own.
	// (The texts themselves are edited on the Translations page.)
	import { onMount } from 'svelte';
	import { api } from '$lib/api';
	import { t, flagMap } from '$lib/i18nStore';
	import Icon from '$lib/components/Icon.svelte';

	export let toast = (msg, type) => {};
	export let onTranslate = null; // opens the Translations page (computers only)

	let languages = ['fr', 'en'];
	let lanMultilingual = false;
	let lanDefaultLanguage = 'fr';

	const fullName = (code) => flagMap[code] || code.toUpperCase();

	onMount(async () => {
		try {
			const [langs, stats] = await Promise.all([api.get('/i18n/languages'), api.get('/dashboard/stats')]);
			languages = langs.languages || languages;
			lanMultilingual = !!stats.lan_multilingual;
			lanDefaultLanguage = stats.lan_default_language || 'fr';
		} catch {}
	});

	async function save(key, value) {
		try {
			await api.put(`/admin/config/${key}`, { value });
			toast($t('admin_languages_toast_setting_saved'), 'success');
		} catch {
			toast($t('admin_languages_toast_save_error', { error: '' }), 'error');
		}
	}
</script>

<div class="sc glass sc-full">
	<div class="sc-head">
		<div class="sc-icon"><Icon name="globe" size={16} /></div>
		<div>
			<h3>{$t('admin_settings_lan_language')}</h3>
			<p class="sc-sub">{$t('admin_settings_lan_language_sub')}</p>
		</div>
	</div>
	<div class="sc-body lang-row">
		<label class="lang-field">
			<span>{$t('admin_settings_default_lang')}</span>
			<select bind:value={lanDefaultLanguage} on:change={() => save('lan_default_language', lanDefaultLanguage)}>
				{#each languages as code}
					<option value={code}>{fullName(code)}</option>
				{/each}
			</select>
		</label>
		<label class="lang-check">
			<input type="checkbox" bind:checked={lanMultilingual} on:change={() => save('lan_multilingual', lanMultilingual)} />
			<span>{$t('admin_settings_multilang')}</span>
		</label>
		{#if onTranslate}
			<button type="button" class="btn-link desktop-only" on:click={onTranslate}><Icon name="globe" size={14} /> {$t('admin_settings_translate_link')}</button>
		{/if}
	</div>
</div>

<style>
	.sc { display: flex; flex-direction: column; border-radius: var(--radius-lg); overflow: hidden; border: 1px solid var(--glass-border); }
	.sc.sc-full { grid-column: 1 / -1; }
	.sc-head { display: flex; align-items: center; gap: 0.6rem; padding: 0.75rem 1rem; border-bottom: 1px solid var(--glass-border); background: var(--hover-tint); }
	.sc-head h3 { font-family: var(--font-title); font-size: 0.95rem; font-weight: 700; color: var(--text-main); margin: 0; }
	.sc-sub { margin: 0.1rem 0 0; font-size: 0.8125rem; color: var(--text-dim); }
	.sc-icon { flex-shrink: 0; width: 30px; height: 30px; display: inline-flex; align-items: center; justify-content: center; border-radius: var(--radius-md); background: var(--accent-soft); color: var(--accent); }
	.lang-row { display: flex; align-items: center; gap: 0.75rem 1.5rem; flex-wrap: wrap; padding: 0.9rem 1rem; }
	.lang-field { display: flex; align-items: center; gap: 0.6rem; font-size: 0.875rem; font-weight: 600; color: var(--text-main); }
	.lang-field select { min-height: 38px; }
	.lang-check { display: flex; align-items: center; gap: 0.5rem; min-height: 38px; font-size: 0.875rem; font-weight: 600; color: var(--text-main); cursor: pointer; }
	.lang-check input { width: 18px; height: 18px; accent-color: var(--accent); }
	.btn-link { margin-left: auto; display: inline-flex; align-items: center; gap: 0.35rem; min-height: 38px; padding: 0 0.25rem; border: none; background: none; color: var(--accent); font: 600 0.875rem var(--font-main); cursor: pointer; }
	.btn-link:hover { text-decoration: underline; }
	@media (max-width: 900px) { .desktop-only { display: none; } }
</style>
