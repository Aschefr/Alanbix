// Text on the room map tiles (player page and projector).

// a name too long for its tile is cut with an ellipsis (the tooltip and the seat card keep it whole)
export const clip = (text, max) => (text.length > max ? text.slice(0, max - 1).trimEnd() + '…' : text);

// each team gets a steady colour of its own, from its name
export function teamColor(name) {
	let h = 0;
	for (const ch of name) h = (h * 31 + ch.codePointAt(0)) % 360;
	return `hsl(${h} 70% 55%)`;
}
