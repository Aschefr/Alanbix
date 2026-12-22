import { marked, Marked } from 'marked';

/**
 * Markdown written by organisers (info page, projector text, game and tournament rules).
 * One renderer for the editor preview and for what players see, so the preview is exact.
 * Single line breaks are kept, as admins type them in a plain text field.
 * Only admins can write this content, so the HTML is not sanitised (same as before).
 */
export function renderMarkdown(text: string | null | undefined): string {
	if (!text) return '';
	return marked.parse(text, { breaks: true, async: false }) as string;
}

/** Text to put inside HTML ({@html}, attributes): every character that can open a tag or close an attribute is escaped. */
export function escapeHtml(text: unknown): string {
	return String(text ?? '')
		.replace(/&/g, '&amp;')
		.replace(/</g, '&lt;')
		.replace(/>/g, '&gt;')
		.replace(/"/g, '&quot;')
		.replace(/'/g, '&#39;');
}

const SAFE_URL = /^(https?:\/\/|mailto:|\/(?!\/)|#)/i;

const untrusted = new Marked({
	breaks: true,
	gfm: true,
	renderer: {
		// Raw HTML in the text is shown as text, never run
		html(token) {
			return escapeHtml(token.text);
		},
		// Only web, mail and in-app links: no javascript: or data: links
		link(token) {
			const label = this.parser.parseInline(token.tokens);
			if (!SAFE_URL.test(token.href.trim())) return label;
			const title = token.title ? ` title="${escapeHtml(token.title)}"` : '';
			return `<a href="${escapeHtml(token.href)}"${title} target="_blank" rel="noopener noreferrer">${label}</a>`;
		},
		image(token) {
			if (!SAFE_URL.test(token.href.trim())) return escapeHtml(token.text);
			return `<img src="${escapeHtml(token.href)}" alt="${escapeHtml(token.text)}">`;
		}
	}
});

/**
 * Markdown written by players, or by the AI from what players wrote (AI chat, conversations
 * seen by admins): raw HTML is shown as text and unsafe links are dropped.
 */
export function renderUntrustedMarkdown(text: string | null | undefined): string {
	if (!text) return '';
	return untrusted.parse(text, { async: false }) as string;
}
