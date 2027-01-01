# How to edit this profile

Everything on the page is controlled from two files. You never need to touch the images.

| I want to change | Edit this |
|---|---|
| What is shown: sections, stats, tools, contacts, layout | The control panel at the top of `README.md` |
| The block next to the GIF: about me, on my desk | `LEFT CARD` in the control panel of `README.md` |
| The greeting at the top | `INTRO` in the control panel of `README.md` |
| Other wording: section headings, long about me | The "your words" part at the top of `scripts/build.py` |
| The GIF | Replace `assets/hero.gif` |
| The blue | `accent` and `heat` in the "colors" part of `scripts/build.py` |

## Edit on GitHub (easiest)

1. Open [README.md in edit mode](https://github.com/Ankith-Codes/Ankith-Codes/edit/main/README.md).
2. Change something in the control panel at the top. Visitors don't see it on the profile.
3. Click **Commit changes**.
4. Reload the profile after a minute. GitHub can keep showing the old images for about 5 minutes more.

For the other wording, do the same in [scripts/build.py](https://github.com/Ankith-Codes/Ankith-Codes/edit/main/scripts/build.py).

## The control panel

```
[x] = on    [ ] = off
```

| To do this | Write this |
|---|---|
| Hide something | Change `[x]` to `[ ]` |
| Add a tool | A new line under its row: `[x] Rust` |
| Add a row of tools | A new line `STACK: MOBILE`, then tools under it |
| Rename a row | Change the name after `STACK:` |
| Reorder tools, stats or contacts | Move the line up or down |
| Add a contact | `[x] Portfolio = https://example.com` |
| Put the GIF next to the `LEFT CARD` text | `[x] side by side` |
| Use a full width GIF with the long about me and current focus | `[ ] side by side` |

- A tool's logo is found by its name. If there is no logo, the name still shows.
- A row with everything off is hidden.
- The first contact that is on gets the highlighted button.
- Everything written under `INTRO` and `LEFT CARD` shows on the page, up to the next name in capitals. Keep notes to yourself out of there.
- Section and stat names must stay as they are. Only change their `[x]` or `[ ]`.

## The greeting at the top

Find `INTRO` in the control panel:

```
INTRO
# Hey, I'm Ankith 👋
Idea -> Agentic Systems -> Production
```

- The line that starts with `# ` is the big one. Every other line goes under it.
- Write arrows as `->`. They are drawn as blue arrows.
- Each line stays on one line. Long ones shrink to fit.
- Don't write arrows as `-->` or `--->`. That ends the hidden control panel, so visitors would see it until the next build repairs it.

## The block next to the GIF

Find `LEFT CARD` in the control panel and write what you like under it:

```
LEFT CARD
# About me
I engineer intelligent systems: **agentic AI and LLM apps**, from orchestration to deployment.

# On my desk
- Multi-agent systems, MCP and A2A
- Advanced RAG and local LLMs
```

| Start a line with | You get |
|---|---|
| `# ` | A heading |
| `- ` | A key point with a blue dot |
| Nothing | Normal text |

- Put `**` around words to make them bright.
- Add, remove, rename or reorder headings and points freely. Emojis work too.
- The text shrinks or grows to fit. If there is far too much, the build stops and tells you.

## The other wording

It is at the top of `scripts/build.py`:

| Name in the file | Where it shows |
|---|---|
| `ABOUT`, `FOCUS` | The long about me and current focus (side by side off) |
| `HEADINGS` | The title and small label of each section |

Change only the text inside the quotes. Put `**` around words to make them bright in `ABOUT`.

## The GIF

Open the [assets folder](https://github.com/Ankith-Codes/Ankith-Codes/tree/main/assets), choose **Add file > Upload files**, and upload the new one named exactly `hero.gif`.
Use a 16:9 GIF, such as 1920 x 1080, so it lines up with the card next to it.

## Edit on your computer

```bash
git pull                      # first, always: GitHub saves its own updates here
# edit README.md or scripts/build.py
git add -A
git commit -m "Update profile"
git push
```

GitHub rebuilds the page after the push. To see the result before pushing, run this and open the images in `assets/`:

```bash
GH_TOKEN=$(gh auth token -u Ankith-Codes) python3 scripts/build.py
```

## What updates by itself

The heatmap, stats and rank refresh once a day, at about 7:47 AM India time.
To refresh now, open [Build profile](https://github.com/Ankith-Codes/Ankith-Codes/actions/workflows/profile.yml) and choose **Run workflow**.

## If the page doesn't change

First give it 5 minutes and reload, because GitHub caches the images. If it is still the old version:

1. Open the [Actions tab](https://github.com/Ankith-Codes/Ankith-Codes/actions). A red cross means the build stopped, and the profile stays as it was.
2. Click the run and open the step with the red cross. The last lines say what is wrong:

| Message | Fix |
|---|---|
| `unknown switch in SECTIONS or STATS` | A section or stat name was changed. Restore its spelling |
| `CONTACT: ... needs ' = https://...'` | Add ` = ` and the full link after the contact's name |
| `INTRO needs a line that starts with '# '` | Add the big line back, such as `# Hey, I'm Ankith` |
| `LEFT CARD has too much text` | Shorten the block next to the GIF |
| `LEFT CARD is empty` | Write some text under `LEFT CARD`, or switch `side by side` off |
| `README.md must keep one PAGE:START and one PAGE:END marker` | Restore those two lines at the bottom of `README.md` |
| `README.md must start with the CONTROL PANEL comment` | Restore the top of `README.md`: the first line is `<!--` and the panel title is under it |
| `control panel is missing: ...` | Restore the named line, such as `SECTIONS`, `STATS` or `CONTACT` |
| `SyntaxError` | A quote or comma was removed in `scripts/build.py` |

To undo a change, open the [history](https://github.com/Ankith-Codes/Ankith-Codes/commits/main/README.md), find the last good version and copy its control panel back.

Don't edit the lines between `PAGE:START` and `PAGE:END` in `README.md`. They are rewritten on every build.
