---
name: inaturalist-contribute
description: >-
  Prepare a person's iNaturalist observation upload or observation comment for
  individual review and posting from their local account.
metadata:
  category: productivity
  author: Shane-Neeley
  source:
    repository: 'https://github.com/Shane-Neeley/inaturalist-agent'
    path: skills/inaturalist-contribute
    ref: v0.2.3
    commit: b0f51a01de3e0fe52b56633244aa242e603bd8d0
    license_path: LICENSE
---

iNaturalist requires a person to curate each observation, identification and comment. Accounts that publish unreviewed machine-generated content can be suspended. Prepare one contribution from the observer's own evidence and words. The account holder reviews the exact item and submits it in their browser or terminal. [iNaturalist's machine-generated content policy](https://www.inaturalist.org/pages/machine_generated_content)

Use the iNaturalist MCP tools or `inat-agent TOOL JSON` to prepare the draft. With a browser alone, read the target observation and its discussion, or open the official uploader for original evidence. The person reviews and submits the individual item. [CLI and MCP setup](https://github.com/Shane-Neeley/inaturalist-agent/blob/main/docs/setup.md) · [Uploader](https://www.inaturalist.org/observations/upload)

1. For an upload, use one original photo or recording of the organism the person encountered. Take the date and description from their notes. Use a taxon only at a rank they can independently recognize. Keep an uncertain species open. Check location privacy and details visible in the photo, recording or notes.
2. For a comment, resolve the supplied observation link or ID with `get_observation`. Read `get_observation_discussion` for context and open the observation page if the thread is incomplete. Preserve the person's question and wording. Focus on a specific feature they noticed.
3. Call `prepare_contribution` with `kind` and the individual fields. For a browser-capable host, use the returned `web_url` in the iNaturalist tab the person explicitly shared. Verify the visible signed-in username and observation ID for a comment. Fill the form for that one item and leave it open for the person to check and submit. The plugin itself supplies the link and draft.
4. For the terminal route, pass the returned `input` JSON to `inat-agent draft observation` or `inat-agent draft comment` on the machine holding the original file. Give the person its local ID and `inat-agent publish DRAFT_ID` to review and submit it. Keep precise coordinates, original media and credentials on their machine when using a shared agent.
5. Verify the resulting observation URL and the expected media or comment. On an interrupted submission, check the observation or account activity before trying again. People add formal IDs and send direct messages themselves on iNaturalist. [Browser and CLI examples](https://github.com/Shane-Neeley/inaturalist-agent/blob/main/docs/contributing-observations.md)

Try “I recorded something croaking beside the dock. Draft the observation from my WAV and my field notes. All I can vouch for is frog.”
