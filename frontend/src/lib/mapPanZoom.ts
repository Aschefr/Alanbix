// Room plan view helpers for an <svg> drawn with a viewBox: frame the whole room, and pan / pinch with the fingers.

export type ViewBox = { x: number; y: number; w: number; h: number };
type Rect = { x: number; y: number; w?: number; h?: number };
type Layout = { tables?: Rect[]; furniture?: Rect[]; seats?: Rect[] };

/** The viewBox that shows the whole room in a box of this size, without stretching it or cutting a side. */
export function fitRoom(layout: Layout, seatSize: number, boxW: number, boxH: number, padding = 30): ViewBox | null {
	let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
	const take = (x: number, y: number, w: number, h: number) => {
		minX = Math.min(minX, x); minY = Math.min(minY, y);
		maxX = Math.max(maxX, x + w); maxY = Math.max(maxY, y + h);
	};
	for (const t of layout.tables || []) take(t.x, t.y, t.w || 0, t.h || 0);
	for (const f of layout.furniture || []) take(f.x, f.y, f.w || 0, f.h || 0);
	for (const s of layout.seats || []) take(s.x, s.y, seatSize, seatSize);
	if (minX === Infinity || !boxW || !boxH) return null;

	let w = maxX - minX + padding * 2;
	let h = maxY - minY + padding * 2;
	// Same shape as the box on screen: the room is centred and nothing is cut
	const aspect = boxW / boxH;
	if (w / h > aspect) h = w / aspect; else w = h * aspect;
	return { x: (minX + maxX) / 2 - w / 2, y: (minY + maxY) / 2 - h / 2, w, h };
}

/** Zooms around the centre of the view (for the + and - buttons). factor < 1 zooms in. */
export function zoomAround(vb: ViewBox, factor: number, min = 200, max = 3000): ViewBox {
	const w = Math.max(min, Math.min(max, vb.w * factor));
	const h = vb.h * (w / vb.w);
	return { x: vb.x + (vb.w - w) / 2, y: vb.y + (vb.h - h) / 2, w, h };
}

/** One finger pans, two fingers pinch. get/set read and write the viewBox; moved() says a finger moved
 * (a tap that moved is not a seat choice). */
export function touchPanZoom(svg: () => SVGSVGElement | null, get: () => ViewBox, set: (vb: ViewBox) => void, onMove: () => void) {
	let start: { x: number; y: number } | null = null;
	let startVb: ViewBox = get();
	let pinchDist = 0;
	let pinchCentre = { x: 0, y: 0 };
	const dist = (a: Touch, b: Touch) => Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY);

	function toSvg(x: number, y: number) {
		const el = svg();
		const ctm = el?.getScreenCTM();
		if (!el || !ctm) return { x: 0, y: 0 };
		const pt = el.createSVGPoint();
		pt.x = x; pt.y = y;
		const p = pt.matrixTransform(ctm.inverse());
		return { x: p.x, y: p.y };
	}

	return {
		start(e: TouchEvent) {
			startVb = get();
			if (e.touches.length === 1) {
				start = { x: e.touches[0].clientX, y: e.touches[0].clientY };
				pinchDist = 0;
			} else if (e.touches.length === 2) {
				start = null;
				pinchDist = dist(e.touches[0], e.touches[1]);
				pinchCentre = toSvg((e.touches[0].clientX + e.touches[1].clientX) / 2, (e.touches[0].clientY + e.touches[1].clientY) / 2);
				onMove();
			}
		},
		move(e: TouchEvent) {
			const el = svg();
			const ctm = el?.getScreenCTM();
			if (!ctm) return;
			if (e.touches.length === 1 && start) {
				const dx = e.touches[0].clientX - start.x;
				const dy = e.touches[0].clientY - start.y;
				if (Math.abs(dx) > 4 || Math.abs(dy) > 4) onMove();
				set({ ...startVb, x: startVb.x - dx / ctm.a, y: startVb.y - dy / ctm.d });
				e.preventDefault();
			} else if (e.touches.length === 2 && pinchDist > 0) {
				const factor = pinchDist / Math.max(dist(e.touches[0], e.touches[1]), 10);
				const w = Math.max(200, Math.min(3000, startVb.w * factor));
				const ratio = w / startVb.w;
				set({
					x: pinchCentre.x - (pinchCentre.x - startVb.x) * ratio,
					y: pinchCentre.y - (pinchCentre.y - startVb.y) * ratio,
					w, h: startVb.h * ratio
				});
				e.preventDefault();
			}
		},
		end(e: TouchEvent) {
			// Lifting one finger of a pinch: the other one pans from here
			if (e.touches.length === 1) {
				startVb = get();
				start = { x: e.touches[0].clientX, y: e.touches[0].clientY };
				pinchDist = 0;
			} else if (!e.touches.length) {
				start = null;
				pinchDist = 0;
			}
		}
	};
}
