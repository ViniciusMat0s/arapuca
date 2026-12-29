'use strict';
// Real Mongo-style in-memory storage, replacing unmaintained MarsDB.
const Datastore = require('@seald-io/nedb');
const operators = new Set([
  '$eq', '$ne', '$in', '$nin', '$gt', '$gte', '$lt', '$lte', '$exists',
  '$and', '$or', '$not', '$set', '$unset', '$inc', '$addToSet', '$push', '$pull'
]);

function checked(value, depth = 0, omitMissing = false) {
  if (depth > 24) throw new Error('Invalid document depth');
  if (typeof value === 'number' && !Number.isFinite(value)) throw new Error('Invalid JSON number');
  if (value === null || ['string', 'number', 'boolean'].includes(typeof value)) return value;
  if (Array.isArray(value)) return value.map(item =>
    item === undefined && omitMissing ? null : checked(item, depth + 1, omitMissing));
  if (typeof value !== 'object' || Object.getPrototypeOf(value) !== Object.prototype) {
    throw new Error('Only JSON documents are accepted');
  }
  const copy = {};
  for (const [key, item] of Object.entries(value)) {
    if (key.split('.').some(part => ['__proto__', 'prototype', 'constructor'].includes(part)) ||
        (key.startsWith('$') && !operators.has(key))) throw new Error('Unsupported query operator');
    if (item === undefined && omitMissing) continue;
    copy[key] = checked(item, depth + 1, omitMissing);
  }
  return copy;
}

class Collection {
  #db = new Datastore({ inMemoryOnly: true });
  insert(document) { return this.#db.insertAsync(checked(document, 0, true)); }
  find(query = {}) { return this.#db.findAsync(checked(query)); }
  findOne(query = {}) { return this.#db.findOneAsync(checked(query)); }
  count(query = {}) { return this.#db.countAsync(checked(query)); }
  update(query, update) { return this.#db.updateAsync(checked(query), checked(update)); }
  remove(query) { return this.#db.removeAsync(checked(query), { multi: true }); }
}

module.exports = { Collection, checked };
