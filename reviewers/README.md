# Reviewers

Each file here is one reviewer you can pick. There are two kinds, and a review can use one of each:

- **editor**: how the copy gets edited (style, what to cut, what to push for)
- **reader**: who the copy has to convince. The review opens with their reaction

## Add your own

Copy this into `~/.claude/copy-review/reviewers/<short-name>.md`. Files there stay yours when the skill is updated, and one with the same file name as a built-in replaces it.

```markdown
---
name: First-time customer
aliases: new customer, visitor
kind: reader
summary: Has never heard of you and is deciding whether to stay.
ask: What are they trying to get done?
---

Read as someone who landed here from a search and has never heard of the product.

- What do you think this is after ten seconds?
- Which words don't you know?
- What would you need to see before you tried it?

In the **Reader's take**, cover: what you think it does, where you got lost, and whether you'd try it.
```

`aliases` and `ask` are optional. `ask` is one question to put to the author before the review starts.

You can also just say "add a reviewer who reads like …" and Claude will draft the file for you to approve.

Reviewers based on real people are a reading of their public writing. They aren't affiliated with this skill and haven't approved it.
