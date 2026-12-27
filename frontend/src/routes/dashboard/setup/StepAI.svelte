<script>
	import { onMount } from 'svelte';
	import { api } from '$lib/api';
	import { t } from '$lib/i18nStore';
	import { renderMarkdown } from '$lib/markdown';
	import Icon from '$lib/components/Icon.svelte';
	import AIServerForm from '$lib/components/AIServerForm.svelte';

	// Same presets as Settings > Artificial Intelligence > Model
	const CONTEXTS = [16384, 32768, 65536, 131072];

	let iaConfig = null;
	let existing = [];
	let mode = 'local'; // keep | none | local | online
	let defaultLocalUrl = 'http://host.docker.internal:11434';
	let form;
	let contextWindow = 16384;

	onMount(async () => {
		try {
			iaConfig = await api.get('/ia/config');
			existing = iaConfig.ollama_instances || [];
			contextWindow = Math.max(iaConfig.context_window || 16384, 16384);
			if (iaConfig.ollama_host && !existing.length) defaultLocalUrl = iaConfig.ollama_host;
		} catch {}
		mode = existing.length ? 'keep' : 'local';
	});

	/** Called by the setup page when the admin continues. */
	// "No assistant": the setup then marks this step and the knowledge base as skipped
	export function skipsAssistant() { return mode === 'none'; }

	export async function save() {
		if (!iaConfig || mode === 'none') return true;
		const config = { ...iaConfig, context_window: contextWindow };
		if (mode !== 'keep') {
			const server = form.entry();
			const others = existing.filter(i => (i.url || '').replace(/\/+$/, '') !== server.url);
			config.ollama_instances = [...others, { ...server, enabled: true, priority: others.length }];
		}
		await api.post('/ia/config', config);
		return true;
	}
</script>

<section class="block">
	<h3><Icon name="sparkles" size={16} /> {$t('setup_ai_what_title')}</h3>
	<div class="md">{@html renderMarkdown($t('setup_ai_what_md'))}</div>
</section>

<section class="block">
	<h3><Icon name="server" size={16} /> {$t('setup_ai_choice_title')}</h3>
	<div class="choices" role="radiogroup" aria-label={$t('setup_ai_choice_title')}>
		{#if existing.length}
			<label class="choice" class:active={mode === 'keep'}>
				<input type="radio" bind:group={mode} value="keep" />
				<span class="choice-title">{$t('setup_ai_keep')}</span>
				<span class="choice-desc">{existing.map(i => i.label || i.url).join(', ')}</span>
			</label>
		{/if}
		<label class="choice" class:active={mode === 'none'}>
			<input type="radio" bind:group={mode} value="none" />
			<span class="choice-title">{$t('setup_ai_none')}</span>
			<span class="choice-desc">{$t('setup_ai_none_desc')}</span>
		</label>
		<label class="choice" class:active={mode === 'local'}>
			<input type="radio" bind:group={mode} value="local" />
			<span class="choice-title">{$t('setup_ai_local')}</span>
			<span class="choice-desc">{$t('setup_ai_local_desc')}</span>
		</label>
		<label class="choice" class:active={mode === 'online'}>
			<input type="radio" bind:group={mode} value="online" />
			<span class="choice-title">{$t('setup_ai_online')}</span>
			<span class="choice-desc">{$t('setup_ai_online_desc')}</span>
		</label>
	</div>
</section>

{#if mode === 'local' || mode === 'online'}
	<section class="block">
		<h3><Icon name="link" size={16} /> {$t('setup_ai_connect_title')}</h3>
		{#key defaultLocalUrl}
			<AIServerForm bind:this={form} bind:mode {defaultLocalUrl} />
		{/key}
	</section>
{/if}

{#if mode !== 'none'}
	<section class="block">
		<h3><Icon name="layers" size={16} /> {$t('setup_ai_context_title')}</h3>
		<p class="help">{$t('setup_ai_context_help')}</p>
		<div class="seg ctx">
			{#each CONTEXTS as c}
				<button class:active={contextWindow === c} on:click={() => contextWindow = c}>{c / 1024}K</button>
			{/each}
		</div>
		<p class="help">{$t('setup_ai_context_hint')}</p>
	</section>
{/if}

<style>
	.block { display: flex; flex-direction: column; gap: 0.7rem; padding-bottom: 1.4rem; border-bottom: 1px solid var(--glass-border); }
	.block:last-of-type { border-bottom: none; padding-bottom: 0; }
	h3 { display: flex; align-items: center; gap: 0.5rem; margin: 0; font-size: 1rem; font-weight: 700; }
	h3 :global(svg) { color: var(--accent); }
	.help { margin: 0; font-size: 0.82rem; color: var(--text-dim); line-height: 1.5; max-width: 68ch; }
	.md { font-size: 0.88rem; line-height: 1.55; color: var(--text-dim); max-width: 68ch; }
	.md :global(ul), .md :global(ol) { margin: 0.3rem 0; padding-left: 1.2rem; }
	.md :global(p) { margin: 0.4rem 0; }
	.md :global(strong) { color: var(--text-main); }
	.md :global(code) { font-size: 0.82em; padding: 0.1em 0.35em; border-radius: 4px; background: var(--bg-tertiary); color: var(--text-main); overflow-wrap: anywhere; }
	.md :global(pre) { overflow-x: auto; padding: 0.6rem 0.8rem; border-radius: var(--radius-md); background: var(--bg-tertiary); }
	.md :global(pre code) { padding: 0; background: none; }
	.md :global(a) { color: var(--accent); }

	.choices { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0.6rem; }
	@media (max-width: 600px) {
		.choices { grid-template-columns: 1fr; }
	}
	.choice { position: relative; display: flex; flex-direction: column; gap: 0.25rem; padding: 0.8rem 0.9rem; border: 1px solid var(--glass-border); border-radius: var(--radius-md); cursor: pointer; transition: border-color 0.15s, background 0.15s; }
	.choice:hover { border-color: var(--text-muted); }
	.choice.active { border-color: var(--accent); background: color-mix(in srgb, var(--accent) 6%, transparent); }
	.choice input { position: absolute; opacity: 0; pointer-events: none; }
	.choice:focus-within { outline: 2px solid var(--accent); outline-offset: 2px; }
	.choice-title { font-weight: 700; font-size: 0.92rem; }
	.choice-desc { font-size: 0.8rem; color: var(--text-dim); line-height: 1.45; overflow-wrap: anywhere; }



	.seg { display: flex; flex-wrap: wrap; gap: 0.3rem; padding: 0.25rem; border-radius: var(--radius-lg); background: var(--surface-sunken); border: 1px solid var(--glass-border); align-self: flex-start; max-width: 100%; }
	.seg button { border: none; background: transparent; color: var(--text-dim); font: inherit; font-size: 0.85rem; font-weight: 600; padding: 0.4rem 0.75rem; border-radius: var(--radius-md); cursor: pointer; font-variant-numeric: tabular-nums; }
	.seg button:hover:not(.active) { color: var(--text-main); }
	.seg button.active { background: var(--accent-solid); color: var(--on-accent, white); box-shadow: var(--btn-inset); }
</style>
