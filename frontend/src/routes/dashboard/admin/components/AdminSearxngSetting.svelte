<script>
	// Administration, Settings, Services: the SearXNG address used to find game covers, and its test.
	// The address is saved a moment after the administrator stops typing.
	import { get } from 'svelte/store';
	import { api } from '$lib/api';
	import { t } from '$lib/i18nStore';
	import Icon from '$lib/components/Icon.svelte';

	export let url = '';
	export let toast = (msg, type) => {};

	let testing = false;
	let testResult = null;
	let timer = null;

	function saveSoon() {
		clearTimeout(timer);
		timer = setTimeout(save, 1200);
	}

	async function save() {
		try {
			await api.put('/admin/config/searxng_url', { value: url });
			toast(get(t)('admin_toast_searxng_url_saved'), 'success');
		} catch { toast(get(t)('admin_error_save'), 'error'); }
	}

	async function test() {
		testing = true;
		testResult = null;
		try {
			const res = await api.post('/admin/config/test-searxng', { url: url });
			if (res.ok) {
				testResult = { ok: true, message: res.message || get(t)('admin_searxng_test_ok') };
				toast(res.message || get(t)('admin_searxng_test_ok'), 'success');
			} else {
				testResult = { ok: false, message: res.error || get(t)('admin_error_unknown') };
				toast(res.error || get(t)('admin_searxng_test_failed'), 'error');
			}
		} catch (err) {
			testResult = { ok: false, message: get(t)('admin_searxng_test_network') };
			toast(get(t)('admin_searxng_test_failed'), 'error');
		} finally {
			testing = false;
		}
	}
</script>

<div class="flex-column gap-2" style="width: 100%;">
	<div class="flex-row gap-2 searx-row" style="width: 100%;">
		<input type="text" aria-label={$t("admin_settings_searxng_title")} bind:value={url} on:input={() => saveSoon()} placeholder="{$t('admin_settings_searxng_placeholder')}" style="flex:1" />
		<button class="btn-primary" on:click={test} disabled={testing}>
			{#if testing}
				{$t("admin_settings_searxng_testing")}
			{:else}
				{$t("admin_settings_searxng_test_btn")}
			{/if}
		</button>
	</div>
	
	{#if testResult}
		<div class="searx-result-box {testResult.ok ? 'success' : 'error'}">
			<Icon name={testResult.ok ? 'check-circle' : 'x-circle'} size={16} />
			<span>{testResult.message}</span>
		</div>
	{/if}
</div>

<style>
	.searx-row { flex-wrap: wrap; }
	.searx-row input { flex: 1 1 180px !important; min-width: 0; }
	.searx-row button { flex: 0 1 auto; }
	.searx-result-box { display: flex; align-items: center; gap: 0.5rem; padding: 0.75rem 1rem; border-radius: var(--radius-md); font-size: 0.85rem; font-family: var(--font-main); margin-top: 0.5rem; width: 100%; border: 1px solid transparent; box-sizing: border-box; }
	.searx-result-box.success { background: rgba(16, 185, 129, 0.1); border-color: rgba(16, 185, 129, 0.3); color: var(--success); }
	.searx-result-box.error { background: rgba(239, 68, 68, 0.1); border-color: rgba(239, 68, 68, 0.3); color: var(--danger); }
</style>
