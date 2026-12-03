// What the control room lists as "scores to enter", shared with the administration page, which shows the count on
// the "Régie" tab from the start (not only once the tab has been opened).

export const isDone = (m, cfg) => {
	const a = m.score?.[0] ?? null, b = m.score?.[1] ?? null;
	return a !== null && b !== null && (a !== 0 || b !== 0) && (a !== b || !!cfg?.allow_draws);
};
export const roundOf = (m) => `${m.id?.s ?? 1}_${m.id?.r ?? 1}`;
export const isFfaDone = (m) => (m.score || []).length === m.p.length && m.score.every(s => s !== null && s !== undefined);

export const runningTournaments = (tournaments) => (tournaments || []).filter(tr => tr.status === 'RUNNING' && Array.isArray(tr.bracket));

// For each running tournament: the 1v1 matches of its current round that still need a score.
// Free-for-all matches (3+ players) are scored on the tournament page: listed with a shortcut.
export function scoresToEnter(tournaments) {
	return runningTournaments(tournaments).flatMap(tr => {
		const ffa = tr.bracket.filter(m => (m.p || []).length > 2 && !m.p.includes(0) && !isFfaDone(m));
		if (ffa.length) {
			const current = roundOf(ffa[0]);
			return ffa.filter(m => roundOf(m) === current).map(m => ({ tr, m, ffa: true, key: `${tr.id}_${m.id?.s}_${m.id?.r}_${m.id?.m}` }));
		}
		const playable = tr.bracket.filter(m => (m.p || []).length === 2 && !m.p.includes(0));
		const pending = playable.filter(m => !isDone(m, tr.config));
		if (!pending.length) return [];
		const current = roundOf(pending[0]);
		return pending.filter(m => roundOf(m) === current).map(m => ({ tr, m, key: `${tr.id}_${m.id?.s}_${m.id?.r}_${m.id?.m}` }));
	});
}
