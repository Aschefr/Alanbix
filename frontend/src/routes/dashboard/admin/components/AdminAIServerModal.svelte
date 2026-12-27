<script>
	// Settings > AI > Servers: adding or changing a server with the same guided form as the setup (local or
	// online, provider, API key, test, model). Nothing is saved before the test passes and a model is chosen.
	import { createEventDispatcher } from 'svelte';
	import { t } from '$lib/i18nStore';
	import Icon from '$lib/components/Icon.svelte';
	import AIServerForm from '$lib/components/AIServerForm.svelte';

	export let show = false;
	export let initial = null; // the server being changed, or null to add one

	const dispatch = createEventDispatcher();
	let form;
	let mode = 'local';
	let name = '';
	let error = '';
	let overlayMouseDown = false;

	$: if (show) open();
	function open() {
		name = initial?.label || '';
		mode = 'local';
		error = '';
	}

	function close() { show = false; }

	function save() {
		error = '';
		try {
			const server = form.entry();
			dispatch('save', { ...server, label: name.trim() || server.label });
		} catch (e) {
			error = e.message;
		}
	}

	function handleKeydown(e) {
		if (show && e.key === 'Escape') close();
	}

	function portal(node) {
		document.body.appendChild(node);
		return { destroy() { if (node.parentNode) node.parentNode.removeChild(node); } };
	}
</script>

<svelte:window on:keydown={handleKeydown} />

{#if show}
	<!-- svelte-ignore a11y_no_noninteractive_element_interactions a11y_click_events_have_key_events -->
	<div class="modal-overlay-global" use:portal role="dialog" tabindex="-1" aria-modal="true" aria-labelledby="ai-server-title"
		on:mousedown={(e) => { if (e.target === e.currentTarget) overlayMouseDown = true; }}
		on:mouseup={(e) => { if (overlayMouseDown && e.target === e.currentTarget) close(); overlayMouseDown = false; }}>
		<!-- svelte-ignore a11y_no_static_element_interactions a11y_click_events_have_key_events -->
		<div class="modal-card-global glass" on:click|stopPropagation>
			<header class="edit-modal-header">
				<div class="mh-main">
					<span class="mh-ic"><Icon name="server" size={20} /></span>
					<div class="mh-text">
						<h3 id="ai-server-title">{$t(initial ? 'ai_server_edit_title' : 'ai_server_add_title')}</h3>
						{#if initial}<span class="mh-sub">{initial.label || initial.url}</span>{/if}
					</div>
				</div>
				<button class="close-btn" on:click={close} aria-label={$t('common_close')}><Icon name="x" size={18} /></button>
			</header>
			<div class="edit-modal-body">
				<AIServerForm bind:this={form} bind:mode {initial} showModes />
				<label class="field">
					<span class="field-label">{$t('ai_server_name')}</span>
					<input type="text" bind:value={name} placeholder={$t('admin_settings_instances_gpu_placeholder')} />
					<span class="help">{$t('ai_server_name_help')}</span>
				</label>
				{#if error}<p class="error" role="alert"><Icon name="alert-triangle" size={15} /> {error}</p>{/if}
			</div>
			<footer class="edit-modal-footer">
				<button class="btn-secondary" on:click={close}>{$t('info_btn_cancel')}</button>
				<button class="btn-primary btn-ic" on:click={save}><Icon name="save" size={16} /> {$t(initial ? 'info_btn_save' : 'ai_server_add_btn')}</button>
			</footer>
		</div>
	</div>
{/if}

<style>
	.field { display: flex; flex-direction: column; gap: 0.4rem; max-width: 520px; }
	.field-label { font-weight: 600; font-size: 0.9rem; }
	.help { margin: 0; font-size: 0.82rem; color: var(--text-dim); line-height: 1.5; }
	.error { display: flex; align-items: flex-start; gap: 0.4rem; margin: 0; font-size: 0.85rem; font-weight: 600; color: var(--danger); }
	.error :global(svg) { flex-shrink: 0; margin-top: 0.1rem; }
</style>
