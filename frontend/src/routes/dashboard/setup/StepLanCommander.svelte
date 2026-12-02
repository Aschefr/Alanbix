<script>
	// Optional link with a LANCommander server: the same block as Settings > Services, which saves by itself.
	import { t } from '$lib/i18nStore';
	import Icon from '$lib/components/Icon.svelte';
	import AdminLanCommander from '../admin/components/AdminLanCommander.svelte';

	export let toast = (msg, type) => {};

	export async function save() {
		return true;
	}
</script>

<p class="lc-intro">{$t('setup_lancommander_intro')}</p>
<p class="lc-note"><Icon name="info" size={15} /> <span>{$t('setup_lancommander_note')}</span></p>
<AdminLanCommander {toast} />

<style>
	.lc-intro { margin: 0; font-size: 0.88rem; color: var(--text-dim); line-height: 1.55; max-width: 65ch; }
	.lc-note { margin: 0; display: flex; gap: 0.45rem; align-items: flex-start; font-size: 0.82rem; color: var(--text-dim); line-height: 1.5; max-width: 65ch; }
	.lc-note :global(svg) { flex-shrink: 0; margin-top: 0.15rem; color: var(--accent); }
</style>
