# Authoring guide

How to take a course from an empty outline to something learners can mount. The
checker enforces the rules marked **must**. The rest is how the
[LLM Research Engineer course](https://github.com/learning-studio-app/course-llm-research-engineer)
is written. For a finished example of every part, open the
[course template](https://github.com/learning-studio-app/course-template).

Run `python tools/validate_course.py` often. It names the file and the field.

## 1. Sources first

Add each source to `source_catalog.json` after you have opened it. Record how you
checked it in `verification`.

- Every URL cited anywhere in the course **must** be listed here.
- Use the original creator's upload of a video, and copy its title and channel
  exactly.
- Never guess a URL, a section number or a quotation.
- List the same sources in `COPYRIGHT.md`, with how each one is used.

`counts` and `used_in` are optional. If present they **must** be right, and the
checker prints the correct value.

## 2. The concept graph

`concept_graph.json` is what lets Learning Studio notice a gap and fill it, so get
it reviewed before you write lectures.

- **Ids are permanent.** Learners' progress is stored against `concept_id`,
  `proposition_id`, `segment_id` and `quiz_id`. Change the title, never the id.
- Ids look like `search.lower_bound`: a domain, a dot, then lowercase words joined
  by underscores. The domain has letters only.
- **Tier 1** is assumed knowledge, with `taught_in: null`. Tiers 2 to 5 are taught.
- `prerequisites` and `dependents` **must** mirror each other, with no cycles.
- A lecture **must not** teach a concept before its prerequisites, unless it lists
  them in `previews`.
- `keywords` are the phrases a learner would type when asking about the concept.
- `remedial_bridge_summary` and at least two `remedial_pop_questions` are what a
  learner sees when they are missing this concept. Write them for that moment.

**Propositions** are single claims with a citation, such as "inserting into a sorted
array is O(n)". Aim for two per core concept. Each **must** name the exact section of
its source, and its `premises` must not form a cycle.

## 3. Lectures

Planned lectures live in `lectures/roadmap.json`. To write one:

1. Create `lectures/LNN.json`.
2. In `course.json`, set the lecture's `status` to `full` and add it to
   `files.lectures`.
3. Remove its outline from `roadmap.json`. When the last one goes, delete the file
   and the `files.roadmap` line.

The title, tier, phase, duration and concept lists **must** match between the
lecture and `course.json`.

### The timeline

Segments **must** run from minute 0 to `duration_min` with no gaps or overlaps. A
two-hour lecture usually has 18 to 27 segments, with one short break and a closing
recap.

| `kind` | `content` |
|---|---|
| `reading`, `break`, `recap` | `body_md` |
| `paper` | `excerpt_md`, `attribution`, `resource_id`, `section` |
| `video` | `media_id`, `start_s`, `end_s`, `notes_md` |
| `manim`, `diagram` | `media_id`, `notes_md` |
| `exercise` | `exercise_id` |
| `quiz` | `quiz_ids` |

`tutor_context` tells the tutor what is on screen, in one sentence.

### Conventions for a two-hour lecture

- **Two or three predictions.** Before an explanation worth guessing at, add
  `prediction` with a prompt, a hint and the key idea. Do not give the answer away
  in the segment title.
- **Ten quiz questions**, about 6 baseline, 2 remedial and 2 stretch. Use four
  choices, spread the right answers across positions, and keep explanations under 45
  words.
- **Four exercises.** `est_min` is class time and counts toward the timeline.
  `homework_min` does not.
- Mark paraphrases as paraphrases in `attribution`.

### Text

Use simple Markdown with Unicode math, such as `∂`, `ℝ`, `≤` and `2ⁿ`. LaTeX and raw
HTML **must not** appear. Tables and block quotes are not rendered, so use lists and bold text.

## 4. Labs

An exercise is one of two kinds.

- **`bundled_runnable`**: the lab is in `labs/lecture_NN/`, which **must** hold exactly
  `README.md`, `exercises.py`, `solutions.py`, `lab_test.py` and `requirements.txt`.
  Set `starter_file`, `test_file`, `test_class`, `test_command` and
  `test_command_cwd`.
- **`guided_spec`**: no files ship. Those five fields **must** be `null`, and
  `done_when_md` gives a check the learner can do alone, such as a number or a shape.

Labs should run on a laptop CPU, finish quickly, and need no downloads. Tests check
`solutions.py` by default and the learner's `exercises.py` when `LAB_STARTER=1`:

```python
_MODULE = 'exercises' if os.environ.get('LAB_STARTER') == '1' else 'solutions'
lab = importlib.import_module(
    f'{__package__}.{_MODULE}' if __package__ else _MODULE
)
```

Unfinished functions raise `NotImplementedError`. Learning Studio never runs lab code
itself.

## 5. Media

Put files in `media/lecture_NN/` as `mp4`, `png`, `jpg` or `webp`, at most 32 MiB each.
A file is shown only if the lecture's `media` list names it. Write `alt` text that
carries the same information as the picture.

## 6. Publish

1. Add a `LICENSE`, set `version` to `1.0.0`, and run
   `python tools/validate_course.py --labs --release`.
2. Use a repository with SHA-1 object ids. `git rev-parse --show-object-format`
   **must** print `sha1`. Learning Studio mounts a course by URL as a submodule of the
   learner's SHA-1 repository, and Git cannot mix the two. The format is fixed when a
   repository is created, so check it before the first push.
3. Push to any Git host. Do not rewrite published history, because learners pin
   commits.
4. To list the course, run `tools/catalog_entry.py` and add the result to
   `catalog.json` in the [catalog](https://github.com/learning-studio-app/catalog).

After that, change a lecture's `version` whenever its segments change.

A published course **must** stay under 4,000 files and 512 MiB, with no symlinks and no
Git submodules. Learning Studio refuses to mount it otherwise.
