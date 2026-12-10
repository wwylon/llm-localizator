import { test } from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import llmLocalizator, { assertLoopback, flatten, parseRoute, bundleUrl } from '../dist/index.js';

test('only loopback base URLs are accepted', () => {
	assert.equal(assertLoopback('http://127.0.0.1:8770').port, '8770');
	assert.throws(() => assertLoopback('https://example.com'), /loopback/);
	assert.throws(() => llmLocalizator({ project: 'p', locales: ['de'], baseUrl: 'http://10.0.0.5:8770' }), /loopback/);
});

test('flatten makes dotted keys and skips non-strings', () => {
	assert.deepEqual(flatten({ a: { b: 'x', c: 1 }, d: 'y' }), { 'a.b': 'x', d: 'y' });
});

test('parseRoute reads locale and namespace and refuses traversal', () => {
	const r = '/__llm-localizator/bundle';
	assert.deepEqual(parseRoute(r, `${r}/de/common?x=1`), { locale: 'de', namespace: 'common' });
	assert.deepEqual(parseRoute(r, `${r}/de`), { locale: 'de', namespace: '' });
	assert.deepEqual(parseRoute(r, `${r}/de/common.json`), { locale: 'de', namespace: 'common' });
	assert.equal(parseRoute(r, `${r}/../etc`), null);
	assert.equal(parseRoute(r, '/other/de'), null);
});

test('bundleUrl sets query parameters', () => {
	const u = new URL(bundleUrl(new URL('http://127.0.0.1:8770'), 'demo', 'de', ''));
	assert.equal(u.pathname, '/api/bundle');
	assert.equal(u.searchParams.get('project'), 'demo');
	assert.equal(u.searchParams.has('namespace'), false);
});

test('apply is serve-only', () => {
	assert.equal(llmLocalizator({ project: 'p', locales: ['de'] }).apply, 'serve');
});

test('the middleware forwards the bundle for one namespace', async () => {
	const seen = [];
	const fake = http.createServer((req, res) => {
		seen.push(req.url);
		res.setHeader('Content-Type', 'application/json');
		res.end(JSON.stringify({ ok: true, etag: 'e1', messages: { common: { save: 'Speichern' } } }));
	});
	await new Promise((r) => fake.listen(0, '127.0.0.1', r));
	const port = fake.address().port;
	try {
		let mw;
		const server = {
			middlewares: { use: (fn) => { mw = fn; } },
			ws: { send() {} },
			watcher: { add() {}, on() {} },
			httpServer: null,
			config: { root: '.', logger: { info() {}, warn() {} } },
		};
		llmLocalizator({ project: 'demo', locales: ['de'], baseUrl: `http://127.0.0.1:${port}`, pollMs: 0 })
			.configureServer(server);
		const out = await new Promise((resolve) => {
			const res = { statusCode: 0, headers: {}, setHeader(k, v) { this.headers[k] = v; }, end(b) { resolve({ status: this.statusCode, body: b }); } };
			mw({ method: 'GET', url: '/__llm-localizator/bundle/de/common' }, res, () => resolve({ status: 'next' }));
		});
		assert.equal(out.status, 200);
		assert.deepEqual(JSON.parse(out.body), { save: 'Speichern' });
		assert.match(seen[0], /project=demo&locale=de&namespace=common/);

		const passed = await new Promise((resolve) => mw({ method: 'GET', url: '/src/main.ts' }, {}, () => resolve(true)));
		assert.equal(passed, true);
	} finally {
		fake.close();
	}
});
