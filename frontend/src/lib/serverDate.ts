// The server stores and sends dates in UTC without saying so ("2026-12-16T13:02:00").
// Read as is, the browser takes them for local time and shows every time an hour or two off.
export function serverDate(value: string | number | Date | null | undefined): Date {
	if (value instanceof Date || typeof value === 'number') return new Date(value);
	if (!value) return new Date(NaN);
	const iso = String(value).replace(' ', 'T');
	return new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : iso + 'Z');
}
