# How to edit this profile

Everything on the page is controlled from two files. You never need to touch the images.

| I want to change | Edit this |
|---|---|
| What is shown: sections, stats, tools, contacts, layout | The control panel at the top of `README.md` |
| The wording: intro, about me, right now, headings | The "your words" part at the top of `scripts/build.py` |
| The GIF | Replace `assets/hero.gif` |
| The blue | `accent` and `heat` in the "colors" part of `scripts/build.py` |

## Edit on GitHub (easiest)

1. Open [README.md in edit mode](https://github.com/DevJarvis11/DevJarvis11/edit/main/README.md).
2. Change something in the control panel at the top. Visitors don't see it on the profile.
3. Click **Commit changes**.
4. Wait about a minute, then reload the profile.

For wording, do the same in [scripts/build.py](https://github.com/DevJarvis11/DevJarvis11/edit/main/scripts/build.py).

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
| Put the GIF and a short about me side by side | `[x] side by side` |
| Use a full width GIF with the long about me and current focus | `[ ] side by side` |

- A tool's logo is found by its name. If there is no logo, the name still shows.
- A row with everything off is hidden.
- The first contact that is on gets the highlighted button.
- Section and stat names must stay as they are. Only change their `[x]` or `[ ]`.

## The wording

All of it is at the top of `scripts/build.py`:

| Name in the file | Where it shows |
|---|---|
| `INTRO` | The greeting and the two lines under it |
| `SHORT_ABOUT`, `SHORT_FOCUS` | The card next to the GIF (side by side on) |
| `ABOUT`, `FOCUS` | The long about me and current focus (side by side off) |
| `HEADINGS` | The title and small label of each section |

Change only the text inside the quotes. Put `**` around words to make them bright in `ABOUT` and `SHORT_ABOUT`.
The card next to the GIF has room for about 150 characters of about me and four short lines under it.

## The GIF

Open the [assets folder](https://github.com/DevJarvis11/DevJarvis11/tree/main/assets), choose **Add file > Upload files**, and upload the new one named exactly `hero.gif`.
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
GH_TOKEN=$(gh auth token -u DevJarvis11) python3 scripts/build.py
```

## What updates by itself

The heatmap, stats and rank refresh once a day, at about 7:47 AM India time.
To refresh now, open [Build profile](https://github.com/DevJarvis11/DevJarvis11/actions/workflows/profile.yml) and choose **Run workflow**.

## If the page doesn't change

1. Open the [Actions tab](https://github.com/DevJarvis11/DevJarvis11/actions). A red cross means the build stopped, and the profile stays as it was.
2. Click the run and open the step with the red cross. The last lines say what is wrong:

| Message | Fix |
|---|---|
| `unknown switch in SECTIONS or STATS` | A section or stat name was changed. Restore its spelling |
| `CONTACT: ... needs ' = https://...'` | Add ` = ` and the full link after the contact's name |
| `README.md must keep one PAGE:START and one PAGE:END marker` | Restore those two lines at the bottom of `README.md` |
| `SyntaxError` | A quote or comma was removed in `scripts/build.py` |

Don't edit the lines between `PAGE:START` and `PAGE:END` in `README.md`. They are rewritten on every build.
