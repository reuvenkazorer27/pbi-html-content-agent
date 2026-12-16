// Builds dist/three-lite.js (trimmed three.js as the global TS3) and dist/runtime.js.
import { build } from 'esbuild';
import { statSync, readFileSync } from 'node:fs';
// three.js is MIT: its licence travels with the bundle
const lic = readFileSync('node_modules/three/LICENSE', 'utf8').trim();
const ver = JSON.parse(readFileSync('node_modules/three/package.json', 'utf8')).version;
const common = { bundle: true, minify: true, format: 'iife', target: 'es2020', legalComments: 'none', charset: 'utf8' };
await build({ ...common, entryPoints: ['src/three-entry.js'], globalName: 'TS3', outfile: 'dist/three-lite.js',
  banner: { js: '/*! three.js r' + ver + ' (trimmed) https://github.com/mrdoob/three.js\n' + lic.replace(/\*\//g, '* /') + '\n*/' } });
await build({ ...common, entryPoints: ['src/runtime.js'], outfile: 'dist/runtime.js' });
for (const f of ['dist/three-lite.js', 'dist/runtime.js']) console.log(f, (statSync(f).size / 1024).toFixed(1), 'KB');
