<svelte:options namespace="svg" />

<script>
	// What a seat of the room map shows inside its tile. Zoomed in: its number, the player's name and team.
	// Whole room on screen (overview), names would print too small: a taken seat shows the player's avatar,
	// or their initials, ringed with their team's colour; a free seat shows its number in large.
	import { t } from '$lib/i18nStore';
	import { SEAT_SIZE } from '$lib/roomLayout';
	import { clip, teamColor, initials } from '$lib/seatText';
	import { monogramHue } from '$lib/monogram';

	export let seat;
	export let occupant = null;
	export let number = '';
	export let overview = false;
	export let mine = false;

	$: scx = seat.x + SEAT_SIZE / 2;
	$: cy = seat.y + SEAT_SIZE / 2;
	const R = 16;          // the avatar's half size, in map units
	$: shape = occupant?.avatar_shape || 'circle';
	$: corner = shape === 'square' ? 2 : shape === 'rounded' ? 7 : R;
</script>

<clipPath id="clip-{seat.id}">
	<rect x={seat.x + 2} y={seat.y} width={SEAT_SIZE - 4} height={SEAT_SIZE} />
</clipPath>
<g clip-path="url(#clip-{seat.id})">
	{#if overview && occupant}
		{#if occupant.team_name}
			<!-- the team as a ring of its colour around the face -->
			<rect x={scx - R - 3} y={cy - R - 3} width={2 * R + 6} height={2 * R + 6} rx={corner + 3}
				fill="none" stroke={teamColor(occupant.team_name)} stroke-width="2.5" class="st-none" />
		{/if}
		{#if occupant.avatar_url}
			<clipPath id="seat-av-{seat.id}">
				<rect x={scx - R} y={cy - R} width={2 * R} height={2 * R} rx={corner} />
			</clipPath>
			<image href={occupant.avatar_url} x={scx - R} y={cy - R} width={2 * R} height={2 * R}
				preserveAspectRatio="xMidYMid slice" clip-path="url(#seat-av-{seat.id})" class="st-none" />
		{:else}
			<g style={`--mono-h: ${monogramHue(occupant.username)}`} class="st-none">
				<rect x={scx - R} y={cy - R} width={2 * R} height={2 * R} rx={corner} class="st-mono" />
				<text x={scx} y={cy + 5.5} text-anchor="middle" class="st-mono-letters">{initials(occupant.username)}</text>
			</g>
		{/if}
	{:else if overview}
		<text x={scx} y={seat.y + 33} text-anchor="middle" class="st-label st-label-big" class:mine>{number}</text>
	{:else}
		<text x={scx} y={seat.y + 11} text-anchor="middle" class="st-label" class:mine>{number}</text>
		{#if occupant}
			{@const shown = clip(occupant.username, 10)}
			<!-- the name as large as the tile allows; a long one is cut, the full name is in the tooltip and the card -->
			<text x={scx} y={seat.y + (occupant.team_name ? 27 : 31)} text-anchor="middle" class="st-player"
				textLength={shown.length > 7 ? SEAT_SIZE - 6 : null}
				lengthAdjust="spacingAndGlyphs"
			>{shown}</text>
			{#if occupant.team_name}
				{@const team = clip(occupant.team_name, 8)}
				<!-- the team stays on a second line, behind a small chip of its colour -->
				<circle cx={seat.x + 6} cy={seat.y + 38.5} r="2.6" fill={teamColor(occupant.team_name)} class="st-none" />
				<text x={seat.x + 11} y={seat.y + 41.5} class="st-team"
					textLength={team.length > 6 ? SEAT_SIZE - 14 : null}
					lengthAdjust="spacingAndGlyphs"
				>{team}</text>
			{/if}
		{:else}
			<text x={scx} y={seat.y + 32} text-anchor="middle" class="st-free">{$t("map_legend_free")}</text>
		{/if}
	{/if}
</g>

<style>
	.st-none { pointer-events: none; }
	.st-label { fill: var(--text-dim); font-size: 8px; font-weight: 700; pointer-events: none; }
	.st-label.mine { fill: var(--accent); }
	.st-label-big { font-size: 18px; }
	.st-player { fill: var(--map-seat-player-fill); font-size: 11px; font-weight: 700; pointer-events: none; }
	.st-team { fill: var(--text-dim); font-size: 8.5px; font-weight: 600; pointer-events: none; }
	.st-free { fill: var(--text-muted); font-size: 9px; pointer-events: none; }
	/* the app's monogram colours (app.css .monogram), drawn in SVG */
	.st-mono {
		--mono-c: hsl(var(--mono-h, 217) 70% 55%);
		fill: color-mix(in srgb, var(--mono-c) 22%, var(--bg-secondary));
		stroke: color-mix(in srgb, var(--mono-c) 40%, transparent); stroke-width: 1;
	}
	.st-mono-letters {
		--mono-c: hsl(var(--mono-h, 217) 70% 55%);
		fill: color-mix(in srgb, var(--mono-c) 72%, var(--text-main)); font-size: 15px; font-weight: 800;
	}
</style>
