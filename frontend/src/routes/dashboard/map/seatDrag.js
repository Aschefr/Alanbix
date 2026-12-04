// Dragging a player onto a seat of the room map (admin).
// Mouse: the drag starts after a few pixels of movement, so a plain click stays a click.
// Touch: it starts after a press held still, so a finger that moves keeps panning the map.

const MOUSE_SLOP = 5;
const TOUCH_SLOP = 8;
const LONG_PRESS_MS = 350;

/** What is under the finger or the pointer: a seat id, 'bench' (the unseated players' bar) or null. */
export function dropTargetAt(x, y) {
	// The first layer under the point, skipping toasts: a message shown over a seat must not hide it
	const els = typeof document !== 'undefined' ? document.elementsFromPoint(x, y) : [];
	const el = els.find(e => !e.closest?.('.toast-container'));
	const seat = el?.closest?.('[data-seat-id]');
	if (seat) return seat.getAttribute('data-seat-id');
	return el?.closest?.('[data-bench]') ? 'bench' : null;
}

/**
 * Call from a pointerdown. `cb.onStart(point)` once the press becomes a drag, `cb.onMove(point)` while it
 * goes on, then `cb.onDrop(point)` or `cb.onCancel()`. Returns a function that abandons the press.
 */
export function pressToDrag(e, cb) {
	if (e.button !== undefined && e.button !== 0) return () => {};
	const touch = e.pointerType === 'touch' || e.pointerType === 'pen';
	const id = e.pointerId;
	const x0 = e.clientX, y0 = e.clientY;
	let point = { x: x0, y: y0 };
	let active = false, done = false;

	const begin = () => {
		if (done || active) return;
		active = true;
		// A long press would otherwise open the text selection or the context menu
		window.getSelection?.()?.removeAllRanges?.();
		cb.onStart?.(point);
	};
	const timer = touch ? setTimeout(begin, LONG_PRESS_MS) : null;

	function move(ev) {
		if (ev.touches && ev.touches.length > 1) return finish(false);
		if (ev.pointerId !== undefined && ev.pointerId !== id) return;
		const p = ev.touches ? ev.touches[0] : ev;
		point = { x: p.clientX, y: p.clientY };
		if (!active) {
			const d = Math.hypot(point.x - x0, point.y - y0);
			if (touch) { if (d > TOUCH_SLOP) finish(false); return; }
			if (d <= MOUSE_SLOP) return;
			begin();
		}
		if (ev.cancelable) ev.preventDefault();   // no scroll nor pan under a dragged player
		cb.onMove?.(point);
	}
	const up = (ev) => { if (ev.pointerId === undefined || ev.pointerId === id) finish(true); };
	const cancel = (ev) => { if (ev.pointerId === undefined || ev.pointerId === id) finish(false); };
	const noMenu = (ev) => { if (active) ev.preventDefault(); };

	function finish(drop) {
		if (done) return;
		done = true;
		clearTimeout(timer);
		window.removeEventListener('pointermove', move);
		window.removeEventListener('touchmove', move);
		window.removeEventListener('pointerup', up);
		window.removeEventListener('touchend', up);
		window.removeEventListener('pointercancel', cancel);
		window.removeEventListener('contextmenu', noMenu);
		if (active) (drop ? cb.onDrop?.(point) : cb.onCancel?.());
	}

	window.addEventListener('pointermove', move);
	window.addEventListener('touchmove', move, { passive: false });
	window.addEventListener('pointerup', up);
	window.addEventListener('touchend', up);
	window.addEventListener('pointercancel', cancel);
	window.addEventListener('contextmenu', noMenu);
	return () => finish(false);
}
