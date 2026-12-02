<script>
	// Alanbix Pilote, started without a valid code, opens the preparation page with ?pilote=<request>: the signed-in
	// player agrees here once they have seen the same word in its window (backend routers/lancommander.py).
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { api } from '$lib/api';
	import { t } from '$lib/i18nStore';
	import Icon from '$lib/components/Icon.svelte';

	let request = '';
	let word = '';
	let state = ''; // '' (nothing asked), pending, done, refused, gone
	let busy = false;
	let failed = false;

	onMount(async () => {
		request = new URLSearchParams(window.location.search).get('pilote') || '';
		if (!request) return;
		// The request leaves the address bar: a reload or a copied link must not bring it up again
		goto(window.location.pathname, { replaceState: true, noScroll: true, keepFocus: true });
		try {
			word = (await api.get(`/lancommander/approval/${encodeURIComponent(request)}`)).word;
			state = 'pending';
		} catch {
			state = 'gone';
		}
	});

	async function answer(approve) {
		busy = true;
		failed = false;
		try {
			await api.post(`/lancommander/approval/${encodeURIComponent(request)}`, { approve });
			state = approve ? 'done' : 'refused';
		} catch (err) {
			if (err?.code === 'approval_unknown') state = 'gone';
			else failed = true;
		} finally {
			busy = false;
		}
	}
</script>

{#if state === 'pending'}
	<section class="pa-card glass" aria-labelledby="pa-title">
		<div class="pa-head">
			<span class="pa-mark"><Icon name="monitor" size={18} /></span>
			<h2 id="pa-title">{$t('prep_approve_title')}</h2>
		</div>
		<span class="pa-word">{word}</span>
		<p class="pa-text">{$t('prep_approve_text')}</p>
		<div class="pa-actions">
			<button type="button" class="btn-secondary" disabled={busy} on:click={() => answer(false)}>{$t('prep_approve_no')}</button>
			<button type="button" class="btn-primary" disabled={busy} on:click={() => answer(true)}>
				<Icon name="check" size={15} /> {$t('prep_approve_yes')}
			</button>
		</div>
		{#if failed}
			<p class="pa-note bad"><Icon name="x-circle" size={15} /> {$t('prep_approve_error')}</p>
		{/if}
	</section>
{:else if state === 'done'}
	<p class="pa-note good glass" role="status"><Icon name="check-circle" size={15} /> {$t('prep_approve_done')}</p>
{:else if state === 'refused'}
	<p class="pa-note glass" role="status"><Icon name="minus" size={15} /> {$t('prep_approve_refused')}</p>
{:else if state === 'gone'}
	<p class="pa-note glass" role="status"><Icon name="info" size={15} /> {$t('prep_approve_gone')}</p>
{/if}

<style>
	.pa-card { border-radius: var(--radius-lg); border: 1px solid var(--accent); background: var(--accent-soft); padding: 0.9rem 1rem; display: flex; flex-direction: column; gap: 0.7rem; }
	.pa-head { display: flex; align-items: center; gap: 0.75rem; }
	.pa-mark { width: 34px; height: 34px; display: flex; align-items: center; justify-content: center; border-radius: var(--radius-md); background: var(--accent); color: #fff; flex-shrink: 0; }
	.pa-head h2 { margin: 0; font-family: var(--font-title); font-size: 0.98rem; font-weight: 700; color: var(--text-main); line-height: 1.3; }
	.pa-word { align-self: center; padding: 0.35rem 1.1rem; border-radius: var(--radius-md); background: var(--glass-bg); border: 1px dashed var(--accent); font-family: var(--font-title); font-size: 2rem; font-weight: 700; letter-spacing: 0.22em; text-indent: 0.22em; color: var(--text-main); }
	.pa-text { margin: 0; font-size: 0.8rem; color: var(--text-muted); line-height: 1.45; text-align: center; }
	.pa-actions { display: flex; justify-content: center; gap: 0.6rem; flex-wrap: wrap; }
	.pa-actions button { display: inline-flex; align-items: center; justify-content: center; gap: 0.4rem; }
	.pa-note { margin: 0; display: flex; align-items: flex-start; gap: 0.4rem; font-size: 0.8rem; color: var(--text-muted); line-height: 1.45; }
	p.pa-note.glass { padding: 0.7rem 1rem; border-radius: var(--radius-lg); border: 1px solid var(--glass-border); color: var(--text-main); }
	.pa-note.good { color: var(--success); }
	.pa-note.bad { color: var(--danger); }

	@media (max-width: 480px) {
		.pa-actions { flex-direction: column-reverse; }
		.pa-actions button { width: 100%; }
		.pa-word { font-size: 1.7rem; }
	}
</style>
