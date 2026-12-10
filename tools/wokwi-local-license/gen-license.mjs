#!/usr/bin/env node
// Wokwi for VS Code 5.0.0 - synthetic (local) license generator.
//
// Scheme recovered from dist/extension.js (sha256 6F018414...AAB2ED0):
//   blob  -> replace "_P" with "+", "_S" with "/", strip "=", base64 decode
//   data  -> bytes before the first NUL, a URL-encoded query string:
//            u=<userId> n=<name> e=<email> x=<8 digit date> p=<plan>
//            f=<hex feature bitmask> h=<8 digit expiry YYYYMMDD>
//   sig   -> bytes after the NUL (RSA-2048 PKCS#1 v1.5 / SHA-256, see note)
//
// The extension itself never verifies "sig": parseLicense() only needs the
// query fields. Feature bits: 0 DiagramEditor, 1 Pro, 2 Offline, 3 Classroom.
//
// NOTE: wokwi.com/vscode/wcode and the offline bundle DO verify sig with
// public key MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEA2/hZg2Aijgy... (SPKI).
// A synthetic signature therefore unlocks local gates only.
//
// Usage:
//   node gen-license.mjs                         print blob
//   node gen-license.mjs --install               write %USERPROFILE%\.wokwi\user.tok
//   node gen-license.mjs --years 30 --plan pro --features f --out C:\tmp\lic.txt

import { mkdirSync, writeFileSync } from 'node:fs';
import { homedir } from 'node:os';
import path from 'node:path';

function arg(name, fallback) {
  const i = process.argv.indexOf('--' + name);
  return i > -1 && process.argv[i + 1] ? process.argv[i + 1] : fallback;
}
function flag(name) {
  return process.argv.includes('--' + name);
}

const name = arg('name', 'Local User');
const email = arg('email', 'local@localhost');
const userId = arg('userid', 'local-local-local');
const plan = arg('plan', 'pro');
const features = arg('features', 'f'); // 0xf = DiagramEditor|Pro|Offline|Classroom
const years = Number(arg('years', '25'));
const sigBytes = Number(arg('sig', '0')); // 0 keeps the blob paste-friendly

const expiry = new Date();
expiry.setFullYear(expiry.getFullYear() + years);
const stamp = `${expiry.getFullYear()}${String(expiry.getMonth() + 1).padStart(2, '0')}${String(
  expiry.getDate(),
).padStart(2, '0')}`;

const fields = new URLSearchParams({
  u: userId,
  n: name,
  e: email,
  x: stamp,
  p: plan,
  f: features,
  h: stamp,
});

const data = Buffer.from(fields.toString(), 'utf8');
const sig = Buffer.alloc(sigBytes); // placeholder signature, ignored by the extension
const blob = Buffer.concat([data, Buffer.from([0]), sig])
  .toString('base64')
  .replace(/\+/g, '_P')
  .replace(/\//g, '_S')
  .replace(/=+$/, '');

const exportText = `# Wokwi License
# User: ${name}
# Email: ${email}

key=${blob}
ts=${Date.now()}
`;

if (flag('install')) {
  const dir = path.join(homedir(), '.wokwi');
  mkdirSync(dir, { recursive: true });
  const target = path.join(dir, 'user.tok');
  writeFileSync(target, exportText, 'utf8');
  console.error('wrote ' + target);
  console.error('license expiry ' + stamp + ' features 0x' + features);
}

const out = arg('out', null);
if (out) {
  writeFileSync(out, exportText, 'utf8');
  console.error('wrote ' + out);
}

console.log(blob);
