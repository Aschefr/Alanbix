<script>
	// "Call an organiser": the player writes why, the call lands in the organisers' control room.
	// Works with or without an AI server. Call open() to start (it checks the anti-spam limits first).
	import { api } from '$lib/api';
	import { t } from '$lib/i18nStore';
	import Icon from '$lib/components/Icon.svelte';

	export let cooldown = 30;
	export let dailyLimit = 3;
	export let conversationId = null;
	export let onSent = () => {};

	let open_ = false;
	let reason = '';
	let sending = false;
	let error = '';

	function errorText(code, params) {
		if (code === 'disabled') return $t('ai_call_admin_err_disabled');
		if (code === 'cooldown') return $t('ai_call_admin_err_cooldown', { minutes_left: params?.minutes_left || 0 });
		if (code === 'daily_limit') return $t('ai_call_admin_err_daily_limit', { limit: params?.limit || 0 });
		if (code === 'global_limit') return $t('ai_call_admin_err_global_limit');
		return $t('ai_call_admin_toast_cooldown');
	}

	export async function open() {
		error = '';
		try {
			const check = await api.get('/ia/call-admin/check-cooldown');
			if (!check.allowed) error = errorText(check.error_code, check.params);
		} catch (err) {
			error = err.message || $t('ai_availability_error');
		}
		open_ = true;
	}

	function close() {
		open_ = false;
		error = '';
	}

	async function send() {
		if (!reason.trim()) return;
		sending = true;
		try {
			await api.post('/ia/call-admin', { reason, question: reason, conversation_id: conversationId });
			reason = '';
			open_ = false;
			onSent();
		} catch (err) {
			error = err.error_code ? errorText(err.error_code, err.params) : (err.message || $t('ai_call_admin_toast_cooldown'));
		} finally {
			sending = false;
		}
	}
</script>

{#if open_}
	<div class="call-org-overlay" on:click|self={close} role="presentation">
		<div class="call-org-modal" role="dialog" aria-modal="true" aria-labelledby="call-org-title">
			<h3 id="call-org-title"><Icon name="bell" size={16} /> {$t('ai_call_admin_modal_title')}</h3>
			{#if error}
				<p class="call-org-error">{error}</p>
				<div class="call-org-actions">
					<button class="btn-secondary" type="button" on:click={close}>{$t('call_organizer_close')}</button>
				</div>
			{:else}
				<p class="text-dim call-org-lead">{$t('ai_call_admin_modal_reason')}</p>
				<p class="call-org-hint">{$t('ai_call_admin_cooldown_hint', { cooldown, limit: dailyLimit })}</p>
				<textarea bind:value={reason} placeholder={$t('ai_call_admin_modal_reason_placeholder')} rows="4" class="edit-textarea"></textarea>
				<div class="call-org-actions">
					<button class="btn-secondary" type="button" on:click={close}>{$t('cancel')}</button>
					<button class="btn-primary" type="button" disabled={!reason.trim() || sending} on:click={send}>
						{sending ? '...' : $t('ai_call_admin_modal_submit')}
					</button>
				</div>
			{/if}
		</div>
	</div>
{/if}

<style>
	.call-org-overlay { position: fixed; inset: 0; background: rgba(0,0,0,0.55); z-index: 1000; display: flex; align-items: center; justify-content: center; }
	.call-org-modal { background: var(--bg-secondary); border: 1px solid var(--glass-border); border-radius: var(--radius-lg); padding: 1.5rem; width: min(480px, 90vw); display: flex; flex-direction: column; gap: 0.5rem; }
	.call-org-modal h3 { margin: 0 0 0.25rem; font-size: 1.05rem; color: var(--text-main); display: flex; align-items: center; gap: 0.4rem; }
	.call-org-lead { font-size: 0.85rem; margin: 0; }
	.call-org-hint { font-size: 0.75rem; margin: 0.1rem 0 0.75rem; color: var(--warning, #f97316); }
	.call-org-error { margin: 0; font-size: 0.9rem; color: var(--text-main); }
	.call-org-actions { display: flex; gap: 0.5rem; margin-top: 0.75rem; justify-content: flex-end; }
</style>
