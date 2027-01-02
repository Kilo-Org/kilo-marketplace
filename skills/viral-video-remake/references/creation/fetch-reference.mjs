#!/usr/bin/env node
// fetch-reference — fetch one reference video with yt-dlp without putting its link in a shell.
//
//   node <skill-dir>/references/creation/fetch-reference.mjs --url-file <file> --out <base> [--direct]
//   node <skill-dir>/references/creation/fetch-reference.mjs --url <http(s)-link> --out <base> [--direct]
//
// Why this exists. A reference link is user input. A shell command that substitutes it into double
// quotes lets `$(...)` and backticks run before yt-dlp sees the link. The URL file keeps the link out
// of the command line; this helper validates it and passes it as one argv element. It also keeps
// the extractor-site and direct-link format choices in one place, and uses explicit merge/remux
// flags instead of the `-t` preset alias.
//
// It checks: its arguments, that the link is one http(s) URL without whitespace, that yt-dlp finished
// with status 0, and that a file appeared under <base>.*. It does not check whether that file is the
// material the plan wants, whether a playlist-only link is acceptable, or whether the site needs a
// sign-in; the caller records those failures. `--no-playlist` keeps a URL that also names a playlist
// to one video.
//
// Exit: 0 saved, 1 yt-dlp failed or saved nothing, 2 usage, validation or missing yt-dlp. It writes
// only <base>.<ext> and what yt-dlp writes in that directory.
//
// Reads: the URL file or --url value, and yt-dlp from PATH. It makes no network call itself; yt-dlp
// performs the fetch.

import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, readdirSync } from 'node:fs';
import { basename, dirname, join, resolve } from 'node:path';

const USAGE = 'usage: node <skill-dir>/references/creation/fetch-reference.mjs (--url-file <file> | --url <link>) --out <base> [--direct]';

function usage(message) {
  console.error(message);
  console.error(USAGE);
  process.exit(2);
}

function parse(argv) {
  let url;
  let urlFile;
  let out;
  let direct = false;
  for (let index = 0; index < argv.length; index += 1) {
    const arg = argv[index];
    const value = () => {
      const next = argv[index + 1];
      if (next === undefined || next.startsWith('--')) usage(`${arg} needs a value`);
      index += 1;
      return next;
    };
    if (arg === '--url') url = value();
    else if (arg === '--url-file') urlFile = value();
    else if (arg === '--out') out = value();
    else if (arg === '--direct') direct = true;
    else if (arg === '--help' || arg === '-h') {
      console.log(USAGE);
      process.exit(0);
    } else usage(`unknown option ${arg}`);
  }
  if ((url === undefined) === (urlFile === undefined)) usage('name exactly one of --url or --url-file');
  if (out === undefined) usage('--out is required');
  return { url, urlFile, out, direct };
}

function readUrl({ url, urlFile }) {
  let value = url;
  if (urlFile !== undefined) {
    const file = resolve(urlFile);
    if (!existsSync(file)) usage(`${urlFile}: URL file not found`);
    value = readFileSync(file, 'utf8').replace(/\r?\n$/u, '');
    if (value.includes('\n') || value.includes('\r')) usage(`${urlFile}: put exactly one link on one line`);
  }
  if (value === undefined || value === '' || /\s/u.test(value)) usage('the reference link must be one non-empty URL without whitespace');
  let parsed;
  try {
    parsed = new URL(value);
  } catch {
    usage('the reference link is not a URL');
  }
  if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') usage('the reference link must be http(s)');
  return value;
}

function ytDlpArgs(link, out, direct) {
  const template = `${resolve(out)}.%(ext)s`;
  mkdirSync(dirname(template), { recursive: true });
  const common = ['--no-playlist', '-o', template];
  if (direct) {
    // The generic extractor exposes one file; asking for separate video+audio fails on many links.
    return [...common, '-f', 'b[ext=mp4]/b', '--merge-output-format', 'mp4', '--remux-video', 'mp4', link];
  }
  return [...common, '-S', 'res:720,fps:60', '--merge-output-format', 'mp4', link];
}

const options = parse(process.argv.slice(2));
const link = readUrl(options);
const args = ytDlpArgs(link, options.out, options.direct);
const result = spawnSync('yt-dlp', args, { stdio: 'inherit' });
if (result.error) {
  if (result.error.code === 'ENOENT') usage('yt-dlp is not on PATH');
  console.error(`fetch-reference: yt-dlp could not start: ${result.error.message}`);
  process.exit(2);
}
if (result.status !== 0) {
  console.error(`fetch-reference: yt-dlp failed with status ${result.status}`);
  process.exit(1);
}
const base = resolve(options.out);
let saved = [];
try {
  saved = readdirSync(dirname(base))
    .filter((name) => name.startsWith(`${basename(base)}.`) && !name.endsWith('.part'))
    .map((name) => join(dirname(base), name));
} catch {
  // The missing directory is reported by the no-file result below.
}
if (saved.length === 0) {
  console.error(`fetch-reference: yt-dlp reported success but no file was saved under ${base}.*`);
  process.exit(1);
}
console.log(`fetch-reference: saved ${saved.join(', ')}`);
