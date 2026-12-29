'use strict';
// Express-compatible view rendering using maintained Handlebars, no hbs dependency.
const fs = require('node:fs/promises');
const handlebars = require('handlebars').create();

module.exports = async (filename, context, callback) => {
  try {
    const root = '/juice-shop/views/';
    const resolved = await fs.realpath(filename);
    if (!resolved.startsWith(root) || !resolved.endsWith('.hbs')) throw new Error('Invalid view');
    const template = await fs.readFile(resolved, 'utf8');
    if (template.length > 262144) throw new Error('View too large');
    const render = handlebars.compile(template);
    callback(null, render(context, {
      allowProtoMethodsByDefault: false, allowProtoPropertiesByDefault: false
    }));
  } catch {
    callback(new Error('View unavailable'));
  }
};
