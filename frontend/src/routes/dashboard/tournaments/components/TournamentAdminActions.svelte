<script>
	// Tournaments page, phones: the administrator's actions on the selected tournament, shown in the
	// "Administration" sheet. Finishing, resetting, closing and reopening act on everyone's tournament: each
	// asks once more, in place, as the desktop admin row does.
	import { t } from '$lib/i18nStore';
	import Icon from '$lib/components/Icon.svelte';

	let { selected, playerCount = 0, done = () => {},
		onStart, onStop, onClose, onReopen, onReset, onToggleHidden, onEdit, onCreate } = $props();

	let confirming = $state(null); // 'stop' | 'reset' | 'close' | 'reopen' | null

	// Every action closes the sheet; the confirmed ones go through `confirming` first
	function run(action) {
		confirming = null;
		done();
		action();
	}
</script>

{#snippet confirmRow(label, action)}
	<span class="inline-confirm">
		<span class="inline-confirm-label">{label}</span>
		<button class="admin-btn confirm-yes" onclick={() => run(action)}><Icon name="check" size={15} /> {$t('tourneys_confirm_yes')}</button>
		<button class="admin-btn confirm-no" onclick={() => confirming = null} aria-label={$t('common_close')}><Icon name="x" size={16} /></button>
	</span>
{/snippet}

{#if selected.status === 'OPEN'}
	<button class="admin-btn start full-width" onclick={() => run(onStart)} disabled={playerCount < 2}>
		<Icon name="play" size={14} /> {$t('tourneys_btn_start')}{#if playerCount < 2} {$t('tourneys_start_min')}{/if}
	</button>
{/if}
{#if selected.status === 'RUNNING'}
	{#if confirming === 'stop'}
		{@render confirmRow($t('tourneys_confirm_stop'), onStop)}
	{:else}
		<button class="admin-btn stop full-width" onclick={() => confirming = 'stop'}><Icon name="stop" size={14} /> {$t('tourneys_btn_finish')}</button>
	{/if}
{/if}
{#if selected.status === 'DONE'}
	{#if confirming === 'close'}
		{@render confirmRow($t('tourneys_confirm_close'), onClose)}
	{:else}
		<button class="admin-btn close full-width" onclick={() => confirming = 'close'}><Icon name="flag" size={15} /> {$t('tourneys_btn_close')}</button>
	{/if}
{/if}
{#if selected.status === 'CLOSED'}
	{#if confirming === 'reopen'}
		{@render confirmRow($t('tourneys_confirm_reopen'), onReopen)}
	{:else}
		<button class="admin-btn reset full-width" onclick={() => confirming = 'reopen'}><Icon name="unlock" size={15} /> {$t('tourneys_btn_reopen')}</button>
	{/if}
{/if}
{#if selected.status !== 'OPEN' && selected.status !== 'CLOSED'}
	{#if confirming === 'reset'}
		{@render confirmRow($t('tourneys_confirm_reset'), onReset)}
	{:else}
		<button class="admin-btn reset full-width" onclick={() => confirming = 'reset'}><Icon name="refresh" size={15} /> {$t('tourneys_btn_reset')}</button>
	{/if}
{/if}
<button class="admin-btn full-width" class:hidden-on={selected.is_hidden} onclick={() => run(onToggleHidden)}>
	<Icon name={selected.is_hidden ? 'eye' : 'eye-off'} size={15} /> {$t(selected.is_hidden ? 'tourneys_btn_show' : 'tourneys_btn_hide')}
</button>
{#if selected.status !== 'CLOSED'}
	<button class="admin-btn edit full-width" onclick={() => run(onEdit)}><Icon name="pencil" size={15} /> {$t('tourneys_btn_edit')}</button>
{/if}
<button class="admin-btn edit full-width create" onclick={() => run(onCreate)}><Icon name="plus" size={15} /> {$t('tourneys_add_btn')}</button>

<style>
	.admin-btn { display: inline-flex; align-items: center; gap: 0.4rem; font-weight: 700; border-radius: var(--radius-md); border: 1px solid var(--glass-border); cursor: pointer; transition: all 0.2s; background: var(--surface-raised); color: var(--text-dim); }
	.admin-btn.full-width { width: 100%; justify-content: center; padding: 0.7rem; font-size: 0.85rem; }
	.admin-btn:disabled { opacity: 0.4; cursor: not-allowed; }
	.admin-btn.start { border-color: rgba(34,197,94,0.3); color: var(--success); }
	.admin-btn.stop { border-color: rgba(239,68,68,0.3); color: var(--danger); }
	.admin-btn.reset { border-color: rgba(251,191,36,0.3); color: #fbbf24; }
	.admin-btn.close { border-color: rgba(16,185,129,0.3); color: #10b981; }
	.admin-btn.edit { border-color: rgba(59,130,246,0.3); color: var(--accent); }
	.admin-btn.create { border-color: var(--accent); }
	.admin-btn.hidden-on { color: var(--warning); border-color: var(--warning); }
	/* The confirmation takes the button's place: the question above, yes / no side by side */
	.inline-confirm { display: flex; flex-wrap: wrap; align-items: center; gap: 0.4rem; animation: fadeIn 0.15s ease-out; }
	.inline-confirm-label { flex: 1 1 100%; font-size: 0.8rem; font-weight: 700; color: var(--text-main); }
	.admin-btn.confirm-yes { flex: 1; justify-content: center; padding: 0.6rem; font-size: 0.85rem; border-color: rgba(34,197,94,0.4); color: var(--success); font-weight: 800; }
	.admin-btn.confirm-no { justify-content: center; padding: 0.6rem 0.8rem; border-color: rgba(239,68,68,0.3); color: var(--danger); }
	@keyframes fadeIn { from { opacity: 0; } to { opacity: 1; } }
</style>
