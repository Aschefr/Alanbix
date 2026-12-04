// A size in bytes as the "My games" page shows it: "3.2 GB", "450 MB", or "—" when unknown.
// tr: the $t of the component (it reads the unit's text).
export function formatSize(bytes, tr) {
	if (!bytes) return '—';
	const gb = bytes / 1e9;
	const n = gb >= 1 ? gb : bytes / 1e6;
	const text = n.toLocaleString(undefined, { maximumFractionDigits: n >= 10 ? 0 : 1 });
	return tr(gb >= 1 ? 'games_size_gb' : 'games_size_mb', { n: text });
}
