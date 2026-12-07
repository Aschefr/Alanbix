<script>
	// Admin: the players without a seat, under the room map. Each one can be dragged onto a seat (a long press
	// on a phone), or clicked then a seat clicked. While a seated player is dragged, the bar becomes the place
	// to drop them to free their seat.
	import Icon from '$lib/components/Icon.svelte';
	import { t } from '$lib/i18nStore';

	export let players = [];
	export let picked = null;         // id of the player clicked, waiting for a seat
	export let dragging = null;       // id of the player being dragged
	export let unseatTarget = false;  // a seated player is being dragged: dropping here frees the seat
	export let hovered = false;       // ... and is right over the bar
	export let onPress = (e, player) => {};
	export let onPick = (player) => {};
	export let onCancel = () => {};

	$: pickedPlayer = players.find(p => p.id === picked);
</script>

<!-- While a seated player is dragged, the drop message covers the bar instead of replacing its content:
	 the bar keeps its height, so the map above does not resize under the pointer -->
<div class="bench glass" data-bench class:unseat={unseatTarget} class:hovered>
	{#if unseatTarget}
		<span class="bench-drop"><Icon name="x-circle" size={15} /> {$t('map_bench_drop_unseat')}</span>
	{/if}
	<div class="bench-body" aria-hidden={unseatTarget}>
		<div class="bench-head">
			<span class="bench-title">{$t('map_bench_title')} <span class="bench-count">{players.length}</span></span>
			{#if pickedPlayer}
				<span class="bench-hint picked">{$t('map_bench_picked', { name: pickedPlayer.username })}</span>
				<button class="bench-cancel" on:click={onCancel}><Icon name="x" size={12} /> {$t('common_cancel')}</button>
			{:else if players.length}
				<span class="bench-hint">{$t('map_bench_hint')}</span>
			{/if}
		</div>
		<div class="bench-list">
			{#each players as p (p.id)}
				<button class="chip" class:picked={picked === p.id} class:dragging={dragging === p.id}
					on:pointerdown={(e) => onPress(e, p)}
					on:click={() => onPick(p)}
					on:contextmenu|preventDefault>
					{p.username}{#if p.team_name}<span class="chip-team">{p.team_name}</span>{/if}
				</button>
			{/each}
			{#if players.length === 0}
				<span class="bench-hint">{$t('map_assign_all_occupied')}</span>
			{/if}
		</div>
	</div>
</div>

<style>
	.bench {
		position: relative; padding: 0.6rem 0.9rem; border-radius: var(--radius-lg);
		border: 1px solid var(--glass-border); transition: border-color 0.15s, background 0.15s;
	}
	.bench-body { display: flex; flex-direction: column; gap: 0.45rem; }
	.bench.unseat { border-style: dashed; border-color: var(--text-muted); }
	.bench.unseat .bench-body { visibility: hidden; }
	.bench.unseat.hovered { border-color: var(--danger); background: color-mix(in srgb, var(--danger) 10%, transparent); }
	.bench-drop {
		position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; gap: 0.4rem;
		font-size: 0.85rem; font-weight: 700; color: var(--text-dim); pointer-events: none;
	}
	.bench.hovered .bench-drop { color: var(--danger); }
	.bench-head { display: flex; align-items: center; gap: 0.4rem 0.75rem; flex-wrap: wrap; }
	.bench-title { font-size: 0.8rem; font-weight: 700; color: var(--text-main); white-space: nowrap; }
	.bench-count { margin-left: 0.2rem; font-size: 0.72rem; font-weight: 700; padding: 0.05rem 0.4rem; border-radius: var(--radius-sm); background: var(--surface-sunken); color: var(--text-dim); }
	.bench-hint { font-size: 0.78rem; color: var(--text-dim); }
	.bench-hint.picked { color: var(--accent); font-weight: 600; }
	.bench-cancel {
		display: inline-flex; align-items: center; gap: 0.25rem; padding: 0.2rem 0.55rem; border-radius: 6px; cursor: pointer;
		background: none; border: 1px solid var(--glass-border); color: var(--text-dim); font-size: 0.75rem; font-weight: 700;
	}
	.bench-list { display: flex; flex-wrap: wrap; gap: 0.4rem; }
	.chip {
		display: inline-flex; align-items: center; gap: 0.4rem; padding: 0.3rem 0.7rem; border-radius: var(--radius-md);
		background: var(--map-badge-bg); border: 1px solid var(--map-badge-border); color: var(--accent);
		font-size: 0.78rem; font-weight: 700; cursor: grab; user-select: none; -webkit-user-select: none; -webkit-touch-callout: none;
		transition: background 0.15s, border-color 0.15s, opacity 0.15s;
	}
	.chip:hover { background: var(--map-badge-hover); }
	.chip.picked { background: var(--accent-solid); border-color: var(--accent-solid); color: white; }
	.chip.dragging { opacity: 0.4; }
	.chip-team { font-weight: 500; font-size: 0.72rem; color: var(--text-dim); }
	.chip.picked .chip-team { color: rgba(255, 255, 255, 0.8); }

	@media (max-width: 900px) {
		.bench { flex-shrink: 0; padding: 0.5rem 0.7rem; }
		.bench-list { flex-wrap: nowrap; overflow-x: auto; scrollbar-width: none; padding-bottom: 0.1rem; }
		.chip { flex-shrink: 0; }
	}
</style>
