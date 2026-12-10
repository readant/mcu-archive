#!/usr/bin/env node
// Clean every local trace of the Wokwi license work from this machine:
//   1. restore dist/extension.js from .bak if a patch backup exists
//   2. delete %USERPROFILE%\.wokwi (user.tok / bundle.wpk)
//   3. delete <extension>\dist\.cache (offline engine bundle)
//   4. delete the encrypted "wokwiLicense" secret row from VS Code's global state
//
// Step 4 requires VS Code to be closed: while it runs, the editor keeps the
// secret in memory and can write it back on exit. Pass --force to override.
//
// Usage: node purge-local.mjs [--dry] [--force]

import { copyFileSync, existsSync, readdirSync, renameSync, rmSync } from 'node:fs';
import { homedir } from 'node:os';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { DatabaseSync } from 'node:sqlite';

const dry = process.argv.includes('--dry');
const force = process.argv.includes('--force');
const EXT = path.join(homedir(), '.vscode', 'extensions', 'wokwi.wokwi-vscode-5.0.0');
const log = (...a) => console.log(...a);

// --- 1. extension.js backup -------------------------------------------------
const extFile = path.join(EXT, 'dist', 'extension.js');
const bak = extFile + '.bak';
if (existsSync(bak)) {
  if (!dry) {
    copyFileSync(bak, extFile);
    renameSync(bak, bak + '.purged');
  }
  log('[1] restore extension.js from .bak (backup kept as .bak.purged)');
} else {
  log('[1] no extension.js.bak');
}

// --- 2/3. data directories --------------------------------------------------
for (const dir of [path.join(homedir(), '.wokwi'), path.join(EXT, '.cache')]) {
  if (existsSync(dir)) {
    if (!dry) rmSync(dir, { recursive: true, force: true });
    log('[2] ' + (dry ? 'would remove ' : 'removed ') + dir);
  } else {
    log('[2] absent  ' + dir);
  }
}

// --- 4. VS Code secret ------------------------------------------------------
function codeRunning() {
  try {
    const out = execFileSync('tasklist', ['/FI', 'IMAGENAME eq Code.exe', '/NH'], {
      encoding: 'utf8',
      windowsHide: true,
    });
    return /Code\.exe/i.test(out);
  } catch {
    return false;
  }
}

const dbs = [];
for (const app of ['Code', 'Code - Insiders', 'VSCodium']) {
  const user = path.join(process.env.APPDATA || '', app, 'User');
  if (!existsSync(user)) continue;
  dbs.push(path.join(user, 'globalStorage', 'state.vscdb'));
  const profiles = path.join(user, 'profiles');
  if (existsSync(profiles)) {
    for (const p of readdirSync(profiles, { withFileTypes: true })) {
      if (p.isDirectory()) dbs.push(path.join(profiles, p.name, 'globalStorage', 'state.vscdb'));
    }
  }
}
// state.vscdb.backup is the fallback copy VS Code restores from when the main
// database fails to open, so it has to be scrubbed too.
for (const db of [...dbs]) {
  if (existsSync(db + '.backup')) dbs.push(db + '.backup');
}

if (codeRunning() && !force && !dry) {
  log('[4] VS Code is running - close it completely, then run again (or pass --force)');
  process.exit(2);
}

let dirty = 0;
for (const db of dbs.filter((d) => existsSync(d))) {
  let conn;
  try {
    conn = new DatabaseSync(db);
  } catch (err) {
    log('[4] LOCKED  ' + db + ' (' + (err.code || err.message) + ')');
    continue;
  }
  try {
    const rows = conn.prepare("SELECT key FROM ItemTable WHERE key LIKE 'secret://%wokwi%'").all();
    if (rows.length === 0) {
      if (!dry) conn.exec('VACUUM'); // drop free-page residue from earlier deletes
      continue;
    }
    dirty += rows.length;
    for (const r of rows) log('[4] found   ' + r.key);
    if (!dry) {
      const res = conn.prepare("DELETE FROM ItemTable WHERE key LIKE 'secret://%wokwi%'").run();
      // SQLite keeps deleted bytes in free pages until the file is rebuilt.
      conn.exec('VACUUM');
      log('[4] deleted ' + res.changes + ' row(s) and vacuumed ' + db);
    }
  } finally {
    conn.close();
  }
}
if (dirty === 0) log('[4] no wokwi secret rows found');

log(dry ? 'dry run complete' : 'purge complete');
