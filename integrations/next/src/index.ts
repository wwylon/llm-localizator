/**
 * next-intl message loader for llm-localizator (draft).
 *
 * next-intl loads messages on the server, in `i18n/request.ts`. In development this loader reads them from the
 * local `llm-localizator web` server's `GET /api/bundle`, so a translation edited in the review UI shows on the
 * next page load. In production, or when the server is not running, it returns your static messages.
 *
 *   // i18n/request.ts
 *   import { getRequestConfig } from 'next-intl/server';
 *   import { loadMessages } from '@llm-localizator/next';
 *
 *   export default getRequestConfig(async ({ requestLocale }) => {
 *     const locale = (await requestLocale) ?? 'en';
 *     return {
 *       locale,
 *       messages: await loadMessages(locale, {
 *         project: 'my-app',
 *         fallback: async () => (await import(`../messages/${locale}.json`)).default,
 *       }),
 *     };
 *   });
 *
 * The server is only called on a loopback address, from the Next.js server process; nothing reaches the browser.
 */

export type Messages = Record<string, unknown>;

export interface LoadOptions {
	/** Project name registered in `llm-localizator web`. */
	project: string;
	/** The static messages, used in production and whenever the local server cannot answer. */
	fallback: () => Promise<Messages> | Messages;
	/** Local server address. Default `http://127.0.0.1:8770`; only loopback addresses are accepted. */
	baseUrl?: string;
	/** Use the local server. Default: `process.env.NODE_ENV === 'development'`. */
	dev?: boolean;
	/** Give up on the server after this many ms. Default 1500. */
	timeoutMs?: number;
	/** fetch to use (tests). Default the global fetch. */
	fetch?: typeof fetch;
}

const LOOPBACK = new Set(['127.0.0.1', 'localhost', '[::1]', '::1']);

export function assertLoopback(baseUrl: string): URL {
	const url = new URL(baseUrl);
	if (!LOOPBACK.has(url.hostname)) {
		throw new Error(`llm-localizator: baseUrl must be a loopback address, got ${url.hostname}`);
	}
	return url;
}

/**
 * The bundle's `messages` in next-intl's shape. One file per locale (namespace `""`) is returned as it is;
 * one file per namespace (`messages/{locale}/{namespace}.json`) becomes `{ namespace: {...} }`.
 */
export function toNextIntl(messages: Record<string, Messages>): Messages {
	const names = Object.keys(messages);
	if (names.length === 1 && names[0] === '') return messages[''];
	const out: Messages = {};
	for (const [ns, body] of Object.entries(messages)) {
		if (ns === '') Object.assign(out, body);
		else out[ns] = body;
	}
	return out;
}

/** Nested keys win over nothing: fills keys the server does not have yet from the static messages. */
export function mergeDeep(base: Messages, top: Messages): Messages {
	const out: Messages = { ...base };
	for (const [k, v] of Object.entries(top)) {
		const b = out[k];
		out[k] = v && typeof v === 'object' && !Array.isArray(v) && b && typeof b === 'object' && !Array.isArray(b)
			? mergeDeep(b as Messages, v as Messages)
			: v;
	}
	return out;
}

export async function loadMessages(locale: string, options: LoadOptions): Promise<Messages> {
	const dev = options.dev ?? process.env.NODE_ENV === 'development';
	const fallback = await options.fallback();
	if (!dev) return fallback;
	const base = assertLoopback(options.baseUrl ?? 'http://127.0.0.1:8770');
	const url = new URL('/api/bundle', base);
	url.searchParams.set('project', options.project);
	url.searchParams.set('locale', locale);
	const f = options.fetch ?? fetch;
	try {
		const res = await f(url.toString(), {
			cache: 'no-store',
			signal: AbortSignal.timeout(options.timeoutMs ?? 1500),
		});
		if (!res.ok) return fallback;
		const body = (await res.json()) as { messages?: Record<string, Messages> };
		if (!body.messages) return fallback;
		return mergeDeep(fallback, toNextIntl(body.messages));
	} catch {
		return fallback; // server not running: the app keeps working with its own files
	}
}
