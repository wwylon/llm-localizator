/**
 * i18next backend for llm-localizator (draft).
 *
 * In development it loads translations from the Vite dev server route that `@llm-localizator/vite` serves
 * (`/__llm-localizator/bundle/{lng}/{ns}`), so edits made in the local review UI show up live. In production
 * it loads the static message files the project ships (`/locales/{lng}/{ns}.json` by default).
 *
 * Use:
 *   import LlmBackend from '@llm-localizator/i18next-backend';
 *   i18next.use(LlmBackend).init({ backend: { dev: import.meta.env.DEV } });
 *   // reload on change (Vite):
 *   import.meta.hot?.on('llm-localizator:update', ({ locale, namespace }) =>
 *     i18next.reloadResources([locale], namespace ? [namespace] : undefined));
 */

export interface LlmBackendOptions {
	/** True in development: load from the dev-server route. Default false. */
	dev?: boolean;
	/** Dev route. `{{lng}}` and `{{ns}}` are filled in. */
	devPath?: string;
	/** Production path. `{{lng}}` and `{{ns}}` are filled in. */
	loadPath?: string;
	/** Namespace that means "one file per locale" (sent as an empty namespace in dev). Default `translation`. */
	singleFileNamespace?: string;
	/** fetch to use (tests, SSR). Default the global fetch. */
	fetch?: typeof fetch;
}

type ReadCallback = (err: unknown, data?: Record<string, unknown> | boolean) => void;

export function fillPath(template: string, lng: string, ns: string): string {
	return template.replace(/\{\{lng\}\}/g, encodeURIComponent(lng)).replace(/\{\{ns\}\}/g, encodeURIComponent(ns));
}

export default class LlmBackend {
	static type = 'backend' as const;
	type = 'backend' as const;
	private options: Required<Omit<LlmBackendOptions, 'fetch'>> & { fetch?: typeof fetch } = {
		dev: false,
		devPath: '/__llm-localizator/bundle/{{lng}}/{{ns}}',
		loadPath: '/locales/{{lng}}/{{ns}}.json',
		singleFileNamespace: 'translation',
	};

	constructor(_services?: unknown, options: LlmBackendOptions = {}) {
		this.init(_services, options);
	}

	init(_services: unknown, options: LlmBackendOptions = {}): void {
		this.options = { ...this.options, ...options };
	}

	urlFor(lng: string, ns: string): string {
		const o = this.options;
		if (!o.dev) return fillPath(o.loadPath, lng, ns);
		const devNs = ns === o.singleFileNamespace ? '' : ns;
		return fillPath(o.devPath, lng, devNs).replace(/\/$/, '');
	}

	read(lng: string, ns: string, callback: ReadCallback): void {
		const f = this.options.fetch ?? fetch;
		f(this.urlFor(lng, ns), { cache: 'no-store' })
			.then(async (res) => {
				if (!res.ok) {
					// i18next retries when the second argument is true; 4xx means "not there", so do not retry.
					callback(new Error(`failed loading ${lng}/${ns}: HTTP ${res.status}`), res.status >= 500);
					return;
				}
				callback(null, (await res.json()) as Record<string, unknown>);
			})
			.catch((err) => callback(err, true));
	}
}
