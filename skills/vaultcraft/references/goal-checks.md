# Goal checks without the scripts

Use this file when `<skill-dir>/scripts/check_vault.py` or `scripts/check_diagrams.mjs` is not there (the Claude directory
version ships instructions only) or the host cannot run Python or Node. The rules are the same as the scripts: the vault is
done only when every check below reports nothing. Work through the notes in batches, write the findings to
`.vaultcraft/goal-check.md` in the vault (one heading per check, one line per finding), fix them, and run the checks again
until every list is empty.

Skip these folders everywhere: `.obsidian`, `.vaultcraft`, `.trash`, `.git`, `_Templates`, `Templates` (any letter case). Navigation notes never count as orphans:
`00 - Start here`, `00 - Dashboard`, `README_plugins`, `01 - Course map`, `Tables` (any letter case). Files whose
name starts with a dot, such as `.vault-progress.md`, are build state, not notes.

## 1. Coverage

Every item under `## Named items` in each `.vaultcraft/extract/*.md` file needs a note whose file name or one of its
`aliases` matches the item (letter case and punctuation ignored). Report each missing item with the extract file it came from.

## 2. Links

- Read every `[[wikilink]]` and `![[embed]]` outside code spans and code blocks. Cut the part after `|`, `#` or `^`.
- A link resolves when a note has that path from the vault root (`[[A/Foo]]` or `[[A/Foo.md]]`), file name or alias, or when a file with that name (with or without extension, or that
  relative path) exists in the vault.
- **Broken links:** every link that does not resolve, listed once per note.
- **Orphan notes:** every note that no other note links to (links from a note to itself do not count), except the
  navigation notes above.

## 3. Concept notes

A concept note has the whole tag `concept` or a nested `concept/...` tag in its `tags` (`concepts` or `concept-drift` do not count; a YAML comment after `#` is not a tag). For each one:

- **Definition:** a `> [!definition]` callout must exist and its text (without the `>` markers) must be at most 200 characters.
- **Example:** a `> [!example]` callout or a heading (level 2 to 4) that contains the word "example".
- **Links:** it links to at least 2 other notes.
- **Lecture link back:** when its front matter has `source: [[Lecture name]]`, that lecture note must link to the concept.

## 4. Visuals

Every concept note and every lecture note (in a `Lectures` folder, or tagged `lecture`) needs at least one visual: a
` ```mermaid ` block or an embedded image (`![[file.png]]`, `.jpg`, `.jpeg`, `.gif`, `.svg`, `.webp`, or a Markdown image).

## 5. Diagrams

For every ` ```mermaid ` block (also inside callouts, where each line starts with `>`):

- The first keyword must be a type that Obsidian's bundled Mermaid 11.13 draws. These Pele-only types show a blank box in
  Obsidian and are not allowed: `swimlane-beta`, `agentflow-beta`, any `railroad...-beta`, `treeView-beta`, `cynefin-beta`,
  `wardley-beta`, `eventmodeling`, `usecase-beta`.
- No `themeVariables` in the block: Pele ignores them.
- The block must be valid Mermaid syntax: check it against the rules in `references/principles.md` (Principle on visuals)
  line by line. Where the host has a Mermaid renderer, render it; a block that does not render counts as a finding.

## 6. Sources

- **Source unlinked:** every lecture, lab or paper note (in a `Lectures` folder, tagged `lecture`, or named by an extract
  file's `note: [[...]]` line) needs a link from at least one note that is not a navigation note.
- **Extract without note:** every extract file with `## Named items` needs a `note: [[<source note>]]` line under its
  title, and that note must exist. Report each file without one, and each `<file> -> [[<note>]] (note missing)`.
- **Stale notes:** for each extract file with a `note: [[<source note>]]` line, every note that matches one of its
  `## Named items` (file name or alias) must link to that source note, for example through its `## Update from` section.
  Report `<note> -> <source note>`.

## Report

A vault with no notes is never done. Match note names after Unicode NFC normalisation, so `é` typed two ways is one name.

When every list is empty, write `Goal check: <n> notes - DONE` at the top of `.vaultcraft/goal-check.md` and give the user the
final report. Otherwise write `NOT DONE`, the count per check, and keep fixing.
