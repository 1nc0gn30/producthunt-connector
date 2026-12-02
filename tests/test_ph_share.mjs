import assert from 'node:assert/strict';
import test from 'node:test';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const PhShare = require('../public/ph_share.js');

test('parseAuditView accepts live/simulated, rejects junk', () => {
  assert.equal(PhShare.parseAuditView('?view=simulated'), 'simulated');
  assert.equal(PhShare.parseAuditView('?view=live'), 'live');
  assert.equal(PhShare.parseAuditView('?view=DELETE'), null);
  assert.equal(PhShare.parseAuditView('?view='), null);
  assert.equal(PhShare.parseAuditView('?foo=1'), null);
  assert.equal(PhShare.parseAuditView(''), null);
});

test('buildAuditLink emits minimal query strings', () => {
  assert.equal(PhShare.buildAuditLink('simulated'), '?view=simulated');
  assert.equal(PhShare.buildAuditLink('live'), '');
  assert.equal(PhShare.buildAuditLink('evil'), '');
  assert.equal(PhShare.buildAuditLink(undefined), '');
});

test('build/parse round-trip', () => {
  assert.equal(PhShare.parseAuditView(PhShare.buildAuditLink('simulated')), 'simulated');
  assert.equal(PhShare.parseAuditView(PhShare.buildAuditLink('live')), null);
});

test('VIEWS allowlist is exactly live + simulated', () => {
  assert.deepEqual(PhShare.VIEWS, ['live', 'simulated']);
});
