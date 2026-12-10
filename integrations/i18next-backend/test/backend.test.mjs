import { test } from 'node:test';
import assert from 'node:assert/strict';
import LlmBackend, { fillPath } from '../dist/index.js';

function fakeFetch(status, body, seen) {
	return async (url) => {
		seen.push(url);
		return { ok: status < 400, status, json: async () => body };
	};
}

function read(backend, lng, ns) {
	return new Promise((resolve) => backend.read(lng, ns, (err, data) => resolve({ err, data })));
}

test('production path reads the static file', () => {
	const b = new LlmBackend(null, {});
	assert.equal(b.urlFor('de', 'common'), '/locales/de/common.json');
});

test('dev path uses the dev-server route; the single-file namespace becomes empty', () => {
	const b = new LlmBackend(null, { dev: true });
	assert.equal(b.urlFor('de', 'common'), '/__llm-localizator/bundle/de/common');
	assert.equal(b.urlFor('de', 'translation'), '/__llm-localizator/bundle/de');
});

test('fillPath encodes values', () => {
	assert.equal(fillPath('/x/{{lng}}/{{ns}}', 'pt-BR', 'a b'), '/x/pt-BR/a%20b');
});

test('read returns the JSON body', async () => {
	const seen = [];
	const b = new LlmBackend(null, { dev: true, fetch: fakeFetch(200, { save: 'Speichern' }, seen) });
	const { err, data } = await read(b, 'de', 'common');
	assert.equal(err, null);
	assert.deepEqual(data, { save: 'Speichern' });
	assert.deepEqual(seen, ['/__llm-localizator/bundle/de/common']);
});

test('404 is an error without retry, 502 asks i18next to retry', async () => {
	const b404 = new LlmBackend(null, { fetch: fakeFetch(404, {}, []) });
	const r404 = await read(b404, 'de', 'x');
	assert.ok(r404.err instanceof Error);
	assert.equal(r404.data, false);
	const b502 = new LlmBackend(null, { fetch: fakeFetch(502, {}, []) });
	assert.equal((await read(b502, 'de', 'x')).data, true);
});
