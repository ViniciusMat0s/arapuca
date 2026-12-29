import { mkdir, readFile, readdir, realpath, writeFile } from 'node:fs/promises';
import console from 'node:console';
import path from 'node:path';
import process from 'node:process';

const root = await realpath(process.argv[2] ?? process.cwd());
const lock = JSON.parse(await readFile(path.join(root, 'package-lock.json'), 'utf8'));
const sections = [
  'Third-party frontend notices',
  'Generated from production dependencies in package-lock.json.',
  'These notices do not grant a license to AuthLab itself.',
];
let count = 0;
for (const [relative, metadata] of Object.entries(lock.packages).sort(([a], [b]) => a.localeCompare(b))) {
  if (!relative || metadata.dev) continue;
  const directory = await realpath(path.resolve(root, relative));
  if (!directory.startsWith(`${root}${path.sep}node_modules${path.sep}`)) {
    throw new Error('Dependency path escapes node_modules');
  }
  if (!metadata.license) throw new Error(`Missing license declaration: ${relative}`);
  const candidates = (await readdir(directory))
    .filter((name) => /^(licen[cs]e|copying|notice)([.-].*)?$/i.test(name))
    .sort();
  if (!candidates.length) throw new Error(`Missing license/notice file: ${relative}`);
  sections.push(`\n${relative} @ ${metadata.version}\nDeclared license: ${metadata.license}`);
  for (const filename of candidates) {
    const source = await realpath(path.join(directory, filename));
    if (!source.startsWith(`${directory}${path.sep}`)) throw new Error('Notice path escapes dependency');
    const text = await readFile(source, 'utf8');
    if (text.includes('\0') || text.length > 1_000_000) throw new Error('Unexpected notice content');
    sections.push(`--- ${filename} ---\n${text}`);
  }
  count += 1;
}
await mkdir(path.join(root, 'dist'), { recursive: true });
await writeFile(path.join(root, 'dist', 'THIRD_PARTY_NOTICES.txt'), `${sections.join('\n')}\n`);
console.log(`Preserved third-party notices for ${count} production dependencies.`);
