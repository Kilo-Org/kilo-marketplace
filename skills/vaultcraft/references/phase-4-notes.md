# vaultcraft: phase 4 (concept and work notes)

## Phase 3.5 - Reconcile with existing notes (INCREMENTAL, and any repeat source in BOOTSTRAP)

Vaults grow over a semester: new slides arrive after the first build. New material must update the notes that already exist, not sit beside them. Run this after extraction and before writing new notes:

1. **Name the source note.** Each extract file in `.vaultcraft/extract/` gets a line `note: [[<lecture, lab or paper note name>]]` directly under its `#` title (the extractor writes it when the prompt names the note; add it yourself otherwise, also to older extract files that lack it). The goal check uses it:

   ```markdown
   # L07 slides
   note: [[L07 - Regularisation]]
   ```

2. **Match every named item against the vault.** Compare it with existing file names, `aliases` and the `> [!definition]` callouts (read definitions, not whole notes). Synonyms and spelling variants are the same concept: add the new name to the old note's `aliases` instead of creating a second note. Only items with no match become new notes in Phase 4.
3. **Update each matched note.** Append one section per source, keyed by its heading so a re-run never duplicates it:

   ```markdown
   ## Update from [[L07 - Regularisation]]
   What the new source adds: extra detail, a new example, a different notation or a new use.
   ```

   If the new source contradicts the note, add `> [!warning] Conflict with [[<source note>]]` stating both versions and which one the newer source uses. Never delete or rewrite the old text, and keep every existing wikilink (Operations rule on rewrites).
4. **Link both ways.** The new source note links to every concept it covers; every matched old note now links back through its update section. Add new rows to `Tables.md` comparison tables and the new source to the MOC.
5. **Check the whole vault.** Run the goal check on the full vault, never only the new notes. `extract_without_note` lists extract files missing their `note:` line; `stale_note` lists old notes that still miss a link to a source that names them; `source_unlinked` lists source notes that only navigation notes link to.

## Phase 4 - Generate Concept Notes

**Token economy - model routing (enforces Principle 18):**

Phase 4 is mostly mechanical (template-filling) but has judgement-heavy edge cases. Apply 3-tier routing:

- **Haiku (`vaultcraft-writer`)** - bulk concept-note writing from briefs. Standard concepts with clear definitions, common formulas, well-known mechanisms.
- **Sonnet (`vaultcraft-drafter`)** - exemplar notes and hard concepts where the ELI5 analogy needs invention (cross-entropy, backprop, attention, LDA), or where deep extraction is ambiguous and you need to decide whether to split a topic into sub-notes.

Workflow:

1. Build the wikilink registry (below).
2. Assemble per-concept briefs: `{name, source_lecture, key_facts, formula_if_any, example_if_any, difficulty, related_concepts}`.
3. **Sort the inventory** into two queues: easy/templated (Haiku) vs hard/judgement (Sonnet). `difficulty: 1-3` and well-known concepts → Haiku; `difficulty: 4-5` and abstract/novel concepts → Sonnet.
4. **Bulk-process the Haiku queue** with `vaultcraft-writer` calls of at most 10 briefs each, up to 5 in parallel (the work loop in Principle 18).
5. **Send the Sonnet queue to `vaultcraft-drafter`** - these need reasoning, not templating. Its first note of each type is the exemplar for the Haiku writers.
6. Verify outputs pass the post-audit.

Keep your own budget for decisions: inventory deduplication, the depth-check, sorting the queues, writing briefs and judging the audit. Do NOT write template prose yourself (Haiku) or narrative notes (Sonnet).

**Build the wikilink registry FIRST (enforces Principle 20):**

Before writing any note, initialize an in-memory set of valid wikilink targets:

Create the scratch directory first if it does not exist: `mkdir -p "<vault>/.vaultcraft/tmp/"`.

```bash
# Existing notes
find "<vault>" -name '*.md' ! -path '*/.obsidian/*' -exec basename {} .md \; > "<vault>/.vaultcraft/tmp/registry.txt"
```

Add every note you plan to create to this registry BEFORE writing the notes that reference it. When composing a wikilink, verify the target is in the registry. If not: (a) add a stub and register the name first, (b) use italic fallback `*concept* (see [[Closest Existing]])`, or (c) add as alias to an existing note via frontmatter.

After Phase 4 completes, do a pre-audit sweep:

```bash
python3 - "<vault>" <<'PY'
import os, re, sys
vault = sys.argv[1]
existing = set()  # every file name, with and without extension (embeds of PDFs and images count)
for r,_,fs in os.walk(vault):
    if '.obsidian' in r: continue
    for f in fs:
        existing.update({f.lower(), os.path.splitext(f)[0].lower()})
aliases = set()
for r,_,fs in os.walk(vault):
    if '.obsidian' in r: continue
    for f in fs:
        if not f.endswith('.md'): continue
        with open(os.path.join(r,f), encoding='utf-8') as fh:
            for line in fh:
                m = re.match(r'^aliases:\s*\[(.*?)\]', line)
                if m:
                    aliases.update(a.strip().strip('"\'').lower() for a in re.findall(r'\s*("[^"]*"|\'[^\']*\'|[^,]+)', m.group(1)) if a.strip())
valid = existing | aliases
def strip_code(t): return re.sub(r'```.*?```', '', t, flags=re.DOTALL)
broken = []
for r,_,fs in os.walk(vault):
    if '.obsidian' in r: continue
    for f in fs:
        if not f.endswith('.md'): continue
        with open(os.path.join(r,f), encoding='utf-8') as fh: c = strip_code(fh.read())
        for m in re.findall(r'\[\[([^\]|#\^]+)', c):
            tgt = m.rstrip('\\').strip()  # [[Note\|alias]] inside a table escapes the pipe
            if tgt.lower() not in valid and os.path.basename(tgt).lower() not in valid: broken.append((f, tgt))
print(f'Broken: {len(broken)}')
for b in broken[:20]: print(b)
PY
```

Fix every hit before moving to Phase 5. This catches filename drift (plural/singular, L0X prefix) at write time, not post-delivery.

For every concept in the inventory, produce one atomic note. Template:

````markdown
---
tags: [concept]
aliases: [<synonyms>]
source: "[[L0X - Lecture Title]]"   # OR [[Lab0X - Lab Title]] OR "paper: Author et al. (Year)" OR "textbook: <ref>"
status: new
difficulty: 2
created: <YYYY-MM-DD>
exam-likely: true
---

# <Concept Name>

> [!definition] Definition
> **<Name>** is <one-sentence exam-tight definition, ≤200 characters so it fits the hover preview>.

## Intuition

<2–4 sentences plain language - explain as if to a classmate.>

## Formal details

<Formal definition, assumptions, properties, conditions.>

### Formula

$$
<LaTeX if applicable>
$$

<One line explaining each symbol.>

## Example

```python
# minimal runnable snippet
import numpy as np
...
```

**Output:** <what the code produces>

Or, for math: a worked numerical calculation with real numbers.

## Visualization (required)

```mermaid
flowchart LR
    A[Input] --> B[Process]
    B --> C[Output]
```

## When to use / When NOT

- Use when: <conditions>
- Avoid when: <conditions>

## Relations

- Broader concept: [[<more-general-concept>]]
- Narrower variants: [[<more-specific-concept>]]
- Contrast: [[<similar-but-different>]]
- Applied in: [[<lab-or-lecture>]]

## Exam questions (optional on concept notes; required on lectures)

1. Theory question with pointer.
2. Application question with pointer.

## Flashcards

What is <Name>?::<one-sentence definition>
What is the formula for <X>?::<formula>
When to AVOID <Name>?::<condition>

---
**Sources:** `<slide-or-pdf-filename>`, [wikipedia](<url>)

````

**Rules:**

- Fill every applicable section - if a section genuinely does not apply, delete it (don't leave "TODO" or "N/A").
- Mermaid diagrams for: workflows, state machines, hierarchies, data flows, decision trees. Keep ≤ 12 nodes. Numbers become a Mermaid chart (`xychart-beta`, `pie`, `quadrantChart`), never a hand-made image. Follow the Pele diagram standard in the principles.
- Python examples must be runnable as-is (include imports, use small illustrative data).
- Flashcards use `::` (inline) - compatible with `obsidian-spaced-repetition`.
- Frontmatter fields: `tags` (single classifier), `aliases`, `source`, `status` (`new` | `review` | `mastered`), `difficulty` (1–5), `created`, `exam-likely` (bool).
- Target length: **250–500 words per atomic concept note**. Lean and hover-friendly.

---

**Work vault note templates (use when `vault-type: work`):**

These replace the study concept-note template. Same hover-definition rule applies: first line after H1 must be a one-sentence summary inside `> [!tldr]`.

**Meeting note:**

```markdown
---
tags: [meeting]
date: <YYYY-MM-DD>
attendees: [<Name>, <Name>]
project: "[[<Project>]]"
status: open
created: <YYYY-MM-DD>
---

# Meeting — <Topic> (<YYYY-MM-DD>)

> [!tldr] Summary
> <One sentence: what was decided or discussed.>

> [!example]+ 📄 Meeting materials
> ![[<meeting-notes.pdf>]]

## Context

<Why this meeting happened. Link to project or previous meeting.>

## Discussion

### <Topic 1>

<Notes. Inline wikilinks to any concept, person, or company referenced: [[Person Name]], [[Company]], [[Project]].>

![[<relevant-figure-extracted.png>|600]]

### <Topic 2>

<Same pattern.>

## Decisions

> [!important] Decisions made
> 1. <Decision> — owner: [[<Name>]]
> 2. <Decision> — owner: [[<Name>]]

## Action items

- [ ] <Action> — [[<Name>]] — due: <YYYY-MM-DD>
- [ ] <Action> — [[<Name>]] — due: <YYYY-MM-DD>

## Open questions

- <Question> (unresolved, carry to next meeting)

## See also

- Previous: [[Meeting — <Topic> (<prev-date>)]]
- Project: [[<Project>]]
```

**Company / organisation note:**

```markdown
---
tags: [company]
aliases: [<short name>, <acronym>]
sector: <e.g. proptech, sustainability>
status: active
created: <YYYY-MM-DD>
---

# <Company Name>

> [!tldr] In one line
> <What the company does, in one sentence.>

## Profile

| Field | Value |
|-------|-------|
| Website | [company.com](https://company.com) |
| HQ | <City, Country> |
| Size | <employees / ARR estimate> |
| Founded | <Year> |
| Key contacts | [[<Name>]] |

![[<company-logo-or-chart.png>|300]]

## Why relevant

<Why this company matters to your work. Decision criteria, opportunity, risk.>

## Interactions

- [[Meeting — <Topic> (<date>)]]
- [[Email — <subject> (<date>)]]

## Notes

<Ongoing observations, red flags, key facts.>

## Relations

- Competitor of: [[<Other Company>]]
- Partner with: [[<Partner>]]
- Covered in: [[Lead Radar — scan <N>]]
```

**Decision log note:**

```markdown
---
tags: [decision]
date: <YYYY-MM-DD>
project: "[[<Project>]]"
status: decided
created: <YYYY-MM-DD>
---

# Decision — <Short title> (<YYYY-MM-DD>)

> [!tldr] Decision
> <What was decided, in one sentence.>

## Context

<What problem or question forced this decision.>

## Options considered

| Option | Pros | Cons |
|--------|------|------|
| **Option A** (chosen) | … | … |
| Option B | … | … |

## Rationale

<Why option A won. What evidence or constraints drove the call.>

> [!warning] Risks
> <What could go wrong. What would invalidate this decision.>

## Consequences

- <What changes as a result>
- <Dependencies affected>

## Review date

<YYYY-MM-DD> — revisit if <condition>.

## See also

- [[Meeting — <where this was discussed>]]
- [[<Project>]]
```

**Person / stakeholder note (`Stakeholders/People/`):**

```markdown
---
tags: [person]
aliases: [<first name>, <nickname>]
company: "[[<Company>]]"
role: <job title>
email: <email>
phone: <phone>
status: active
created: <YYYY-MM-DD>
---

# <Full Name>

> [!stakeholder] Role
> <Name> is <role> at [[<Company>]] — <one sentence on why they matter to your work>.

## Contact

| Channel | Details |
|---------|---------|
| Email | <email> |
| Phone | <phone> |
| LinkedIn | [Profile](<url>) |

## Documents

> [!example]+ 📄 Stored documents
> ![[Documents/<name>/<contract.pdf>]]
> ![[Documents/<name>/<brief.pdf>]]

*(Drop any PDFs related to this person into `Documents/<name>/` — they'll embed here.)*

## Interaction history

- [[Meeting — <topic> (<date>)]]
- [[Meeting — <topic> (<date>)]]

## Notes

<Ongoing observations, preferences, red flags, context.>

## Relations

- Works at: [[<Company>]]
- Involved in: [[<Project>]]
- Knows: [[<Other Person>]]
```

**Project / topic note (work hub):**

````markdown
---
tags: [project]
aliases: [<short name>]
status: active
owner: "[[<Name>]]"
deadline: <YYYY-MM-DD>
created: <YYYY-MM-DD>
---

# <Project Name>

> [!tldr] Goal
> <What this project is trying to achieve, in one sentence.>

## Overview

<Context: why this project exists, who cares, what success looks like.>

```mermaid
flowchart LR
    A[Trigger] --> B[Phase 1]
    B --> C[Phase 2]
    C --> D[Outcome]
```

## Key documents

> [!example]+ 📄 Project brief
> ![[<brief.pdf>]]

![[<architecture-diagram.png>|600]]

## Status

| Phase | Status | Owner | Due |
|-------|--------|-------|-----|
| Research | done | [[<Name>]] | <date> |
| Design | in progress | [[<Name>]] | <date> |
| Build | pending | — | <date> |

## Decisions

- [[Decision — <title> (<date>)]]

## Meetings

- [[Meeting — <topic> (<date>)]]

## People

- [[<Stakeholder>]] — <role>
- [[<Client>]] — <role>

## Open questions

- <Question>

````
