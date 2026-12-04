<script>
	// The page is now "My games" (/dashboard/games). Old links land there, and an older Alanbix Pilote
	// still opens this address with ?pilote=<request> to have the PC allowed: the query goes along.
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';

	onMount(() => goto('/dashboard/games' + window.location.search, { replaceState: true }));
</script>
