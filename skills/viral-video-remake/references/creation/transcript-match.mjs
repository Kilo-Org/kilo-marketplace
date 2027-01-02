// Text matching shared by the plan and delivery transcript gates.
//
//   import { normalizePlanText, normalizeTranscriptText, countOccurrences, transcriptTokens, missingTokens }
//     from './transcript-match.mjs';
//
// Why this exists. Both gates compare the same plan wording with a transcript, but one asks
// whether every reference passage reached the plan and the other asks whether every plan passage
// reached the delivered audio. Keeping the normalization here means a punctuation or marker fix
// cannot make the two gates disagree about what a word is.

// Plan turns carry anchor notation and escapes the transcript cannot. `normalizePlanText` removes
// that notation through the wording owner; `normalizeTranscriptText` reads ASR text, which never
// has plan notation. Keeping the two paths separate means a literal `\@acme` in a turn keeps its
// word instead of being mistaken for an anchor.
import { plainWording } from './plan-text.mjs';

export function normalizeTranscriptText(value) {
  return String(value)
    .normalize('NFKC')
    // ASR often drops the apostrophe in a contraction; "Don't" and "Dont" are the same word.
    .replace(/['’]/g, '')
    .toLowerCase()
    .replace(/[\p{P}\p{S}]+/gu, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

export function normalizePlanText(value) {
  return normalizeTranscriptText(plainWording(value));
}

// Count non-overlapping occurrences. Latin/Russian phrases are matched with a space on both sides
// and advance by one so adjacent occurrences can share that separator; CJK has no separator and
// must not share characters.
export function countOccurrences(haystack, needle, advance = needle.length) {
  if (needle === '') return 0;
  let count = 0;
  let at = 0;
  while ((at = haystack.indexOf(needle, at)) !== -1) {
    count += 1;
    at += advance;
  }
  return count;
}

// A token is a word in a spaced script, or one Han/Hiragana/Katakana/Hangul character. The
// normalization above has already removed punctuation, so this split is stable across ASR
// punctuation and plan notation.
const TOKEN = /[\p{Script=Han}\p{Script=Hiragana}\p{Script=Katakana}\p{Script=Hangul}]|[\p{L}\p{N}]+/gu;

export function transcriptTokens(value) {
  return normalizeTranscriptText(value).match(TOKEN) ?? [];
}

// Return the expected tokens that do not occur in order in `heard`. Extra heard words are allowed:
// a performance may add a breath or a filler, but it may not omit a plan word. Repeats are counted
// by advancing the cursor after each match.
export function missingTokens(expected, heard) {
  let cursor = 0;
  const missing = [];
  for (const token of expected) {
    const at = heard.indexOf(token, cursor);
    if (at === -1) {
      missing.push(token);
    } else {
      cursor = at + 1;
    }
  }
  return missing;
}
