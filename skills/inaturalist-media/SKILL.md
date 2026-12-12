---
name: inaturalist-media
description: >-
  Find and credit individual iNaturalist sounds or photos for a song, film,
  illustration, lesson or other reuse.
metadata:
  category: creative-media
  author: Shane-Neeley
  source:
    repository: 'https://github.com/Shane-Neeley/inaturalist-agent'
    path: skills/inaturalist-media
    ref: v0.2.3
    commit: b0f51a01de3e0fe52b56633244aa242e603bd8d0
    license_path: LICENSE
---

Start with the intended use. For a public release, advertising, or a remix, start with `licenses: ["cc0", "cc-by"]`. For a public-domain-only request select `cc0`. CC BY requires attribution. A broader license search may need a different decision for edits, commercial use or share-alike distribution.

Use the iNaturalist MCP tools or `inat-agent TOOL JSON`. In a browser, filter Explore for photos or sounds and open the observation to inspect the individual asset’s license and credit. [CLI and MCP setup](https://github.com/Shane-Neeley/inaturalist-agent/blob/main/docs/setup.md) · [Explore](https://www.inaturalist.org/observations)

1. Resolve the taxon and optional place. Use `find_media` with `type: "sound"` or `"photo"`, a small limit and the intended licenses. Inspect the **individual asset** on its observation. An observation can contain several recordings under different licenses. Check that the ID and attribution match the one you chose. For a specific record start with `get_observation`.
2. Retain the asset ID, source page, direct media URL when available, creator credit as supplied, license and license link, retrieval date, and any edits. If credit or rights are unclear, link the observation for reference and choose a different asset for reproduction. Keep separate receipts if the photo and sound are of different animals.
3. For audio, listen to a specific window of the downloaded recording. Record its start, end, and what is audible among the wind, traffic or other species. Preserve the original and a hash alongside the edit. Play the final export too. Metadata and a waveform can help find a window. Only listening can establish what the audience can hear.
4. For photos, verify what the image shows, retain the original credit with resized or cropped versions, and remove embedded location metadata from distribution copies. Leave sensitive localities out of filenames, captions and delivery notes.

Deliver the source and credit alongside the usable candidate. Label a synthesized accompaniment or illustrative image when the distinction matters. A license on a photograph or recording does not identify the sound, transfer rights to unrelated material, or authorize training a commercial AI model. [Licenses](https://help.inaturalist.org/en/support/solutions/articles/151000175695) · [Terms](https://www.inaturalist.org/pages/terms)

Try: “Audition a bullfrog for the bass part. The frog gets a credit even if it misses rehearsal.”
