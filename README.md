# copy-review

A Claude Code skill that edits your writing the way a blunt editor would, then lets you accept, reject or rewrite every change on a click-through page. Nothing in your files changes until you say so.

I built it because a wall of 112 suggested edits in a chat window is no way to live.

## How it works

1. You pick what to review and who's reviewing it.
2. A sub-agent reads everything and writes up its edits, with a reason for each one.
3. Claude builds an approval page where you go through them one at a time. It saves as you go.
4. You say you're done, and Claude applies exactly what you approved.

It isn't allowed to invent facts. If an edit needs a number you haven't given it, it asks you.

## Reviewers

An **editor** decides how your copy gets edited. A **reader** is who it has to win over, and the review opens with their reaction. Use one editor, plus a reader if you want one.

| Reviewer | Kind | What you get |
|---|---|---|
| Jason Fried & DHH | Editor (default) | Shorter, blunter, plainer |
| Patrick McKenzie | Editor | Specific and concrete, and calls out where you're underselling |
| Hiring manager | Reader | A 30-second impression, and whether they'd call |

To add your own, tell Claude "add a reviewer who reads like…" or see [reviewers/README.md](reviewers/README.md). Yours are saved in `~/.claude/copy-review/reviewers/`, so updating the skill won't touch them.

The reviewers based on real people come from their public writing. They aren't affiliated with this project and haven't endorsed it.

## Install

```sh
git clone https://github.com/autumnwillard/copy-review.git ~/.claude/skills/copy-review
```

It's worth reading [SKILL.md](SKILL.md) before you install it, same as any skill. Then start a new Claude Code session.

You'll need Python 3, and a claude.ai login that can publish artifacts for the approval page.

## Use

```
/copy-review the site
/copy-review docs/ as patrick mckenzie
/copy-review resume.md, read as a hiring manager
```

## Good to know

- The approval page is published as a private artifact on claude.ai, and it includes the text being reviewed. Don't use it on anything you can't put there.
- The page loads its fonts from Google Fonts.

## License

[MIT](LICENSE)
