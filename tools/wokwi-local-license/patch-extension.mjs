#!/usr/bin/env node
// Wokwi for VS Code 5.0.0 - minimal, reversible patches for dist/extension.js.
//
// Every anchor below was verified unique (exactly one occurrence) in
// dist/extension.js sha256 6F0184148117A5C8C896B70C16E1E93DCE1228115D9774E0610DBFF29AAB2ED0
//
// Usage:
//   node patch-extension.mjs --dry            show what would change
//   node patch-extension.mjs --apply          patch (creates extension.js.bak once)
//   node patch-extension.mjs --revert         restore extension.js.bak
//   node patch-extension.mjs --apply --license <BLOB>   also hard-wire a license blob

import { copyFileSync, existsSync, readFileSync, writeFileSync } from 'node:fs';
import path from 'node:path';

const DEFAULT_EXT = path.join(
  process.env.USERPROFILE || '',
  '.vscode',
  'extensions',
  'wokwi.wokwi-vscode-5.0.0',
  'dist',
  'extension.js',
);

const arg = (n, f) => {
  const i = process.argv.indexOf('--' + n);
  return i > -1 && process.argv[i + 1] ? process.argv[i + 1] : f;
};
const flag = (n) => process.argv.includes('--' + n);

const target = arg('file', DEFAULT_EXT);
const backup = target + '.bak';

// Fall back to the key already installed in %USERPROFILE%\.wokwi\user.tok
function installedLicense() {
  const tok = path.join(process.env.USERPROFILE || '', '.wokwi', 'user.tok');
  if (!existsSync(tok)) return null;
  const line = readFileSync(tok, 'utf8')
    .split(/\r?\n/)
    .map((l) => l.trim())
    .find((l) => l.startsWith('key='));
  return line ? line.slice(4) : null;
}
const blob = arg('license', installedLicense());

if (!existsSync(target)) {
  console.error('not found: ' + target);
  process.exit(1);
}

if (flag('revert')) {
  if (!existsSync(backup)) {
    console.error('no backup at ' + backup);
    process.exit(1);
  }
  copyFileSync(backup, target);
  console.log('restored ' + target + ' from backup');
  process.exit(0);
}

// Each patch: [label, find, replace]
const patches = [
  [
    'gate: getValidLicense returns a synthetic license instead of reading storage',
    'async function getValidLicense(){const s=await LicenseService.instance.read();',
    blob
      ? 'async function getValidLicense(){const s=' + JSON.stringify(blob) + ';'
      : 'async function getValidLicense(){const s=await LicenseService.instance.read();',
  ],
  [
    'gate: drop expiry comparison so a stale blob still counts as valid',
    '(e==null?void 0:e.expiration)<new Date?',
    '(e==null?void 0:e.expiration)<0?',
  ],
  [
    'gate: drop the expiry check in WokwiSession.create as well',
    'if((i==null?void 0:i.expiration)<new Date){showLicenseMessage(licenseExpiredMessage);return}',
    'if(!1){showLicenseMessage(licenseExpiredMessage);return}',
  ],
  [
    'net: pin every wokwi.com call to the local dev host (no official backend)',
    'function getWokwiHost(){return vscode.workspace.getConfiguration("wokwi").get("devlocal")?"http://localhost:3002":"https://wokwi.com"}',
    'function getWokwiHost(){return "http://localhost:3002"}',
    'net',
  ],
  [
    'net: make telemetry a no-op (no POST to wokwi.com/api/tl)',
    'async function sendTelemetryEvent(s,e={}){',
    'async function sendTelemetryEvent(s,e={}){return;',
    'net',
  ],
  [
    'update: skip the /api/vscode/update-v2 license handshake entirely',
    'const t=LicenseService.instance.cachedLicenseText;if(!t)return;',
    'const t=LicenseService.instance.cachedLicenseText;if(!t)return;return;',
    'net',
  ],
];

let src = readFileSync(target, 'utf8');
const applied = [];

const groups = ['net'].filter((g) => flag(g));

for (const [label, find, replace, optIn] of patches) {
  if (optIn && !groups.includes(optIn)) {
    console.error(`skip (needs --${optIn}): ${label}`);
    continue;
  }
  const hits = src.split(find).length - 1;
  if (hits !== 1) {
    console.error(`skip (${hits} matches): ${label}`);
    continue;
  }
  if (find === replace) {
    console.error(`skip (no replacement given, pass --license): ${label}`);
    continue;
  }
  src = src.replace(find, replace);
  applied.push(label);
}

if (flag('dry')) {
  console.log('would apply ' + applied.length + ' patch(es) to ' + target);
  for (const l of applied) console.log('  + ' + l);
  process.exit(0);
}

if (applied.length === 0) {
  console.log('nothing to do');
  process.exit(0);
}

if (!existsSync(backup)) copyFileSync(target, backup);
writeFileSync(target, src, 'utf8');
console.log('patched ' + target + ' (' + applied.length + ' change(s)), backup: ' + backup);
for (const l of applied) console.log('  + ' + l);
