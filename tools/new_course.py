#!/usr/bin/env python3
"""Creates a new course folder that Learning Studio can already open.

  python tools/new_course.py ../my-course --title "My Course" --lectures 12

Every lecture starts as a roadmap stub with one placeholder concept. The result
passes tools/validate_course.py with warnings that point at each TODO. Needs only
the Python standard library.
"""

import argparse
import json
from pathlib import Path
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parent.parent
SLUG = re.compile(r'[a-z0-9][a-z0-9-]{1,48}')
COPIED = (
    '.gitignore', '.github/workflows/validate.yml', 'docs/AUTHORING.md',
    'tools/validate_course.py', 'tools/catalog_entry.py',
    'tools/requirements.txt',
)
TIERS = (
    ('Assumed foundations', 'What a learner should know before Lecture 1.'),
    ('Core ideas', 'The ideas every later lecture leans on.'),
    ('Applied techniques', 'Putting the core ideas to work.'),
    ('Advanced topics', 'Combining techniques on realistic problems.'),
    ('Frontier', 'Current research and open problems.'),
)

README = '''# {title}

TODO: two or three sentences on who this is for and what they will build.

Course series for [Learning Studio](https://github.com/learning-studio-app/learning-studio).
Course id `{course_id}`, {count} lectures, {hours} core hours.

## Layout

```text
course.json           course index, phases and gap policy
concept_graph.json    concepts, prerequisites, review questions, cited claims
source_catalog.json   every URL the course cites
lectures/             one file per written lecture, plus roadmap.json
labs/                 runnable labs, one folder per lecture
media/                diagrams and animations, one folder per lecture
schemas/              JSON Schemas for the files above
```

## Write and check

Follow [the authoring guide](docs/AUTHORING.md), then run:

```shell
python -m pip install -r tools/requirements.txt
python tools/validate_course.py --labs
```

Before publishing, add a `LICENSE` and run the same command with `--release`.
'''

COPYRIGHT = '''# Copyright and attribution

TODO: list every book, paper, video and website this course refers to, and say
how each one is used. Lecture prose, quizzes and labs are original to this course
unless listed here.

| Title | Author / publisher | Used in | How it is used | URL |
|---|---|---|---|---|
'''


def _write(path, data):
  path.parent.mkdir(parents=True, exist_ok=True)
  text = data if isinstance(data, str) else (
      json.dumps(data, ensure_ascii=False, indent=2) + '\n')
  path.write_text(text, encoding='utf-8')


def _phases(ids, count):
  """Splits the lectures into `count` nearly equal runs."""
  size, extra = divmod(len(ids), count)
  start = 0
  for i in range(count):
    end = start + size + (i < extra)
    yield f'P{i + 1}', ids[start:end]
    start = end


def _concept(lid, tier, previous, following):
  cid = f'topic.{lid.lower()}_main_idea'
  question = lambda n: {
      'quiz_id': f'{cid}.RQ{n}',
      'band': 'remedial',
      'type': 'mcq',
      'prompt': f'TODO: short review question {n}.',
      'choices': ['TODO: right answer', 'TODO: plausible wrong answer'],
      'answer_index': 0,
      'explanation': 'TODO: why the right answer is right.',
      'concept_ids': [cid],
  }
  return {
      'concept_id': cid,
      'title': f'TODO: main idea of {lid}',
      'tier': tier,
      'prerequisites': previous,
      'dependents': following,
      'taught_in': lid,
      'keywords': [f'todo {lid.lower()}'],
      'remedial_bridge_summary': 'TODO: the idea in two or three sentences.',
      'remedial_resources': [],
      'remedial_pop_questions': [question(1), question(2)],
  }


def create(dest, course_id, title, lectures, phases):
  example = json.loads((ROOT / 'course.json').read_text(encoding='utf-8'))
  minutes = example['lecture_duration_min']
  ids = [f'L{i:02d}' for i in range(1, lectures + 1)]
  concept_ids = [f'topic.{lid.lower()}_main_idea' for lid in ids]
  phase_list = list(_phases(ids, phases))
  phase_of = {lid: pid for pid, members in phase_list for lid in members}
  # Spread the lectures over tiers 2 to 5; tier 1 is for assumed knowledge.
  tiers = [2 + i * 4 // lectures for i in range(lectures)]

  index, stubs, concepts = [], [], []
  for i, lid in enumerate(ids):
    shared = {
        'lecture_id': lid,
        'phase_id': phase_of[lid],
        'title': f'TODO: title of {lid}',
        'expected_tier': tiers[i],
        'duration_min': minutes,
        'status': 'roadmap',
        'summary': 'TODO: what the learner can do after this lecture.',
        'teaches': [concept_ids[i]],
        'previews': [],
        'reviews': concept_ids[max(0, i - 1):i],
        'assumes': concept_ids[max(0, i - 1):i],
    }
    index.append({**shared, 'file': f'lectures/{lid}.json'})
    stubs.append({
        'schema_version': 1,
        **shared,
        'objectives': ['TODO: one measurable objective.'],
        'builds_on': {
            'lecture_ids': ids[max(0, i - 1):i],
            'math': 'TODO',
            'mental_model': 'TODO',
            'codebase': 'TODO',
        },
        'lab': {'title': 'TODO', 'deliverable': 'TODO'},
    })
    concepts.append(_concept(lid, tiers[i], concept_ids[max(0, i - 1):i],
                             concept_ids[i + 1:i + 2]))

  tier_list = [{'tier': n, 'name': name, 'description': text}
               for n, (name, text) in enumerate(TIERS, 1)]
  hours = lectures * minutes // 60
  _write(dest / 'course.json', {
      'schema_version': 1,
      'course_id': course_id,
      'version': '0.1.0',
      'title': title,
      'subtitle': 'TODO: one line on what makes this course different',
      'description_md': 'TODO: who it is for and what they will build.',
      'language': example['language'],
      'text_format': example['text_format'],
      'total_lectures': lectures,
      'lecture_duration_min': minutes,
      'core_hours': hours,
      'tiers': tier_list,
      'phases': [{
          'phase_id': pid,
          'title': f'TODO: title of {pid}',
          'summary': 'TODO',
          'outcome': 'TODO: what the learner has built by the end.',
          'lecture_ids': members,
      } for pid, members in phase_list],
      'lectures': index,
      'files': {
          'concept_graph': 'concept_graph.json',
          'source_catalog': 'source_catalog.json',
          'lectures': {},
          'roadmap': 'lectures/roadmap.json',
          'schemas': 'schemas/',
      },
      'source_catalog': {'file': 'source_catalog.json'},
      'gap_policy': example['gap_policy'],
  })
  _write(dest / 'concept_graph.json', {
      'schema_version': 1, 'course_id': course_id, 'version': '0.1.0',
      'tiers': tier_list, 'concepts': concepts, 'propositions': [],
  })
  _write(dest / 'lectures/roadmap.json', {
      'schema_version': 1, 'course_id': course_id, 'lectures': stubs,
  })
  _write(dest / 'source_catalog.json', {
      'schema_version': 1, 'course_id': course_id, 'sources': [],
  })
  _write(dest / 'README.md', README.format(
      title=title, course_id=course_id, count=lectures, hours=hours))
  _write(dest / 'COPYRIGHT.md', COPYRIGHT)
  for rel in COPIED:
    (dest / rel).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / rel, dest / rel)
  shutil.copytree(ROOT / 'schemas', dest / 'schemas')


def main():
  parser = argparse.ArgumentParser(
      description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
  parser.add_argument('dest', type=Path, help='new folder; must not hold files')
  parser.add_argument('--title', required=True)
  parser.add_argument('--id', help='course id (default: the folder name)')
  parser.add_argument('--lectures', type=int, default=24)
  parser.add_argument('--phases', type=int,
                      help='default: one phase for every four lectures')
  args = parser.parse_args()
  dest = args.dest.resolve()
  course_id = args.id or dest.name
  phases = args.phases or -(-args.lectures // 4)
  if not SLUG.fullmatch(course_id):
    parser.error(f'id {course_id!r} must be 2 to 49 lowercase letters, digits '
                 'or dashes; set it with --id')
  if not 1 <= args.lectures <= 99:
    parser.error('--lectures must be between 1 and 99')
  if not 1 <= phases <= args.lectures:
    parser.error('--phases must be between 1 and the number of lectures')
  if dest.exists() and (not dest.is_dir()
                        or any(p.name != '.git' for p in dest.iterdir())):
    parser.error(f'{dest} already has files in it')
  create(dest, course_id, args.title, args.lectures, phases)
  print(f'Created {course_id} in {dest}\n'
        f'Next: cd {dest} && python tools/validate_course.py')


if __name__ == '__main__':
  sys.exit(main())
