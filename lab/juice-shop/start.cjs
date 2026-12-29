'use strict';
const fs = require('node:fs');
const crypto = require('node:crypto');
const { createRequire } = require('node:module');
const { spawn } = require('node:child_process');
const yaml = createRequire('/juice-shop/package.json')('js-yaml');

try {
  for (const name of ['data', 'ftp', '.well-known', 'frontend/dist/frontend']) {
    fs.cpSync(`/opt/authlab-seed/${name}`, `/juice-shop/${name}`, { recursive: true });
  }
  const filename = '/juice-shop/data/static/users.yml';
  const users = yaml.load(fs.readFileSync(filename, 'utf8'), { schema: yaml.JSON_SCHEMA });
  if (!Array.isArray(users) || !users.length) throw new Error('Missing synthetic users');
  for (const [index, user] of users.entries()) {
    user.email = `synthetic-${index}@example.invalid`;
    user.customDomain = true;
    user.username = `synthetic-${index}`;
    user.password = crypto.randomBytes(48).toString('base64url');
    if (user.securityQuestion) user.securityQuestion.answer = crypto.randomBytes(32).toString('hex');
    delete user.totpSecret;
    for (const item of [...(user.address || []), ...(user.card || [])]) item.fullName = 'Synthetic Lab';
  }
  fs.writeFileSync(filename, yaml.dump(users, { schema: yaml.JSON_SCHEMA }), { mode: 0o600 });
  fs.chmodSync(filename, 0o600);
  const jwtKeys = crypto.generateKeyPairSync('rsa', {
    modulusLength: 3072,
    publicKeyEncoding: { type: 'spki', format: 'pem' },
    privateKeyEncoding: { type: 'pkcs8', format: 'pem' }
  });
  fs.writeFileSync('/tmp/authlab-jwt-private.pem', jwtKeys.privateKey, { mode: 0o600 });
  fs.writeFileSync('/tmp/authlab-ctf.key', crypto.randomBytes(32).toString('hex'), { mode: 0o600 });
  fs.writeFileSync('/juice-shop/encryptionkeys/jwt.pub', jwtKeys.publicKey, { mode: 0o644 });
  process.env.NODE_CONFIG = JSON.stringify({
    application: { domain: 'example.invalid', localBackupEnabled: false, showGitHubLinks: false,
      googleOauth: { clientId: '', authorizedRedirects: [] },
      promotion: { video: '', subtitles: '' } },
    challenges: { safetyMode: 'enabled', codingChallengesEnabled: 'never',
      xssBonusPayload: '<p>Synthetic isolated laboratory</p>' },
    hackingInstructor: { isEnabled: false }
  });
  const child = spawn('/nodejs/bin/node', ['/juice-shop/build/app.js'], { stdio: 'inherit' });
  for (const signal of ['SIGTERM', 'SIGINT']) process.on(signal, () => child.kill(signal));
  child.on('exit', (code) => process.exit(code === null ? 1 : code));
  child.on('error', () => { console.error('Lab process failed'); process.exit(1); });
} catch {
  console.error('Lab initialization failed; no credentials were printed.');
  process.exit(1);
}
