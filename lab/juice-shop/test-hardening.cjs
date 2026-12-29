'use strict';
const { test, before, after } = require('node:test');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const { createRequire } = require('node:module');
const { Collection, checked } = require('/juice-shop/build/authlab-store.cjs');
const json = require('/juice-shop/build/authlab-json.cjs');

before(() => {
  fs.mkdirSync('/juice-shop/encryptionkeys', { recursive: true });
  const keys = crypto.generateKeyPairSync('rsa', {
    modulusLength: 3072,
    publicKeyEncoding: { type: 'spki', format: 'pem' },
    privateKeyEncoding: { type: 'pkcs8', format: 'pem' }
  });
  fs.writeFileSync('/tmp/authlab-jwt-private.pem', keys.privateKey, { mode: 0o600 });
  fs.writeFileSync('/juice-shop/encryptionkeys/jwt.pub', keys.publicKey);
});
after(() => {
  fs.rmSync('/tmp/authlab-jwt-private.pem');
  fs.rmSync('/juice-shop/encryptionkeys/jwt.pub');
});

test('real document store persists, selects, updates and counts independent collections', async () => {
  const reviews = new Collection();
  const orders = new Collection();
  const record = await reviews.insert({ product: 1, likesCount: 0, optional: undefined });
  assert.equal(Object.hasOwn(record, 'optional'), false);
  assert.equal((await reviews.find({ product: 1 })).length, 1);
  await reviews.update({ _id: record._id }, { $inc: { likesCount: 1 } });
  assert.equal((await reviews.findOne({ _id: record._id })).likesCount, 1);
  assert.equal(await reviews.count(), 1);
  assert.equal(await orders.count(), 0);
  await reviews.remove({ _id: record._id });
  assert.equal(await reviews.count(), 0);
});

test('untrusted JSON cannot provide executable query operators or prototypes', () => {
  assert.throws(() => checked({ $where: 'unsupported' }));
  assert.throws(() => checked(JSON.parse('{"__proto__": {"value": 1}}')));
  assert.throws(() => checked({ 'constructor.prototype.value': 1 }));
  assert.throws(() => checked(() => true));
  assert.throws(() => checked(Infinity));
  assert.throws(() => checked({ optional: undefined }));
  assert.throws(() => json.eval('not valid JSON'));
  assert.throws(() => json.eval('['.repeat(65537)));
  assert.deepEqual(json.eval('[{"product":1,"quantity":2}]'), [{ product: 1, quantity: 2 }]);
});

test('updated JWT path uses fresh adequate keys and validates legitimate signed sessions', () => {
  const security = require('/juice-shop/build/lib/insecurity.js');
  const token = security.authorize({ data: { id: 1 } });
  assert.equal(security.verify(token), true);
  assert.equal(security.verify('invalid'), false);
  assert.equal(security.decode(token).data.id, 1);
});

test('safe view engine preserves rendering, escaping and rejects arbitrary files', async () => {
  const render = require('/juice-shop/build/authlab-views.cjs');
  const filename = '/juice-shop/views/authlab-hardening-test.hbs';
  fs.writeFileSync(filename, '<p>{{name}}</p>');
  try {
    const html = await new Promise((resolve, reject) => render(filename, { name: '<b>Example</b>' },
      (error, value) => error ? reject(error) : resolve(value)));
    assert.equal(html, '<p>&lt;b&gt;Example&lt;/b&gt;</p>');
    await assert.rejects(new Promise((resolve, reject) => render('/etc/passwd', {},
      (error, value) => error ? reject(error) : resolve(value))));
  } finally {
    fs.unlinkSync(filename);
  }
});

test('native SQLite uses the patched system library and executes real queries', async () => {
  const sqlite = require('/juice-shop/node_modules/sqlite3');
  const db = await new Promise((resolve, reject) => {
    const value = new sqlite.Database(':memory:', error => error ? reject(error) : resolve(value));
  });
  try {
    const row = await new Promise((resolve, reject) => db.get('SELECT sqlite_version() AS version',
      (error, value) => error ? reject(error) : resolve(value)));
    assert.equal(row.version, '3.54.1');
  } finally {
    await new Promise((resolve, reject) => db.close(error => error ? reject(error) : resolve()));
  }
});

test('maintained file-type API recognizes a synthetic PNG', async () => {
  const location = createRequire('/juice-shop/package.json').resolve('file-type');
  const { fileTypeFromBuffer } = await import(location);
  const data = Buffer.from('89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000b49444154789c636000020000050001a5f645400000000049454e44ae426082', 'hex');
  const kind = await fileTypeFromBuffer(data);
  assert.equal(kind.mime, 'image/png');
});
