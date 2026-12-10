/**
 * Vite plugin for llm-localizator (draft).
 *
 * In `vite dev` only:
 *  - forwards `GET <route>/<locale>/<namespace>` to the local `llm-localizator web` server's `/api/bundle`, so a
 *    browser runtime (for example `@llm-localizator/i18next-backend`) can load live translations. The server
 *    allows no cross-origin calls, so the browser never talks to it directly; the dev server does.
 *  - checks the bundle etags every `pollMs` and sends the HMR event `llm-localizator:update` when a translation
 *    changed in the review UI, so the page reloads its strings without a full reload.
 *  - optionally pushes the source message file to `POST /api/push-strings` when it changes (`pushSource`).
 *
 * The plugin talks only to `baseUrl`, which must be a loopback address. The session token is read from the
 * `LLM_LOCALIZATOR_TOKEN` environment variable on the dev machine and is never sent to the browser.
 * In `vite build` the plugin does nothing: production reads the static message files.
 */

import { readFile } from 'node:fs/promises';
import * as path from 'node:path';

export interface LlmLocalizatorOptions {
	/** Project name registered in `llm-localizator web`. */
	project: string;
	/** Locales to watch for changes, for example `['de', 'fr']`. */
	locales: string[];
	/** Namespaces to watch. Use `['']` for one file per locale. Default `['']`. */
	namespaces?: string[];
	/** Local server address. Default `http://127.0.0.1:8770`. */
	baseUrl?: string;
	/** Dev-server path the browser runtime loads from. Default `/__llm-localizator/bundle`. */
	route?: string;
	/** How often to check for changed translations, in ms. 0 turns it off. Default 3000. */
	pollMs?: number;
	/** Push this source message file (flat or nested JSON) when it changes, for example `{ file, namespace }`. */
	pushSource?: { file: string; namespace?: string };
}

/** The parts of Vite's dev server the plugin uses; kept local so the plugin has no runtime dependency. */
interface DevServer {
	middlewares: { use(fn: (req: Req, res: Res, next: () => void) => void): void };
	ws: { send(payload: { type: 'custom'; event: string; data?: unknown }): void };
	watcher: { add(file: string): void; on(event: 'change', fn: (file: string) => void): void };
	httpServer?: { once(event: 'close', fn: () => void): void } | null;
	config: { root: string; logger: { info(msg: string): void; warn(msg: string): void } };
}
interface Req { url?: string; method?: string }
interface Res { statusCode: number; setHeader(name: string, value: string): void; end(body?: string): void }

const LOOPBACK = new Set(['127.0.0.1', 'localhost', '[::1]', '::1']);

export function assertLoopback(baseUrl: string): URL {
	const url = new URL(baseUrl);
	if (!LOOPBACK.has(url.hostname)) {
		throw new Error(`llm-localizator: baseUrl must be a loopback address, got ${url.hostname}`);
	}
	return url;
}

/** Flattens nested JSON into dotted keys; non-string leaves are skipped. */
export function flatten(obj: unknown, prefix = '', out: Record<string, string> = {}): Record<string, string> {
	if (obj && typeof obj === 'object' && !Array.isArray(obj)) {
		for (const [k, v] of Object.entries(obj as Record<string, unknown>)) {
			const key = prefix ? `${prefix}.${k}` : k;
			if (typeof v === 'string') out[key] = v;
			else flatten(v, key, out);
		}
	}
	return out;
}

/** Splits `<route>/<locale>/<namespace>` (namespace may be empty). Returns null for other paths. */
export function parseRoute(route: string, url: string): { locale: string; namespace: string } | null {
	const pathname = url.split('?')[0];
	if (!pathname.startsWith(route + '/')) return null;
	const parts = pathname.slice(route.length + 1).split('/').map(decodeURIComponent);
	if (!parts[0] || parts.length > 2 || parts.some((p) => p.includes('..'))) return null;
	return { locale: parts[0], namespace: (parts[1] ?? '').replace(/\.json$/, '') };
}

export function bundleUrl(base: URL, project: string, locale: string, namespace: string): string {
	const u = new URL('/api/bundle', base);
	u.searchParams.set('project', project);
	u.searchParams.set('locale', locale);
	if (namespace) u.searchParams.set('namespace', namespace);
	return u.toString();
}

export default function llmLocalizator(options: LlmLocalizatorOptions) {
	const base = assertLoopback(options.baseUrl ?? 'http://127.0.0.1:8770');
	const route = (options.route ?? '/__llm-localizator/bundle').replace(/\/$/, '');
	const namespaces = options.namespaces ?? [''];
	const pollMs = options.pollMs ?? 3000;

	return {
		name: 'llm-localizator',
		apply: 'serve' as const,

		configureServer(server: DevServer) {
			const log = server.config.logger;

			server.middlewares.use(async (req, res, next) => {
				const hit = req.method === 'GET' && req.url ? parseRoute(route, req.url) : null;
				if (!hit) return next();
				try {
					const r = await fetch(bundleUrl(base, options.project, hit.locale, hit.namespace));
					const body = (await r.json()) as { messages?: Record<string, unknown> };
					const messages = body.messages ?? {};
					res.statusCode = r.ok ? 200 : r.status;
					res.setHeader('Content-Type', 'application/json; charset=utf-8');
					res.setHeader('Cache-Control', 'no-store');
					res.end(JSON.stringify(messages[hit.namespace] ?? {}));
				} catch (e) {
					res.statusCode = 502;
					res.end(JSON.stringify({ error: `llm-localizator server not reachable at ${base.origin}` }));
				}
			});

			if (pollMs > 0) {
				const etags = new Map<string, string>();
				const timer = setInterval(async () => {
					for (const locale of options.locales) {
						for (const ns of namespaces) {
							try {
								const r = await fetch(bundleUrl(base, options.project, locale, ns));
								if (!r.ok) continue;
								const { etag } = (await r.json()) as { etag?: string };
								const k = `${locale}/${ns}`;
								const prev = etags.get(k);
								if (etag) etags.set(k, etag);
								if (prev && etag && prev !== etag) {
									server.ws.send({ type: 'custom', event: 'llm-localizator:update', data: { locale, namespace: ns } });
								}
							} catch {
								/* server not running: stay quiet, try again next tick */
							}
						}
					}
				}, pollMs);
				server.httpServer?.once('close', () => clearInterval(timer));
			}

			if (options.pushSource) {
				const file = path.resolve(server.config.root, options.pushSource.file);
				const token = process.env.LLM_LOCALIZATOR_TOKEN;
				if (!token) {
					log.warn("llm-localizator: set LLM_LOCALIZATOR_TOKEN (the server's web.token file) to push source strings; pushing is off.");
				} else {
					server.watcher.add(file);
					server.watcher.on('change', async (changed) => {
						if (path.resolve(changed) !== file) return;
						try {
							const strings = flatten(JSON.parse(await readFile(file, 'utf8')));
							const r = await fetch(new URL('/api/push-strings', base), {
								method: 'POST',
								headers: { 'Content-Type': 'application/json', 'X-LLM-Token': token },
								body: JSON.stringify({ project: options.project, namespace: options.pushSource!.namespace ?? '', strings }),
							});
							const out = (await r.json()) as { ok?: boolean; added?: number; updated?: number; summary?: string };
							if (out.ok) log.info(`llm-localizator: pushed source strings (+${out.added ?? 0}, ~${out.updated ?? 0})`);
							else log.warn(`llm-localizator: push failed: ${out.summary ?? r.status}`);
						} catch (e) {
							log.warn(`llm-localizator: push failed: ${(e as Error).message}`);
						}
					});
				}
			}
		},
	};
}
