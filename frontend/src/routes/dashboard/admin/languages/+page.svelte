<script>
	// The translation editor now lives in Administration › Settings › Translations; old links land there.
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';

	onMount(() => goto('/dashboard/admin?tab=settings&section=translations', { replaceState: true }));
</script>
