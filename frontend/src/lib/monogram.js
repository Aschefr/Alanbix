// Stands in for a game cover that is missing: the initials of the game ("Xonotic" -> "X",
// "Faux Jeu Test" -> "FJ", "Quake 3 Arena" -> "Q3"). Paired with the global .monogram style.
export function monogram(name) {
	const words = String(name || '').match(/[\p{L}\p{N}]+/gu) || [];
	if (!words.length) return '?';
	return words.slice(0, 2).map(w => w[0]).join('').toUpperCase();
}
