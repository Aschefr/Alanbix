<script>
	// The connection to an AI server, shared by the setup (step "Assistant") and Settings > AI > Servers:
	// a local server (Ollama, LM Studio...) or an online service with its API key, then a test and a model.
	// API keys are write-only: a server already saved only says it has one, and its test uses the saved key.
	import { onMount } from 'svelte';
	import { api } from '$lib/api';
	import { t } from '$lib/i18nStore';
	import { renderMarkdown } from '$lib/markdown';
	import Icon from '$lib/components/Icon.svelte';
	import OllamaModelCatalog from '$lib/components/OllamaModelCatalog.svelte';

	const PROVIDERS = [
		{ id: 'openai', label: 'OpenAI', url: 'https://api.openai.com/v1' },
		{ id: 'mistral', label: 'Mistral AI', url: 'https://api.mistral.ai/v1' },
		{ id: 'openrouter', label: 'OpenRouter', url: 'https://openrouter.ai/api/v1' },
		{ id: 'groq', label: 'Groq', url: 'https://api.groq.com/openai/v1' },
		{ id: 'other', label: '', url: '' },
	];

	export let mode = 'local'; // local | online
	export let showModes = false; // the setup shows its own choices above
	export let initial = null; // a saved server: { url, model, has_api_key }
	export let defaultLocalUrl = 'http://host.docker.internal:11434';

	const trim = (u) => (u || '').trim().replace(/\/+$/, '');
	let localUrl = defaultLocalUrl;
	let provider = 'openai';
	let onlineUrl = PROVIDERS[0].url;
	let apiKey = '';
	let testState = ''; // '' | testing | ok | fail
	let models = [];
	let model = '';

	if (initial?.url) {
		const known = PROVIDERS.find(p => p.url && trim(p.url) === trim(initial.url));
		if (known || initial.has_api_key || /^https:/i.test(initial.url)) {
			mode = 'online';
			provider = known ? known.id : 'other';
			onlineUrl = trim(initial.url);
		} else {
			mode = 'local';
			localUrl = trim(initial.url);
		}
	}

	$: url = mode === 'online' ? onlineUrl : localUrl;
	// The saved key belongs to the saved address: it is offered only while the address stays the same
	$: savedKey = !!initial?.has_api_key && trim(url) === trim(initial?.url);
	// Ollama answers but has no model yet: the connection is fine, a model has to be downloaded
	$: noModel = testState === 'ok' && mode === 'local' && !models.length;
	$: if (mode || url || apiKey) resetTest();
	function resetTest() { testState = ''; models = []; model = ''; }

	function pickProvider(p) {
		provider = p.id;
		onlineUrl = p.url;
	}

	// A saved server is tested at once: its models come back and its model stays chosen
	onMount(async () => {
		if (!initial?.url) return;
		await test();
		if (initial.model && testState === 'ok') useModel(initial.model);
	});

	export async function test() {
		testState = 'testing';
		try {
			const res = await api.post('/ia/test-connection', { url: url.trim(), api_key: mode === 'online' ? apiKey.trim() : '' });
			if (res.status === 'ok') {
				models = (res.models || []).filter(m => !/embed/i.test(m));
				model = models[0] || '';
				testState = 'ok';
			} else testState = 'fail';
		} catch { testState = 'fail'; }
	}

	function addModel(name) {
		if (!models.includes(name)) models = [...models, name];
		if (!model) model = name;
	}

	function useModel(name) {
		addModel(name);
		model = name;
	}

	/** The server to save ({ url, label, model, api_key? }), or an error saying what is missing. */
	export function entry() {
		if (noModel) throw new Error($t('setup_ai_download_first'));
		if (testState !== 'ok' || !model) throw new Error($t('setup_ai_test_first'));
		const label = mode === 'online' ? (PROVIDERS.find(p => p.id === provider)?.label || $t('setup_ai_online')) : $t('setup_ai_local');
		const server = { url: trim(url), label, model };
		if (mode === 'online' && apiKey.trim()) server.api_key = apiKey.trim();
		return server;
	}
</script>

{#if showModes}
	<div class="seg" role="radiogroup" aria-label={$t('setup_ai_choice_title')}>
		<button type="button" role="radio" aria-checked={mode === 'local'} class:active={mode === 'local'} on:click={() => mode = 'local'}>{$t('setup_ai_local')}</button>
		<button type="button" role="radio" aria-checked={mode === 'online'} class:active={mode === 'online'} on:click={() => mode = 'online'}>{$t('setup_ai_online')}</button>
	</div>
{/if}
{#if mode === 'local'}
	<details class="howto">
		<summary>{$t('setup_ai_local_howto')}</summary>
		<div class="md howto-body">{@html renderMarkdown($t('setup_ai_local_howto_md'))}</div>
	</details>
	<label class="field">
		<span class="field-label">{$t('setup_ai_local_url')}</span>
		<input type="url" bind:value={localUrl} spellcheck="false" />
		<span class="help">{$t('setup_ai_local_url_help')}</span>
	</label>
{:else}
	<div class="seg">
		{#each PROVIDERS as p}
			<button type="button" class:active={provider === p.id} on:click={() => pickProvider(p)}>{p.label || $t('setup_ai_provider_other')}</button>
		{/each}
	</div>
	{#if provider === 'other'}
		<label class="field">
			<span class="field-label">{$t('setup_ai_online_url')}</span>
			<input type="url" bind:value={onlineUrl} placeholder="https://…/v1" spellcheck="false" /><!-- i18n-ignore -->
			<span class="help">{$t('setup_ai_online_url_help')}</span>
		</label>
	{/if}
	<label class="field">
		<span class="field-label">{$t('admin_ai_api_key')}</span>
		<input type="password" bind:value={apiKey} autocomplete="off" spellcheck="false" placeholder={savedKey ? $t('admin_ai_api_key_saved') : ''} />
		<span class="help">{$t(savedKey ? 'ai_server_key_keep_help' : 'setup_ai_key_help')}</span>
	</label>
	<p class="note"><Icon name="info" size={14} /> {$t('setup_ai_online_privacy')}</p>
{/if}
<div class="row">
	<button type="button" class="btn-secondary" on:click={test} disabled={testState === 'testing' || !url.trim()}>
		<Icon name="refresh" size={15} /> {testState === 'testing' ? $t('setup_ai_testing') : $t('setup_ai_test')}
	</button>
	{#if noModel}<span class="status ok"><Icon name="check-circle" size={15} /> {$t('setup_ai_test_ok_no_model')}</span>
	{:else if testState === 'ok'}<span class="status ok"><Icon name="check-circle" size={15} /> {$t('setup_ai_test_ok', { n: models.length })}</span>{/if}
	{#if testState === 'fail'}<span class="status fail"><Icon name="alert-triangle" size={15} /> {$t(mode === 'online' ? 'setup_ai_test_fail_online' : 'setup_ai_test_fail_local')}</span>{/if}
</div>
{#if noModel}
	<p class="note"><Icon name="download" size={14} /> {$t('setup_ai_no_model_help')}</p>
	<OllamaModelCatalog url={url.trim()} current={model} open on:use={(e) => useModel(e.detail)} on:installed={(e) => addModel(e.detail)} />
{:else if testState === 'ok'}
	<label class="field">
		<span class="field-label">{$t('setup_ai_model')}</span>
		{#if models.length}
			<select bind:value={model}>{#each models as m}<option value={m}>{m}</option>{/each}</select>
		{:else}
			<input type="text" bind:value={model} spellcheck="false" />
		{/if}
		<span class="help">{$t(mode === 'online' ? 'setup_ai_model_help_online' : 'setup_ai_model_help_local')}</span>
	</label>
	{#if mode === 'local'}
		<OllamaModelCatalog url={url.trim()} current={model} open on:use={(e) => useModel(e.detail)} on:installed={(e) => addModel(e.detail)} />
	{/if}
{/if}

<style>
	.help { margin: 0; font-size: 0.82rem; color: var(--text-dim); line-height: 1.5; max-width: 68ch; }
	.md { font-size: 0.88rem; line-height: 1.55; color: var(--text-dim); max-width: 68ch; }
	.md :global(ul), .md :global(ol) { margin: 0.3rem 0; padding-left: 1.2rem; }
	.md :global(p) { margin: 0.4rem 0; }
	.md :global(strong) { color: var(--text-main); }
	.md :global(code) { font-size: 0.82em; padding: 0.1em 0.35em; border-radius: 4px; background: var(--bg-tertiary); color: var(--text-main); overflow-wrap: anywhere; }
	.md :global(pre) { overflow-x: auto; padding: 0.6rem 0.8rem; border-radius: var(--radius-md); background: var(--bg-tertiary); }
	.md :global(pre code) { padding: 0; background: none; }
	.md :global(a) { color: var(--accent); }

	.field { display: flex; flex-direction: column; gap: 0.4rem; max-width: 520px; }
	.field-label { font-weight: 600; font-size: 0.9rem; }
	.row { display: flex; gap: 0.7rem; flex-wrap: wrap; align-items: center; }
	.row .btn-secondary { display: inline-flex; align-items: center; gap: 0.4rem; color: var(--text-main); }
	.status { display: inline-flex; align-items: center; gap: 0.4rem; font-size: 0.85rem; font-weight: 600; }
	.status.ok { color: var(--success, #16a34a); }
	.status.fail { color: color-mix(in srgb, var(--warning) 70%, var(--text-main)); }
	.note { display: flex; gap: 0.4rem; align-items: flex-start; margin: 0; font-size: 0.8rem; color: var(--text-dim); line-height: 1.45; max-width: 68ch; }
	.note :global(svg) { flex-shrink: 0; margin-top: 0.15rem; }

	.howto { border: 1px solid var(--glass-border); border-radius: var(--radius-md); background: var(--surface-sunken); }
	.howto summary { cursor: pointer; padding: 0.65rem 0.9rem; font-weight: 600; font-size: 0.88rem; }
	.howto-body { padding: 0 0.9rem 0.8rem; }

	.seg { display: flex; flex-wrap: wrap; gap: 0.3rem; padding: 0.25rem; border-radius: var(--radius-lg); background: var(--surface-sunken); border: 1px solid var(--glass-border); align-self: flex-start; max-width: 100%; }
	.seg button { border: none; background: transparent; color: var(--text-dim); font: inherit; font-size: 0.85rem; font-weight: 600; padding: 0.4rem 0.75rem; border-radius: var(--radius-md); cursor: pointer; font-variant-numeric: tabular-nums; }
	.seg button:hover:not(.active) { color: var(--text-main); }
	.seg button.active { background: var(--accent-solid); color: var(--on-accent, white); box-shadow: var(--btn-inset); }
</style>
