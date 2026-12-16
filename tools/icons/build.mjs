import { readFileSync, writeFileSync, copyFileSync, existsSync } from 'node:fs';
import { resolve, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const out = resolve(here, '../../docs/bank/site');
const names = [...new Set(JSON.parse(readFileSync(resolve(here, 'used.json'), 'utf8')))].sort();
const symbols = names.map(n => {
  const p = resolve(here, 'node_modules/lucide-static/icons', n + '.svg');
  if (!existsSync(p)) throw new Error('icône Lucide introuvable: ' + n);
  const inner = readFileSync(p, 'utf8').replace(/<!--.*?-->/gs, '').replace(/<svg[^>]*>/, '').replace('</svg>', '').trim();
  return `<symbol id="${n}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${inner}</symbol>`;
});
writeFileSync(resolve(out, 'icons.svg'), `<svg xmlns="http://www.w3.org/2000/svg" style="display:none">\n${symbols.join('\n')}\n</svg>\n`);
copyFileSync(resolve(here, 'node_modules/lucide-static/LICENSE'), resolve(out, 'icons.LICENSE.txt'));
console.log(names.length + ' icônes → icons.svg');
