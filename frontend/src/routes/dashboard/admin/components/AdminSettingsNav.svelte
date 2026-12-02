<script>
	// The list of the settings pages. Computer: a column on the left, the open page in amber.
	// Phone: shown alone, as rows with each page's current value; tapping one opens it (section set).
	import Icon from '$lib/components/Icon.svelte';
	import { t } from '$lib/i18nStore';
	import { fmtPts } from '$lib/utils';
	import { SETTINGS_PAGES } from './settingsPages';

	export let section = 'gs-event';
	export let eventName = '';
	export let defaultPts = {};
	export let iaConfig = {};
	export let instanceStatuses = [];
	export let knowledgeDocs = [];

	const BLOCKS = ['event', 'ai', 'tools', 'danger'];
	const pagesOf = (block) => SETTINGS_PAGES.filter(p => p.block === block);

	$: online = instanceStatuses.filter(x => x.online).length;
	$: instances = (iaConfig.ollama_instances || []).length;
	// what each row says on a phone
	$: summary = {
		'gs-event': eventName,
		'gs-tournaments': `${$fmtPts(defaultPts.pts_winner)} · ${$fmtPts(defaultPts.pts_second)} · ${$fmtPts(defaultPts.pts_third)}`,
		'gi-servers': instances ? $t('admin_settings_servers_online', { n: online, total: instances }) : $t('admin_settings_servers_none'),
		'gi-model': iaConfig.temperature != null ? `${$fmtPts(iaConfig.temperature)} · ${Math.round((iaConfig.context_window || 0) / 1024)}K` : '',
		'gi-knowledge': knowledgeDocs.length ? String(knowledgeDocs.length) : '',
		'translations': $t('admin_settings_on_computer')
	};
	$: aiOpen = (section || '').startsWith('gi-');

	function open(id) {
		section = id;
		if (typeof window !== 'undefined') window.scrollTo({ top: 0 });
	}
</script>

<nav class="snav" class:page-open={!!section} aria-label={$t('admin_settings_nav_label')}>
	{#each BLOCKS as block, b (block)}
		{#if b > 0}<span class="snav-sep" aria-hidden="true"></span>{/if}
		<div class="snav-block" class:danger={block === 'danger'}>
			{#if block === 'ai'}
				<button type="button" class="snav-head" class:open={aiOpen} on:click={() => open('gi-servers')}>
					<Icon name="bot" size={16} /><span class="snav-label">{$t('admin_settings_nav_ai')}</span>
				</button>
			{/if}
			{#each pagesOf(block) as page (page.id)}
				<button type="button" class="snav-item" class:sub={block === 'ai'} class:danger={block === 'danger'} class:desktop-page={page.desktop}
					class:active={section === page.id} aria-current={section === page.id ? 'page' : undefined} on:click={() => open(page.id)}>
					{#if block !== 'ai'}<Icon name={page.icon} size={16} />{/if}
					<span class="snav-label">{$t(page.label)}</span>
					{#if summary[page.id]}<span class="snav-sum" class:warn={page.id === 'gi-servers' && !online}>{summary[page.id]}</span>{/if}
					<span class="snav-chevron" aria-hidden="true"><Icon name="chevron-right" size={16} /></span>
				</button>
			{/each}
		</div>
	{/each}
</nav>

<style>
	.snav { display: flex; flex-direction: column; gap: 2px; }
	.snav-block { display: flex; flex-direction: column; gap: 2px; }
	.snav-sep { height: 1px; margin: 0.6rem 0; background: var(--glass-border); }
	.snav-item, .snav-head { display: flex; align-items: center; gap: 0.6rem; width: 100%; min-height: 38px; padding: 0 0.65rem; border: 1px solid transparent; border-radius: var(--radius-md); background: none; color: var(--text-dim); font: 600 0.875rem var(--font-main); text-align: left; cursor: pointer; transition: color 0.15s, background-color 0.15s; }
	.snav-item:hover, .snav-head:hover { color: var(--text-main); background: var(--hover-tint); }
	.snav-head { color: var(--text-main); font-weight: 700; }
	.snav-head.open { color: var(--zone); }
	.snav-item.sub { min-height: 34px; padding-left: 2.15rem; font-size: 0.8125rem; font-weight: 500; }
	/* the open page, in the administration's amber like the active tab (actions stay blue) */
	.snav-item.active { color: var(--zone); background: var(--zone-soft); border-color: color-mix(in srgb, var(--zone) 40%, transparent); font-weight: 700; }
	.snav-item.danger { color: var(--danger); }
	.snav-item.danger.active { background: color-mix(in srgb, var(--danger) 10%, transparent); border-color: color-mix(in srgb, var(--danger) 40%, transparent); }
	.snav-label { flex: 1 1 auto; min-width: 0; }
	.snav-sum, .snav-chevron { display: none; }

	@media (min-width: 1100px) {
		.snav { position: sticky; top: 0; }
	}
	@media (max-width: 1099px) and (min-width: 901px) {
		/* a tablet-wide computer: the list stays on top, in rows of buttons */
		.snav { flex-direction: row; flex-wrap: wrap; gap: 0.35rem; margin-bottom: 1rem; }
		.snav-block { flex-direction: row; flex-wrap: wrap; gap: 0.35rem; }
		.snav-sep { width: 1px; height: auto; margin: 0.2rem 0.15rem; align-self: stretch; }
		.snav-item, .snav-head { width: auto; }
		.snav-item.sub { padding-left: 0.65rem; }
	}
	@media (max-width: 900px) {
		/* phone: the list alone, as rows with each page's value; it hides while a page is open */
		.snav.page-open { display: none; }
		.snav { gap: 0.6rem; }
		.snav-sep { display: none; }
		.snav-block { gap: 0; border: 1px solid var(--glass-border); border-radius: var(--radius-lg); background: var(--bg-secondary); overflow: hidden; }
		.snav-block.danger { border-color: color-mix(in srgb, var(--danger) 35%, transparent); }
		.snav-item, .snav-head { min-height: 48px; padding: 0 0.8rem; border: none; border-radius: 0; color: var(--text-main); font-size: 0.9375rem; }
		.snav-head { pointer-events: none; }
		.snav-block > :not(:last-child) { border-bottom: 1px solid var(--glass-border); }
		.snav-item.sub { min-height: 44px; padding-left: 2.6rem; font-size: 0.875rem; }
		.snav-item.danger { color: var(--danger); }
		.snav-item.desktop-page { color: var(--text-dim); pointer-events: none; }
		.snav-item.desktop-page .snav-chevron { display: none !important; }
		.snav-sum { display: block; max-width: 45%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 0.8125rem; font-weight: 500; color: var(--text-dim); }
		.snav-sum.warn { color: var(--warning); }
		.snav-chevron { display: inline-flex; color: var(--text-dim); }
	}
</style>
