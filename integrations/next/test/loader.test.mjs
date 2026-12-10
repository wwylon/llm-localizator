import { test } from 'node:test';
import assert from 'node:assert/strict';
import { loadMessages, toNextIntl, mergeDeep, assertLoopback } from '../dist/index.js';

const fallback = { greeting: 'Hello', nav: { home: 'Home', new: 'New' } };

function fakeFetch(status, body, seen = []) {
	return async (url) => {
		seen.push(url);
		return { ok: status < 400, status, json: async () => body };
	};
}

test('production returns the static messages without calling the server', async () => {
	const seen = [];
	const out = await loadMessages('de', { project: 'p', dev: false, fallback: () => fallback, fetch: fakeFetch(200, {}, seen) });
	assert.deepEqual(out, fallback);
	assert.equal(seen.length, 0);
});

test('dev merges the server bundle over the static messages', async () => {
	const seen = [];
	const body = { messages: { '': { greeting: 'Hallo', nav: { home: 'Start' } } } };
	const out = await loadMessages('de', { project: 'demo', dev: true, fallback: () => fallback, fetch: fakeFetch(200, body, seen) });
	assert.deepEqual(out, { greeting: 'Hallo', nav: { home: 'Start', new: 'New' } });
	assert.match(seen[0], /^http:\/\/127\.0\.0\.1:8770\/api\/bundle\?project=demo&locale=de$/);
});

test('server errors and network failures fall back', async () => {
	assert.deepEqual(await loadMessages('de', { project: 'p', dev: true, fallback: () => fallback, fetch: fakeFetch(500, {}) }), fallback);
	const broken = async () => { throw new Error('ECONNREFUSED'); };
	assert.deepEqual(await loadMessages('de', { project: 'p', dev: true, fallback: () => fallback, fetch: broken }), fallback);
});

test('namespaced bundles become next-intl namespaces', () => {
	assert.deepEqual(toNextIntl({ '': { a: '1' } }), { a: '1' });
	assert.deepEqual(toNextIntl({ common: { save: 'S' }, auth: { in: 'I' } }), { common: { save: 'S' }, auth: { in: 'I' } });
});

test('mergeDeep keeps keys only the base has', () => {
	assert.deepEqual(mergeDeep({ a: { b: 1, c: 2 } }, { a: { b: 3 } }), { a: { b: 3, c: 2 } });
});

test('only loopback addresses', async () => {
	assert.throws(() => assertLoopback('http://192.168.1.5:8770'), /loopback/);
	await assert.rejects(loadMessages('de', { project: 'p', dev: true, baseUrl: 'https://example.com', fallback: () => ({}) }), /loopback/);
});
