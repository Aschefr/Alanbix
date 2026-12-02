<script>
	// Projector, "Room map": the tables, the furniture and who sits where. Moved as it was out of the page.
	import { t } from '$lib/i18nStore';
	import { clip, teamColor } from '$lib/seatText';
	import Icon from '$lib/components/Icon.svelte';
	import { furnitureIcon } from '$lib/roomLayout';

	export let roomLayout = { seats: [], tables: [] };
	export let allUsers = [];

	function getOccupant(seatId, usersList) {
		return usersList.find(u => u.seat_id === seatId);
	}

	$: occupiedSeats = roomLayout.seats.filter(s => getOccupant(s.id, allUsers)).length;
	$: totalSeats = roomLayout.seats.length;
	$: mapViewBox = (() => {
		const items = [...(roomLayout.seats || []).map(s => ({ x: s.x, y: s.y, w: 50, h: 50 })),
			...(roomLayout.tables || []).map(t => ({ x: t.x, y: t.y, w: t.w, h: t.h })),
			...(roomLayout.furniture || []).map(f => ({ x: f.x, y: f.y, w: f.w, h: f.h }))];
		if (items.length === 0) return '0 0 900 600';
		const pad = 15;
		const minX = Math.min(...items.map(i => i.x)) - pad;
		const minY = Math.min(...items.map(i => i.y)) - pad;
		const maxX = Math.max(...items.map(i => i.x + i.w)) + pad;
		const maxY = Math.max(...items.map(i => i.y + i.h)) + pad;
		return `${minX} ${minY} ${maxX - minX} ${maxY - minY}`;
	})();
</script>

<div class="spec-map-wrap">
	<svg viewBox={mapViewBox} class="spec-map">
		<defs>
			<pattern id="spec-grid" width="40" height="40" patternUnits="userSpaceOnUse">
				<path d="M 40 0 L 0 0 0 40" fill="none" stroke="var(--map-grid-stroke)" stroke-width="1"/>
			</pattern>
		</defs>
		<rect width="100%" height="100%" fill="url(#spec-grid)"/>
		{#each roomLayout.tables as table}
			{@const cx = table.x + table.w / 2}
			{@const cy = table.y + table.h / 2}
			<g transform="rotate({table.rotation || 0}, {cx}, {cy})">
				<rect x={table.x} y={table.y} width={table.w} height={table.h} rx="6" fill="var(--map-table-fill)" stroke="var(--map-table-stroke)" stroke-width="1.5"/>
				<text x={cx} y={cy + 4} text-anchor="middle" fill="var(--text-muted)" font-size="12" font-weight="700">{table.label}</text>
			</g>
		{/each}
		{#each (roomLayout.furniture || []) as furn}
			{@const fcx = furn.x + furn.w / 2}
			{@const fcy = furn.y + furn.h / 2}
			<g transform="rotate({furn.rotation || 0}, {fcx}, {fcy})">
				<rect x={furn.x} y={furn.y} width={furn.w} height={furn.h} rx="5"
					fill="rgba(245,158,11,0.1)" stroke="rgba(245,158,11,0.4)" stroke-width="1.5" stroke-dasharray="5 2"/>
				<foreignObject x={furn.x} y={furn.y} width={furn.w} height={furn.h} style="pointer-events:none">
					<div style="display:flex;flex-direction:column;align-items:center;justify-content:center;width:100%;height:100%;line-height:1.1;">
						<span style="display:inline-flex;color:#f59e0b;"><Icon name={furnitureIcon(furn)} size={furn.h <= 40 ? 16 : 24} /></span>
						<span style="font-size: {furn.h <= 40 ? '10px' : '12px'};font-weight:700;color:#f59e0b;margin-top:2px;text-align:center;word-break:break-all;padding:0 4px;">{furn.label}</span>
					</div>
				</foreignObject>
			</g>
		{/each}
		{#each roomLayout.seats as seat}
		{@const occ = getOccupant(seat.id, allUsers)}
		{@const scx = seat.x + 25}
		{@const scy = seat.y + 25}
		<g transform="rotate({seat.rotation || 0}, {scx}, {scy})">
			<clipPath id="spec-clip-{seat.id}">
				<rect x={seat.x + 2} y={seat.y} width="46" height="50"/>
			</clipPath>
			<rect x={seat.x} y={seat.y} width="50" height="50" rx="6"
				fill={occ ? 'var(--map-seat-mine-fill)' : 'var(--map-seat-fill)'}
				stroke={occ ? 'var(--accent)' : 'var(--map-seat-stroke)'} stroke-width="1.5"/>
			<g clip-path="url(#spec-clip-{seat.id})">
				{#if occ}
					{#if occ.avatar_url}
						<text x={scx} y={seat.y + 9} text-anchor="middle" fill="var(--text-muted)" font-size="5" font-weight="800">{seat.id}</text>
						<clipPath id="spec-avatar-clip-{seat.id}">
							{#if occ.avatar_shape === 'rounded'}
								<rect x={scx - 9} y={seat.y + 11} width="18" height="18" rx="3" ry="3" />
							{:else if occ.avatar_shape === 'square'}
								<rect x={scx - 9} y={seat.y + 11} width="18" height="18" />
							{:else}
								<circle cx={scx} cy={seat.y + 20} r="9" />
							{/if}
						</clipPath>
						<image href={occ.avatar_url} x={scx - 9} y={seat.y + 11} width="18" height="18" clip-path="url(#spec-avatar-clip-{seat.id})" />
						{@const shownA = clip(occ.username, 9)}
						<text x={scx} y={seat.y + 38} text-anchor="middle" fill="var(--map-seat-player-fill)" font-size="7.5" font-weight="700"
							textLength={shownA.length > 7 ? 44 : null}
							lengthAdjust="spacingAndGlyphs"
						>{shownA}</text>
						{#if occ.team_name}
							<!-- little room under the avatar: a short tag of the team behind its colour chip -->
							<circle cx={seat.x + 9} cy={seat.y + 44.6} r="2" fill={teamColor(occ.team_name)} />
							<text x={seat.x + 13} y={seat.y + 46.8} fill="var(--text-dim)" font-size="6" font-weight="600">{clip(occ.team_name, 7)}</text>
						{/if}
					{:else}
						<text x={scx} y={seat.y + 13} text-anchor="middle" fill="var(--text-muted)" font-size="7" font-weight="800">{seat.id}</text>
						{@const shown = clip(occ.username, 10)}
						<text x={scx} y={seat.y + (occ.team_name ? 27 : 31)} text-anchor="middle" fill="var(--map-seat-player-fill)" font-size="11" font-weight="700"
							textLength={shown.length > 7 ? 44 : null}
							lengthAdjust="spacingAndGlyphs"
						>{shown}</text>
						{#if occ.team_name}
							{@const team = clip(occ.team_name, 8)}
							<circle cx={seat.x + 6} cy={seat.y + 38.5} r="2.6" fill={teamColor(occ.team_name)} />
							<text x={seat.x + 11} y={seat.y + 41.5} fill="var(--text-dim)" font-size="8.5" font-weight="600"
								textLength={team.length > 6 ? 36 : null}
								lengthAdjust="spacingAndGlyphs"
							>{team}</text>
						{/if}
					{/if}
				{:else}
					<text x={scx} y={seat.y + 13} text-anchor="middle" fill="var(--text-muted)" font-size="7" font-weight="800">{seat.id}</text>
					<text x={scx} y={scy + 4} text-anchor="middle" fill="var(--text-muted)" font-size="8">{$t("spec_seat_free")}</text>
				{/if}
			</g>
		</g>
	{/each}
	</svg>
</div>
<div class="spec-map-legend">
	<span>{$t("spec_map_occupied")} ({occupiedSeats})</span>
	<span>{$t("spec_map_free")} ({totalSeats - occupiedSeats})</span>
</div>

<style>
	.spec-map-wrap { width: 100%; aspect-ratio: 3/2; max-height: 65vh; }
	.spec-map { width: 100%; height: 100%; border-radius: var(--radius-lg); background: var(--surface-sunken, rgba(0,0,0,0.2)); border: 1px solid var(--glass-border, rgba(255,255,255,0.06)); }
	.spec-map-legend { display: flex; justify-content: center; gap: 2rem; margin-top: 1rem; font-size: 1rem; color: var(--text-muted); }
</style>
