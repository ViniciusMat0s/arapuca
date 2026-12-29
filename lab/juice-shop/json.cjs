'use strict';
// B2B data is JSON, never JavaScript or a sandboxed program.
const { checked } = require('./authlab-store.cjs');
exports.eval = text => {
  if (typeof text !== 'string' || Buffer.byteLength(text) > 65536) throw new Error('Invalid JSON data');
  return checked(JSON.parse(text));
};
