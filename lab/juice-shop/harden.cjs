'use strict';
// Apply only explicit, checked edits to the exact pinned upstream compiled build.
const fs = require('node:fs');
const path = require('node:path');
const root = '/juice-shop/build';

function edit(relative, before, after, expected = 1) {
  const filename = path.join(root, relative);
  const original = fs.readFileSync(filename, 'utf8');
  const count = original.split(before).length - 1;
  if (count !== expected) throw new Error(`Unexpected upstream shape: ${relative}`);
  fs.writeFileSync(filename, original.split(before).join(after));
}

edit('lib/insecurity.js',
  'const express_jwt_1 = __importDefault(require("express-jwt"));',
  'const express_jwt_1 = { default: options => require("express-jwt").expressjwt({ ...options, algorithms: ["RS256"], requestProperty: "user" }) };');
const insecurity = path.join(root, 'lib/insecurity.js');
let text = fs.readFileSync(insecurity, 'utf8');
const keyLines = text.split('\n').filter(line => line.startsWith('const privateKey = '));
if (keyLines.length !== 1) throw new Error('Unexpected upstream JWT key definition');
text = text.replace(keyLines[0], 'const privateKey = node_fs_1.default.readFileSync("/tmp/authlab-jwt-private.pem", "utf8");');
fs.writeFileSync(insecurity, text);
edit('lib/insecurity.js',
  "const denyAll = () => (0, express_jwt_1.default)({ secret: '' + Math.random() });",
  'const denyAll = () => (_req, res) => res.status(403).json({ error: "Denied" });');
edit('lib/insecurity.js',
  'const verify = (token) => token ? jws_1.default.verify(token, exports.publicKey) : false;',
  'const verify = token => { try { return Boolean(jsonwebtoken_1.default.verify(token, exports.publicKey, { algorithms: ["RS256"] })); } catch { return false; } };');
edit('lib/insecurity.js',
  'jsonwebtoken_1.default.verify(token, exports.publicKey, (err, decoded) => {',
  'jsonwebtoken_1.default.verify(token, exports.publicKey, { algorithms: ["RS256"] }, (err, decoded) => {');

const database = path.join(root, 'data/mongodb.js');
fs.writeFileSync(database, `"use strict";
const { Collection } = require("../authlab-store.cjs");
exports.reviewsCollection = new Collection();
exports.ordersCollection = new Collection();
`);
edit('routes/chat.js', "db.reviewsCollection.find({ $where: 'this.product == ' + productId })",
  'db.reviewsCollection.find({ product: Number(productId) })');
edit('routes/showProductReviews.js', "db.reviewsCollection.find({ $where: 'this.product == ' + id })",
  'db.reviewsCollection.find({ product: Number(id) })');
edit('routes/trackOrder.js', 'db.ordersCollection.find({ $where: `this.orderId === \'${id}\'` })',
  'db.ordersCollection.find({ orderId: String(id) })');
edit('routes/b2bOrder.js', 'const notevil_1 = require("notevil");',
  'const notevil_1 = require("../authlab-json.cjs");');
edit('routes/profileImageFileUpload.js', 'await file_type_1.default.fromBuffer(buffer)',
  'await import("file-type").then(module => module.fileTypeFromBuffer(buffer))');
edit('routes/profileImageFileUpload.js', 'const file_type_1 = __importDefault(require("file-type"));',
  '// file-type is loaded using its maintained async ESM API.');
edit('server.js', "app.set('view engine', 'hbs');",
  'app.engine("hbs", require("./authlab-views.cjs"));\napp.set("view engine", "hbs");');
edit('server.js', "testApp.set('view engine', 'hbs');",
  'testApp.engine("hbs", require("./authlab-views.cjs"));\ntestApp.set("view engine", "hbs");');

console.log('Applied checked dependency compatibility and safety updates.');
