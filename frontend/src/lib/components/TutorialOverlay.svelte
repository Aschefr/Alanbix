<script>
	import { onMount, onDestroy, tick } from 'svelte';
	import { t } from '$lib/i18nStore';
	import Icon from '$lib/components/Icon.svelte';
	import { tutorialActive, tutorialStepIndex, TUTORIAL_STEPS, stepTarget, stopTutorial } from '$lib/tutorialStore';

	const PADDING = 8;
	const MARGIN = 12;

	let active = false;
	let stepIndex = 0;
	let steps = []; // the steps whose menu entry is on screen, picked when the tour starts
	let targetRect = null;
	let windowWidth = typeof window !== 'undefined' ? window.innerWidth : 1000;
	let windowHeight = typeof window !== 'undefined' ? window.innerHeight : 1000;
	let panelX = 0;
	let panelY = 0;
	let panelHeight = 220;
	let hasPositioned = false;

	$: panelWidth = Math.min(320, windowWidth - MARGIN * 2);
	$: currentStep = steps[stepIndex];
	$: isLast = stepIndex === steps.length - 1;

	const unsubActive = tutorialActive.subscribe(v => {
		active = v;
		if (!active) hasPositioned = false;
		if (active) setTimeout(begin, 400); // the menu may still be loading its LANCommander entry
	});
	const unsubStep = tutorialStepIndex.subscribe(v => {
		stepIndex = v;
		if (active) setTimeout(updatePosition, 50);
	});

	function begin() {
		steps = TUTORIAL_STEPS.filter(step => stepTarget(step));
		if (!steps.length) { stopTutorial(); return; }
		tutorialStepIndex.set(0);
		updatePosition();
	}

	function next() {
		if (isLast) stopTutorial();
		else tutorialStepIndex.set(stepIndex + 1);
	}

	function prev() {
		tutorialStepIndex.set(Math.max(0, stepIndex - 1));
	}

	async function updatePosition() {
		if (!active || !steps[stepIndex]) return;
		await tick();
		const el = stepTarget(steps[stepIndex]);
		if (!el) {
			targetRect = null;
			panelX = (windowWidth - panelWidth) / 2;
			panelY = (windowHeight - panelHeight) / 2;
			return;
		}
		const rect = el.getBoundingClientRect();
		targetRect = { x: rect.x - PADDING, y: rect.y - PADDING, w: rect.width + PADDING * 2, h: rect.height + PADDING * 2 };

		// Beside the entry when there is room (side menu), otherwise below it, or above it (bottom bar)
		let x, y;
		if (targetRect.x + targetRect.w + 20 + panelWidth + MARGIN < windowWidth) {
			x = targetRect.x + targetRect.w + 20;
			y = targetRect.y;
		} else if (targetRect.y + targetRect.h + 20 + panelHeight + MARGIN < windowHeight) {
			x = targetRect.x;
			y = targetRect.y + targetRect.h + 20;
		} else {
			x = targetRect.x;
			y = targetRect.y - panelHeight - 20;
		}
		panelX = Math.min(Math.max(MARGIN, x), windowWidth - panelWidth - MARGIN);
		panelY = Math.min(Math.max(MARGIN, y), windowHeight - panelHeight - MARGIN);
		if (!hasPositioned) requestAnimationFrame(() => { hasPositioned = true; });
	}

	function onResize() {
		windowWidth = window.innerWidth;
		windowHeight = window.innerHeight;
		updatePosition();
	}

	onMount(() => {
		window.addEventListener('resize', onResize);
	});

	onDestroy(() => {
		unsubActive();
		unsubStep();
		if (typeof window !== 'undefined') window.removeEventListener('resize', onResize);
	});
</script>

{#if active && currentStep}
<!-- svelte-ignore a11y-no-static-element-interactions a11y-click-events-have-key-events -->
<div class="tutorial-overlay" on:click={stopTutorial}>
	<svg class="tutorial-mask" width="100%" height="100%">
		<defs>
			<mask id="cutout">
				<rect x="0" y="0" width="100%" height="100%" fill="white" />
				{#if targetRect}
					<rect x={targetRect.x} y={targetRect.y} width={targetRect.w} height={targetRect.h} rx="4" fill="black" />
				{/if}
			</mask>
		</defs>
		<rect x="0" y="0" width="100%" height="100%" fill="rgba(0,0,0,0.85)" mask="url(#cutout)" />
		{#if targetRect}
			<rect x={targetRect.x} y={targetRect.y} width={targetRect.w} height={targetRect.h} rx="4"
				fill="none" stroke="var(--accent)" stroke-width="2" stroke-dasharray="6 4" class="highlight-border" />
		{/if}
	</svg>

	<!-- svelte-ignore a11y-no-noninteractive-element-interactions -->
	<div class="tutorial-panel glass animate-in" class:positioned={hasPositioned} role="dialog" aria-labelledby="tutorial-title"
		style="left: {panelX}px; top: {panelY}px; width: {panelWidth}px;"
		bind:offsetHeight={panelHeight} on:click|stopPropagation>
		<div class="panel-header">
			<h3 id="tutorial-title"><Icon name={currentStep.icon} size={18} /> {$t(`tutorial_${currentStep.id}_title`)}</h3>
			<span class="step-count">{stepIndex + 1} / {steps.length}</span>
		</div>
		<p>{$t(`tutorial_${currentStep.id}_text`)}</p>

		<div class="panel-actions">
			<button class="btn-link text-dim" on:click={stopTutorial}>{$t('tutorial_quit')}</button>
			<div class="nav-buttons">
				{#if stepIndex > 0}
					<button class="btn-secondary btn-sm" on:click={prev}>{$t('tutorial_prev')}</button>
				{/if}
				<button class="btn-primary btn-sm" on:click={next}>
					{#if isLast}{$t('tutorial_finish')} <Icon name="check" size={14} />{:else}{$t('tutorial_next')} <Icon name="chevron-right" size={14} />{/if}
				</button>
			</div>
		</div>
	</div>
</div>
{/if}

<style>
	.tutorial-overlay { position: fixed; inset: 0; z-index: 9999; pointer-events: auto; cursor: pointer; }
	.tutorial-mask { position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; }
	.highlight-border { animation: dash 1s linear infinite; }
	@keyframes dash { to { stroke-dashoffset: -10; } }

	.tutorial-panel {
		position: absolute;
		box-sizing: border-box;
		padding: 1.25rem;
		border-radius: var(--radius-lg);
		background: var(--bg-secondary);
		box-shadow: var(--modal-shadow);
		border: 1px solid var(--accent);
		z-index: 10000;
		cursor: default;
	}
	.tutorial-panel.positioned {
		transition: left 0.25s cubic-bezier(0.4, 0, 0.2, 1), top 0.25s cubic-bezier(0.4, 0, 0.2, 1);
	}
	.panel-header { display: flex; justify-content: space-between; align-items: center; gap: 0.5rem; margin-bottom: 0.75rem; }
	.panel-header h3 { margin: 0; display: inline-flex; align-items: center; gap: 0.45rem; font-size: 1.05rem; color: var(--text-main); }
	.panel-header h3 :global(svg) { color: var(--accent); flex-shrink: 0; }
	.step-count { flex-shrink: 0; font-size: 0.8rem; color: var(--accent); font-weight: bold; background: var(--accent-soft); padding: 0.2rem 0.6rem; border-radius: var(--radius-sm); font-variant-numeric: tabular-nums; }
	.tutorial-panel p { margin: 0 0 1.25rem 0; font-size: 0.9rem; color: var(--text-dim); line-height: 1.5; }
	.panel-actions { display: flex; justify-content: space-between; align-items: center; gap: 0.5rem; }
	.panel-actions .btn-link {
		background: transparent;
		border: 1px solid transparent;
		color: var(--text-dim);
		padding: 0.35rem 0.6rem;
		border-radius: var(--radius-md);
		font-size: 0.85rem;
		font-weight: 600;
		cursor: pointer;
		transition: background 0.15s ease, color 0.15s ease, border-color 0.15s ease;
	}
	.panel-actions .btn-link:hover { color: var(--text-main); background: var(--hover-tint); border-color: var(--glass-border); }
	.nav-buttons { display: flex; gap: 0.5rem; }
	.btn-sm { padding: 0.4rem 0.8rem; font-size: 0.85rem; display: inline-flex; align-items: center; gap: 0.3rem; }
</style>
