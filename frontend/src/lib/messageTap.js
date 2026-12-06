/**
 * Chat message action bars follow the mouse hover. On a touch screen a tap on the message opens its bar
 * and a second tap closes it (the sticky "hover" of mobile browsers never closed it).
 * Returns the message id whose bar should be open after this tap.
 */
export function tapToggle(event, openId, msgId) {
	if (typeof window === 'undefined' || window.matchMedia('(hover: hover)').matches) return openId;
	// A tap on a button, link, image or field does its own job
	if (event.target.closest('button, a, input, textarea, img, [role="button"]')) return openId;
	return openId === msgId ? null : msgId;
}
