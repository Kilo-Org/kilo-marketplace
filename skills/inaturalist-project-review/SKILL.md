---
name: inaturalist-project-review
description: >-
  Summarize an iNaturalist project or bioblitz, compare class outings, or
  prepare a human identification review queue.
metadata:
  category: data
  author: Shane-Neeley
  source:
    repository: 'https://github.com/Shane-Neeley/inaturalist-agent'
    path: skills/inaturalist-project-review
    ref: v0.2.3
    commit: b0f51a01de3e0fe52b56633244aa242e603bd8d0
    license_path: LICENSE
---

Resolve the project by name with `resolve_projects`. Check the title, ID and public page. Confirm that any dates refer to when organisms were observed. If an event lives under an umbrella project, verify the member project or actual event scope before reporting totals.

Use the iNaturalist MCP tools or `inat-agent TOOL JSON`. With a browser alone, open the public project, follow its observations into Explore and save the filtered URL alongside the displayed totals. [CLI and MCP setup](https://github.com/Shane-Neeley/inaturalist-agent/blob/main/docs/setup.md) · [Projects](https://www.inaturalist.org/projects)

1. Query `search_observations` for the project and dates with `limit: 1`. Read the observation total and its query URL. Read `count_species` with the same scope for the taxon summary and explain what the returned unit counts. A top-five page and all matching taxa answer different questions.
2. For ID practice, search again with `quality_grade: "needs_id"` and a small limit. Give the record link and current displayed identification. Ask a concrete question a human could check in the source image, sound or local guide. Discuss uncertainty off-platform. Keep identifications, messages and comments on iNaturalist in human hands. [Community guidance](https://www.inaturalist.org/pages/machine_generated_content)
3. Return aggregate counts and broad place names to the requested audience. Keep private classroom reports in the conversation or the designated private file. Omit participant handles and meeting points. Link individual records only when appropriate for that audience. Distinguish observation dates from the day you retrieved the report.
4. Return the project link, matched dates, counts with units, grade filter, source queries and a brief note about partial pages, later identifications or backfill. Never treat the number of submissions as a class size or animal population.

Try: “What did our city nature challenge turn up? Give me three taxa people recorded and one good ID puzzle for Monday.”
