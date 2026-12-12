---
name: inaturalist-field-study
description: >-
  Compare iNaturalist reporting across seasons or years, inspect a possible
  anomaly, and plan a reproducible biodiversity data export.
metadata:
  category: data
  author: Shane-Neeley
  source:
    repository: 'https://github.com/Shane-Neeley/inaturalist-agent'
    path: skills/inaturalist-field-study
    ref: v0.2.3
    commit: b0f51a01de3e0fe52b56633244aa242e603bd8d0
    license_path: LICENSE
---

Write down the question before looking at the counts. For example, “Did people report bullfrogs more often among Oregon amphibian observations this June than last June?”

Use the iNaturalist MCP tools or `inat-agent TOOL JSON`. In a browser, apply each matched window in Explore, record the displayed count and save both filtered URLs. Report just the comparisons the displayed data support. [CLI and MCP setup](https://github.com/Shane-Neeley/inaturalist-agent/blob/main/docs/setup.md) · [Explore](https://www.inaturalist.org/observations)

- Resolve place, focal taxon and enclosing comparison group. Hold place, observed-date windows, quality grade, and other filters constant. For calendar month comparisons record the exact endpoints in each year. For a monthly profile use `seasonality` over an explicit range. A bucket can combine the same calendar month across multiple years.
- Use `search_observations` with `limit: 1` and take the matching observation **total** for each window. For each focal query run the same filter for the broader group. Report focal / group and the numerator and denominator. Zero denominator means undefined. `count_species` ranks taxa and has a different total unit.
- Keep reporting effort visible. Many people can report one animal. Weekend trips, a bioblitz, backfilled uploads, repeated observers and a changing grade can shift counts. Inspect a few linked records before choosing a follow-up. A partial page cannot establish how many observers participated across all results.
- Return the source query URLs, retrieval time, filters, units, evidence links and one observation that could distinguish the proposed explanations. A spike in reports warrants a question. Claims about abundance, migration or climate need independent evidence and a suitable sampling design.

For a large reproducible study, use an [iNaturalist export](https://www.inaturalist.org/observations/export) or a [GBIF download with a DOI](https://doi.org/10.15468/ab3s5x). Preserve dataset scope and licenses. Respect restricted locations. Stop on throttling and honor the server's retry advice. iNaturalist prohibits commercial AI training with its data. [Terms](https://www.inaturalist.org/pages/terms)
