// Stands in for a game cover that is missing: the initials of the game ("Xonotic" -> "X",
// "Faux Jeu Test" -> "FJ", "Quake 3 Arena" -> "Q3"). Paired with the global .monogram style.
export function monogram(name) {
	const words = String(name || '').match(/[\p{L}\p{N}]+/gu) || [];
	if (!words.length) return '?';
	return words.slice(0, 2).map(w => w[0]).join('').toUpperCase();
}

// Each game keeps one hue of its own, so tournaments of different games tell apart at a glance.
// Red, amber and the mention violet are left out: they already mean danger, administration, highlight.
const HUES = [217, 195, 175, 150, 240, 330, 125, 205];
export function monogramHue(name) {
	let h = 0;
	for (const ch of String(name || '')) h = (h * 31 + ch.codePointAt(0)) % 9973;
	return HUES[h % HUES.length];
}

// The style of a cover square: the image when there is one, otherwise the game's hue for its initials.
export function coverStyle(image, name) {
	return image ? `background-image: url(${image})` : `--mono-h: ${monogramHue(name)}`;
}
