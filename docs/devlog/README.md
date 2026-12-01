# Robot Jet World devlog

This folder is the full record of how **Robot Jet World** is being built by JC talking to Claude Code and its agents. It holds
every prompt JC sent, every question Claude asked back, every decision, a timeline, before/after screenshots and a plan
for the devlog videos. It is kept up to date after every milestone for the whole lifetime of the build.

**Covers:** Thu Nov 26 2026, 9:37 PM EST (the first prompt) to Mon Nov 30 2026, 6:20 PM EST (P71's wrap-up): the jet game
(Chapters 1-6) and the Miami Blue Lamborghini (Chapter 7: v0; Chapter 8: finished to this stage).

## What's in here

| File | What it is | Use it for |
|---|---|---|
| [DEVLOG.md](DEVLOG.md) | The story in chapters, oldest first: prompts word for word, Claude's questions, decisions, what was built, numbers, problems and fixes, before/after screenshots, talking points. | The script source. |
| [VIDEO_OUTLINE.md](VIDEO_OUTLINE.md) | Suggested episodes: titles, hooks, beats, screenshots, clips to record, numbers to put on screen. | Planning and editing. Start here. |
| [PROMPTS.md](PROMPTS.md) | Every message JC sent (P01…), word for word, plus every question Claude asked (Q01…) and the answers. | Exact quotes for on-screen text. |
| [DECISIONS.md](DECISIONS.md) | Every decision (D01…): options, choice, who decided, why, chapter. | "Why did you do it that way?" moments. |
| [TIMELINE.md](TIMELINE.md) | One line per event with its time; time/agent/token totals per phase. | Timestamps and "how long did it take". |
| [MEDIA_INDEX.md](MEDIA_INDEX.md) | Captioned list of every image and clip in `media/`, by chapter, before/after pairs marked. | Finding the right picture or clip fast. |
| `media/` | JPEG screenshots (≤ 1600 px wide) and MP4 test clips (with posters; Chapter 8's are short before/after side-by-sides), one folder per chapter. | B-roll, before/after wipes, motion. |
| `check_devlog.py` | Checks every link and scans for personal details. | Run it after every update. |

## Words used throughout
- **JC:** the owner. **The lead:** the main Claude Code session. **Agents:** extra Claude sessions started for one job each.
- **P01, Q01, D01, AQ1, X01:** a prompt, a question Claude asked, a decision, a multiple-choice question + answer, an interrupt.
- **Times** are New York time (EST) unless marked UTC. **Tokens:** mostly cached context; "output" is what the models wrote.

## Privacy (this folder may be shown on YouTube)
Personal details are replaced with placeholders (`<your email>`, `<your Apple team>`, `<your server's IP address>`). The private-word
list the checker uses lives in the repo's git-ignored `.devlog_tools/` folder and is never pushed.

## Kept up to date for the whole build
After every milestone, workflow run, owner decision or noteworthy fix these files are extended, checked with `check_devlog.py` and
pushed. The checklist lives in the repo's `CLAUDE.md`.
