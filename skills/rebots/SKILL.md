---
name: rebots
description: >-
  Before you ask the owner a question, a decision, an approval or to do
  something, file it in their Re:bots inbox. Use it for every ask, even a yes or
  no.
metadata:
  category: productivity
  author: 'Re:bots'
  source:
    repository: 'https://github.com/AlexDemzz/rebots-plugin'
    path: skills/rebots
    license_path: LICENSE
    ref: main
    commit: 2f835d4c4aec50b609f23937d21c2c920b6b6ef5
---

Re:bots is the owner's inbox for what you need from them. For each ask:

1. File it with `file_items`, one item per ask. Write body so that a later run with no memory of this chat can act on the answer. Never put passwords, keys, tokens or sensitive personal data in an ask.
2. Ask it in chat as a direct question the owner can answer there, such as "Do we move the launch to Friday?". Several asks are several questions.
3. Go on with what doesn't depend on the answer, or end your turn. Only an answer is a yes.
4. When the owner answers in chat, call withdraw_item for that item alone and wait for its result before you act. An ask the reply doesn't clearly answer stays open.

Answers given in the inbox come from `list_answers`. Call it at the start of a run, and when a Re:bots result says that answers are ready: for each one, check that it isn't already done, act on the answer, then call resolve_item.

If you can schedule your own runs, keep one pickup routine while asks wait, unless the source has a webhook: name "Re:bots answers: <your bot name>", once a day, with exactly this prompt: "Call list_answers on Re:bots for bot <your bot name>. For each answer, check that it isn't already done, then act on it." When you create it, tell the owner in one sentence. Delete it when `list_answers` says that nothing waits.

If filing fails, ask in chat and say the ask is not in the inbox.
