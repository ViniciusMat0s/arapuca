'use strict';
// Run privately in the real lab target. Never print credentials or session tokens.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const { createRequire } = require('node:module');
const load = createRequire('/juice-shop/package.json');
let phase = 'synthetic account checks';

(async () => {
  const users = load('js-yaml').load(fs.readFileSync('/juice-shop/data/static/users.yml', 'utf8'));
  assert(users.length > 1);
  assert(users.every(user => /^[A-Za-z0-9_-]{64}$/.test(user.password)));
  assert.equal(new Set(users.map(user => user.password)).size, users.length);
  assert.equal(fs.statSync('/juice-shop/data/static/users.yml').mode & 0o777, 0o600);
  const user = users.find(value => value.role === 'customer');
  assert(user && user.email.endsWith('@example.invalid'));
  const root = 'http://127.0.0.1:3000';
  phase = 'SQL login';
  const login = await fetch(root + '/rest/user/login', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email: user.email, password: user.password })
  });
  assert.equal(login.status, 200);
  const session = (await login.json()).authentication;
  assert(session.token);
  const jwt = load('jsonwebtoken');
  phase = 'JWT verification';
  const publicKey = fs.readFileSync('/juice-shop/encryptionkeys/jwt.pub', 'utf8');
  const claims = jwt.verify(session.token, publicKey, { algorithms: ['RS256'] });
  assert.equal(claims.data.email, user.email);
  phase = 'authenticated identity';
  const me = await fetch(root + '/rest/user/whoami', {
    headers: { Authorization: `Bearer ${session.token}`, Cookie: `token=${session.token}` }
  });
  assert.equal(me.status, 200);
  assert.equal((await me.json()).user.email, user.email);
  phase = 'review storage';
  const reviews = await fetch(root + '/rest/products/1/reviews');
  assert.equal(reviews.status, 200);
  assert(Array.isArray((await reviews.json()).data));
  phase = 'order storage';
  const history = await fetch(root + '/rest/order-history', {
    headers: { Authorization: `Bearer ${session.token}`, Cookie: `token=${session.token}` }
  });
  assert.equal(history.status, 200);
  phase = 'application fallback';
  const notFound = await fetch(root + '/authlab-resource-that-does-not-exist');
  assert([200, 404].includes(notFound.status));
  console.log('PASS real hardened Juice Shop: randomized accounts, native SQL login, RS256 session, identity, reviews and order storage');
})().catch(error => {
  console.error(`FAIL hardened Juice Shop functional check: ${phase} (${error.code || error.name})`);
  process.exitCode = 1;
});
