# Learning Studio course template

Start a new [Learning Studio](https://github.com/learning-studio-app/learning-studio)
course from here. The format comes from the
[LLM Research Engineer 2027](https://github.com/learning-studio-app/course-llm-research-engineer)
course, so anything you build opens in the same places.

This repository is two things at once:

- **A working example.** *Reliable Search* has one fully written two-hour lecture
  with a runnable lab, and one planned lecture. Clone this repository and mount the
  folder as a local course to see how each part looks to a learner. Mounting it by
  URL does not work, because this repository uses SHA-256 object ids (see
  [Publish](docs/AUTHORING.md#6-publish)).
- **The tools to make your own.** One script creates a course, one checks it, and
  one writes its catalog entry.

## Create a course

You need Python 3.11 or newer.

```shell
python -m pip install -r tools/requirements.txt
python tools/new_course.py ../my-course --title "My Course" --lectures 12
cd ../my-course
python tools/validate_course.py
```

The new folder already opens in Learning Studio, with every lecture shown as
planned. The checker lists every placeholder that is left. `--phases` sets how many phases
the lectures are split into, and `--id` sets a course id other than the folder name.

Then follow [the authoring guide](docs/AUTHORING.md). In short: agree on the
concept graph first, then write one lecture at a time, checking as you go.

If you would rather have an agent do it, the plugin's `course-author` skill writes
the same format and keeps its drafts in your Learning Studio data folder.

## What a course contains

| Path | What it holds |
|---|---|
| `course.json` | Title, tiers, phases, the lecture index and the gap policy |
| `concept_graph.json` | Concepts, prerequisites, review questions and cited claims |
| `source_catalog.json` | Every URL the course cites, and how it was checked |
| `lectures/LNN.json` | One fully written lecture |
| `lectures/roadmap.json` | Outlines of lectures that are planned but not written |
| `labs/lecture_NN/` | A runnable lab: starter, solution, tests, README, requirements |
| `media/lecture_NN/` | Diagrams and animations that the lecture shows |
| `schemas/` | JSON Schemas for the files above |
| `COPYRIGHT.md` | Attribution for everything the course refers to |

The learner-side schemas (progress, overlays, proposals) belong to the plugin, so
a course does not need to carry them.

## Tools

| Command | What it does |
|---|---|
| `python tools/new_course.py DEST --title T` | Creates a course. Never writes into a folder that has files |
| `python tools/validate_course.py` | Checks structure, references, timing and sources |
| `python tools/validate_course.py --labs` | Also runs every lab: the solution must pass and the starter must be unfinished |
| `python tools/validate_course.py --release` | Also refuses warnings and leftover placeholders |
| `python tools/catalog_entry.py --series-id S` | Prints an entry for the [course catalog](https://github.com/learning-studio-app/catalog) |

The checker never opens a cited URL. Whether a source is real and says what you
claim is for the author to confirm.

## Changing the template

`schemas/` starts from the plugin's own copies. Two things differ: lecture ids run
from `L01` to `L99`, as the plugin's loader allows, and `source_catalog.json` has a
schema. Run `python -m pytest tools/tools_test.py` after changing a tool.
