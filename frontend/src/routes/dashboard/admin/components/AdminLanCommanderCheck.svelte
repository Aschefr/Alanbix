<script>
	import { serverDate } from '$lib/serverDate';
	// Settings of the LANCommander link: "check the link" looks over what must be ready before the players
	// come (backend GET /lancommander/check) and says it line by line.
	import { api } from '$lib/api';
	import { t } from '$lib/i18nStore';
	import Icon from '$lib/components/Icon.svelte';

	let lines = null;
	let running = false;
	let failed = false;

	const ICON = { ok: 'check-circle', warn: 'alert-triangle', fail: 'x-circle', info: 'info' };

	async function run() {
		running = true;
		failed = false;
		try {
			lines = (await api.get('/lancommander/check')).lines;
		} catch {
			lines = null;
			failed = true;
		} finally {
			running = false;
		}
	}

	// The text of a line: some lines say more than their state (where a launcher comes from, why no servers)
	function text(line, $t) {
		let key = `lc_check_${line.key}_${line.state}`;
		if (line.key === 'launcher') key = `lc_check_launcher_${line.params.source}`;
		if (line.key === 'servers' && line.state === 'info') key = `lc_check_servers_info_${line.params.reason}`;
		if (line.key === 'frontal' && line.state === 'fail') key = `lc_check_frontal_fail_${line.params.reason}`;
		const params = { ...line.params };
		if (params.when) params.when = serverDate(params.when).toLocaleString();
		return $t(key, params);
	}
</script>

<div class="lk">
	<div class="lk-head">
		<button type="button" class="btn-secondary lk-btn" disabled={running} on:click={run}>
			<Icon name="shield-check" size={14} /> {running ? $t('lc_check_running') : $t('lc_check_btn')}
		</button>
		<span class="lk-hint">{$t('lc_check_hint')}</span>
	</div>
	{#if failed}
		<p class="lk-line state-fail" role="status"><Icon name="x-circle" size={15} /> <span>{$t('regie_error_generic')}</span></p>
	{:else if lines}
		<ul class="lk-list" role="status">
			{#each lines as line}
				<li class="lk-line state-{line.state}">
					<Icon name={ICON[line.state]} size={15} />
					<span>{text(line, $t)}</span>
				</li>
			{/each}
		</ul>
	{/if}
</div>

<style>
	.lk { display: flex; flex-direction: column; gap: 0.5rem; padding-top: 0.8rem; border-top: 1px solid var(--glass-border); }
	.lk-head { display: flex; align-items: center; gap: 0.6rem; flex-wrap: wrap; }
	.lk-btn { display: inline-flex; align-items: center; gap: 0.35rem; padding: 0.4rem 0.8rem; border-radius: var(--radius-md); font-size: 0.8rem; font-weight: 700; flex-shrink: 0; }
	.lk-btn:disabled { opacity: 0.6; cursor: default; }
	.lk-hint { font-size: 0.76rem; color: var(--text-muted); line-height: 1.45; min-width: 0; }
	.lk-list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 0.35rem; }
	.lk-line { margin: 0; display: flex; align-items: flex-start; gap: 0.5rem; font-size: 0.8rem; line-height: 1.45; color: var(--text-main); overflow-wrap: anywhere; }
	.lk-line :global(.icon) { flex-shrink: 0; margin-top: 0.15rem; }
	.lk-line.state-ok :global(.icon) { color: var(--success); }
	.lk-line.state-warn :global(.icon) { color: var(--warning); }
	.lk-line.state-fail :global(.icon) { color: var(--danger); }
	.lk-line.state-fail { color: var(--danger); }
	.lk-line.state-info :global(.icon) { color: var(--text-dim); }
	.lk-line.state-info { color: var(--text-dim); }
</style>
