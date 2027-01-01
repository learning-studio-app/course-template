#!/usr/bin/env python3
"""Checks a Learning Studio course repository before it is published.

  python tools/validate_course.py              structure, references, sources
  python tools/validate_course.py --release    also refuse TODOs and warnings
  python tools/validate_course.py --labs       also run every bundled lab

Errors are things that break a learner's course or its published contract.
Warnings are authoring conventions worth a look. Exit status is 1 when there is
anything to fix. Nothing is written and no network access is needed, so a passing
run does not prove that a cited URL is still live.
"""

import argparse
import ast
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from graphlib import CycleError, TopologicalSorter
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit
from xml.etree import ElementTree

from jsonschema import Draft202012Validator

MAX_FILES = 4000
MAX_BYTES = 512 * 1024 * 1024
MAX_MEDIA_BYTES = 32 * 1024 * 1024
IGNORED_DIRS = {'.git', '__pycache__', '.pytest_cache', '.venv', 'venv'}
LAB_FILES = {
    'README.md', 'exercises.py', 'solutions.py', 'lab_test.py',
    'requirements.txt',
}
LAB_FIELDS = (
    'starter_file', 'test_file', 'test_class', 'test_command',
    'test_command_cwd',
)
INDEX_FIELDS = (
    'title', 'phase_id', 'expected_tier', 'duration_min', 'teaches',
    'previews', 'reviews', 'assumes',
)
# These three patterns match what the Learning Studio plugin enforces.
MEDIA_FILE = re.compile(r'lecture_[0-9]{2}/[A-Za-z0-9_-]+\.(mp4|png|jpg|webp)')
TEST_COMMAND = re.compile(
    r'(?:LAB_STARTER=1 )?python3? -m pytest [A-Za-z0-9_./:-]+')
YOUTUBE_ID = re.compile(r'[A-Za-z0-9_-]{11}')
CODE = re.compile(r'```.*?```|`[^`\n]*`', re.DOTALL)
LATEX = re.compile(r'\$\$|\\(?:frac|sum|sqrt|begin|mathbb|cdot|partial|left)\b')
HTML = re.compile(r'</?(?:a|b|br|div|em|i|img|p|script|span|sub|sup|table)'
                  r'(?:\s+[a-z-]+=[^>]*|\s*/?)>', re.IGNORECASE)


class Report:

  def __init__(self):
    self.errors = []
    self.warnings = []

  def error(self, where, message):
    self.errors.append(f'{where}: {message}')

  def warn(self, where, message):
    self.warnings.append(f'{where}: {message}')

  def check(self, ok, where, message):
    if not ok:
      self.error(where, message)


def _unique_keys(pairs):
  out = {}
  for key, value in pairs:
    if key in out:
      raise ValueError(f'duplicate key {key!r}')
    out[key] = value
  return out


def _load(root, rel, report):
  try:
    text = (root / rel).read_text(encoding='utf-8')
    return json.loads(text, object_pairs_hook=_unique_keys)
  except FileNotFoundError:
    report.error(rel, 'file is missing')
  except ValueError as e:
    report.error(rel, f'invalid JSON ({e})')
  return None


def _schema(root, name, data, where, report):
  """Validates data and returns whether it is safe to inspect further."""
  schema = _load(root, f'schemas/{name}.schema.json', report)
  if schema is None:
    return False
  found = sorted(
      Draft202012Validator(schema).iter_errors(data),
      key=lambda e: [str(p) for p in e.absolute_path],
  )
  for e in found:
    path = '.'.join(str(p) for p in e.absolute_path)
    report.error(where, f'schema: {path or "(root)"}: {e.message[:200]}')
  return not found


def _href(url):
  """Normalizes the one difference that matters here, a bare-host slash."""
  parts = urlsplit(url)
  if parts.scheme == 'https' and parts.netloc and not parts.path:
    return parts._replace(path='/').geturl()
  return url


def _strings(value, path=''):
  if isinstance(value, str):
    yield path, value
  elif isinstance(value, dict):
    for k, v in value.items():
      yield from _strings(v, f'{path}.{k}' if path else k)
  elif isinstance(value, list):
    for i, v in enumerate(value):
      yield from _strings(v, f'{path}[{i}]')


def _duplicates(values):
  return sorted(str(v) for v, n in Counter(values).items() if n > 1)


def _check_text(data, where, report):
  for path, text in _strings(data):
    if 'TODO' in text:
      report.warn(where, f'{path} still contains a TODO')
    prose = CODE.sub('', text)
    if LATEX.search(prose):
      report.error(where, f'{path} contains LaTeX; use Unicode math')
    if HTML.search(prose):
      report.error(where, f'{path} contains raw HTML')


def check_tree(root, report):
  files = size = 0
  for folder, dirs, names in os.walk(root):
    base = Path(folder)
    for name in dirs + names:
      if (base / name).is_symlink():
        report.error(str((base / name).relative_to(root)),
                     'symlinks are refused when a course is mounted')
    dirs[:] = [d for d in dirs if d not in IGNORED_DIRS]
    files += len(names)
    size += sum((base / n).lstat().st_size for n in names)
  report.check(not (root / '.gitmodules').exists(), '.gitmodules',
               'nested submodules are refused when a course is mounted')
  report.check(files <= MAX_FILES, '(tree)', f'{files} files; limit {MAX_FILES}')
  report.check(size <= MAX_BYTES, '(tree)', f'{size} bytes; limit {MAX_BYTES}')
  for name in ('README.md', 'COPYRIGHT.md'):
    report.check((root / name).is_file(), name, 'file is missing')
  if not (root / 'LICENSE').is_file():
    report.warn('LICENSE', 'choose a license before publishing')
  for name in ('README.md', 'COPYRIGHT.md'):
    path = root / name
    if path.is_file() and 'TODO' in path.read_text(encoding='utf-8'):
      report.warn(name, 'still contains a TODO')


def check_course(course, report):
  where = 'course.json'
  ids = [l['lecture_id'] for l in course['lectures']]
  for dup in _duplicates(ids):
    report.error(where, f'lecture {dup} is listed twice')
  expected = [f'L{i:02d}' for i in range(1, len(ids) + 1)]
  report.check(ids == expected, where,
               'lectures must be numbered L01, L02, … in order without gaps')
  if 'total_lectures' in course:
    report.check(course['total_lectures'] == len(ids), where,
                 f'total_lectures is {course["total_lectures"]}, '
                 f'but {len(ids)} are listed')
  if 'core_hours' in course:
    minutes = sum(l['duration_min'] for l in course['lectures'])
    report.check(course['core_hours'] * 60 == minutes, where,
                 f'core_hours is {course["core_hours"]}, '
                 f'but the lectures add up to {minutes / 60:g} hours')
  in_phases = [(i, p['phase_id']) for p in course['phases']
               for i in p['lecture_ids']]
  report.check([i for i, _ in in_phases] == ids, where,
               'phases must list every lecture once, in course order')
  phase_of = dict(in_phases)
  for l in course['lectures']:
    report.check(phase_of.get(l['lecture_id']) == l['phase_id'], where,
                 f'{l["lecture_id"]}.phase_id disagrees with phases[]')
  listed = course.get('files', {}).get('lectures', {})
  for l in course['lectures']:
    if l['status'] == 'full' and l['lecture_id'] in listed:
      report.check(listed[l['lecture_id']] == l['file'], where,
                   f'files.lectures.{l["lecture_id"]} disagrees with its file')
  for extra in sorted(set(listed) - set(ids)):
    report.error(where, f'files.lectures lists unknown lecture {extra}')


def check_graph(course, graph, report):
  where = 'concept_graph.json'
  concepts = {c['concept_id']: c for c in graph['concepts']}
  for dup in _duplicates(c['concept_id'] for c in graph['concepts']):
    report.error(where, f'concept {dup} is defined twice')
  for dup in _duplicates(q['quiz_id'] for c in graph['concepts']
                         for q in c['remedial_pop_questions']):
    report.error(where, f'quiz {dup} is defined twice')
  order = {l['lecture_id']: i for i, l in enumerate(course['lectures'])}
  lectures = {l['lecture_id']: l for l in course['lectures']}
  for cid, c in concepts.items():
    for p in c['prerequisites']:
      if p not in concepts:
        report.error(where, f'{cid} has unknown prerequisite {p}')
      elif cid not in concepts[p]['dependents']:
        report.error(where, f'{p}.dependents is missing {cid}')
    for d in c['dependents']:
      if d not in concepts:
        report.error(where, f'{cid} has unknown dependent {d}')
      elif cid not in concepts[d]['prerequisites']:
        report.error(where, f'{d}.prerequisites is missing {cid}')
    report.check(len(c['prerequisites']) <= 32, where,
                 f'{cid} has more than 32 prerequisites')
    home = c['taught_in']
    if home is not None:
      if home not in lectures:
        report.error(where, f'{cid}.taught_in names unknown lecture {home}')
      elif cid not in lectures[home]['teaches']:
        report.error(where, f'{cid}.taught_in is {home}, '
                            f'but {home}.teaches does not list it')
    for q in c['remedial_pop_questions']:
      _check_mcq(q, concepts, where, report)
  _check_acyclic({k: c['prerequisites'] for k, c in concepts.items()},
                 'prerequisites', where, report)

  for l in course['lectures']:
    lid = l['lecture_id']
    for field in ('teaches', 'previews', 'reviews', 'assumes'):
      for cid in l[field]:
        if cid not in concepts:
          report.error('course.json', f'{lid}.{field} has unknown concept {cid}')
    for cid in l['teaches']:
      c = concepts.get(cid)
      if c is None:
        continue
      report.check(c['taught_in'] == lid, where,
                   f'{lid} teaches {cid}, but its taught_in is {c["taught_in"]}')
      for p in c['prerequisites']:
        home = concepts.get(p, {}).get('taught_in')
        if home in order and order[home] > order[lid] and p not in l['previews']:
          report.error(where, f'{lid} teaches {cid} before its prerequisite '
                              f'{p} ({home}); reorder or preview it')

  props = graph.get('propositions', [])
  by_id = {p['proposition_id']: p for p in props}
  for dup in _duplicates(p['proposition_id'] for p in props):
    report.error(where, f'proposition {dup} is defined twice')
  for pid, p in by_id.items():
    report.check(p['concept_id'] in concepts, where,
                 f'{pid} has unknown concept {p["concept_id"]}')
    for premise in p['premises']:
      report.check(premise in by_id, where, f'{pid} has unknown premise {premise}')
    home = p.get('taught_in')
    report.check(home is None or home in lectures, where,
                 f'{pid}.taught_in names unknown lecture {home}')
  _check_acyclic({k: p['premises'] for k, p in by_id.items()}, 'premises',
                 where, report)
  covered = {p['concept_id'] for p in props}
  for l in course['lectures']:
    if l['status'] == 'full':
      for cid in sorted(set(l['teaches']) - covered):
        report.warn(where, f'{cid} is taught in {l["lecture_id"]} '
                           'but has no cited proposition')


def _check_acyclic(edges, label, where, report):
  known = {k: [v for v in vs if v in edges] for k, vs in edges.items()}
  try:
    TopologicalSorter(known).prepare()
  except CycleError as e:
    report.error(where, f'{label} form a cycle: {" → ".join(e.args[1])}')


def _check_mcq(q, concepts, where, report):
  qid = q['quiz_id']
  report.check(q['answer_index'] < len(q['choices']), where,
               f'{qid}.answer_index is out of range')
  report.check(len(set(q['choices'])) == len(q['choices']), where,
               f'{qid} has duplicate choices')
  for cid in q['concept_ids']:
    report.check(cid in concepts, where, f'{qid} has unknown concept {cid}')


def check_lecture(root, course, entry, lecture, graph, report):
  lid = entry['lecture_id']
  where = entry['file']
  concepts = {c['concept_id'] for c in graph['concepts']}
  props = {p['proposition_id'] for p in graph.get('propositions', [])}
  report.check(lecture['lecture_id'] == lid, where,
               f'lecture_id is {lecture["lecture_id"]}, expected {lid}')
  report.check(lecture.get('course_id', course['course_id'])
               == course['course_id'], where,
               'course_id disagrees with course.json')
  for field in INDEX_FIELDS:
    if field in lecture:
      report.check(lecture[field] == entry[field], where,
                   f'{field} disagrees with course.json')

  # Timeline.
  clock = 0
  for i, s in enumerate(lecture['segments'], 1):
    sid = s['segment_id']
    report.check(s['order'] == i, where, f'{sid}.order is {s["order"]}, expected {i}')
    report.check(s['start_min'] == clock, where,
                 f'{sid} starts at {s["start_min"]} min, expected {clock}')
    clock += s['duration_min']
  report.check(clock == lecture['duration_min'], where,
               f'segments add up to {clock} min, not {lecture["duration_min"]}')
  if 'time_budget_min' in lecture:
    spent = Counter()
    for s in lecture['segments']:
      spent[s['kind']] += s['duration_min']
    report.check(lecture['time_budget_min'] == dict(spent), where,
                 f'time_budget_min should be {json.dumps(dict(sorted(spent.items())))}')

  # Local ids and the references to them.
  def ids(field, key):
    values = [x[key] for x in lecture[field]]
    for dup in _duplicates(values):
      report.error(where, f'{key} {dup} is used twice')
    return set(values)

  objectives = ids('objectives', 'objective_id')
  segments = ids('segments', 'segment_id')
  media = ids('media', 'media_id')
  resources = ids('resources', 'resource_id')
  exercises = ids('exercises', 'exercise_id')
  quizzes = ids('quizzes', 'quiz_id')

  def refs(owner, field, values, known):
    for v in values:
      report.check(v in known, where, f'{owner}.{field} has unknown id {v}')

  shown = {'media_id': set(), 'exercise_id': set(), 'quiz_ids': set()}
  needs = {'video': 'media_id', 'manim': 'media_id', 'diagram': 'media_id',
           'exercise': 'exercise_id', 'quiz': 'quiz_ids', 'paper': 'excerpt_md',
           'reading': 'body_md', 'break': 'body_md', 'recap': 'body_md'}
  for s in lecture['segments']:
    sid, content = s['segment_id'], s['content']
    report.check(bool(content.get(needs[s['kind']])), where,
                 f'{sid} is a {s["kind"]} segment without content.{needs[s["kind"]]}')
    refs(sid, 'objective_ids', s['objective_ids'], objectives)
    refs(sid, 'concept_ids', s['concept_ids'], concepts)
    refs(sid, 'proposition_ids', s.get('proposition_ids', []), props)
    for key, known in (('media_id', media), ('exercise_id', exercises),
                       ('resource_id', resources)):
      if content.get(key):
        refs(sid, key, [content[key]], known)
        shown.setdefault(key, set()).add(content[key])
    refs(sid, 'quiz_ids', content.get('quiz_ids', []), quizzes)
    refs(sid, 'resource_ids', content.get('resource_ids', []), resources)
    shown['quiz_ids'].update(content.get('quiz_ids', []))
  for label, known, used in (('exercise', exercises, shown['exercise_id']),
                             ('quiz', quizzes, shown['quiz_ids'])):
    for missing in sorted(known - used):
      report.warn(where, f'{label} {missing} is not shown in any segment')

  for o in lecture['objectives']:
    refs(o['objective_id'], 'concept_ids', o['concept_ids'], concepts)
  for q in lecture['quizzes']:
    _check_mcq(q, concepts, where, report)
    refs(q['quiz_id'], 'objective_ids', q.get('objective_ids', []), objectives)
    if q.get('segment_id'):
      refs(q['quiz_id'], 'segment_id', [q['segment_id']], segments)
    words = len(q['explanation'].split())
    if words > 45:
      report.warn(where, f'{q["quiz_id"]}.explanation has {words} words; aim for 45')
  if 'quiz_bands' in lecture:
    bands = dict(Counter(q['band'] for q in lecture['quizzes']))
    got = {k: v for k, v in lecture['quiz_bands'].items() if v}
    report.check(got == bands, where, f'quiz_bands should be {json.dumps(bands)}')

  # Authoring conventions for a full two-hour lecture.
  if lecture['duration_min'] == 120:
    gates = sum('prediction' in s for s in lecture['segments'])
    if not 2 <= gates <= 3:
      report.warn(where, f'{gates} prediction gates; aim for 2 or 3')
    if len(quizzes) != 10:
      report.warn(where, f'{len(quizzes)} quiz questions; aim for 10')
    if len(exercises) != 4:
      report.warn(where, f'{len(exercises)} exercises; aim for 4')
  answers = Counter(q['answer_index'] for q in lecture['quizzes'])
  if len(quizzes) >= 8 and max(answers.values()) > len(quizzes) / 2:
    report.warn(where, 'over half the quiz answers share one position')

  for m in lecture['media']:
    mid, rel = m['media_id'], m.get('file')
    if m['kind'] == 'youtube':
      report.check(bool(YOUTUBE_ID.fullmatch(m.get('youtube_id') or '')), where,
                   f'{mid} needs an 11-character youtube_id')
    elif not rel:
      report.error(where, f'{mid} is a {m["kind"]} without a file')
    if rel:
      path = root / 'media' / rel
      if not MEDIA_FILE.fullmatch(rel):
        report.error(where, f'{mid}.file must look like lecture_NN/name.png')
      elif not path.is_file():
        report.error(where, f'{mid}: media/{rel} does not exist')
      elif not 0 < path.stat().st_size <= MAX_MEDIA_BYTES:
        report.error(where, f'{mid}: media/{rel} is empty or over 32 MiB')
      elif 'bytes' in m:
        report.check(m['bytes'] == path.stat().st_size, where,
                     f'{mid}.bytes should be {path.stat().st_size}')
  for e in lecture['exercises']:
    refs(e['exercise_id'], 'objective_ids', e['objective_ids'], objectives)
    refs(e['exercise_id'], 'concept_ids', e.get('concept_ids', []), concepts)
    _check_exercise(root, lid, e, where, report)


def _definitions(path):
  tree = ast.parse(path.read_text(encoding='utf-8'))
  return {n.name for n in ast.walk(tree)
          if isinstance(n, (ast.FunctionDef, ast.ClassDef))}


def _check_exercise(root, lid, e, where, report):
  eid = e['exercise_id']
  status = e.get('starter_status')
  if status == 'guided_spec':
    for field in LAB_FIELDS:
      report.check(field in e and e[field] is None, where,
                   f'{eid}.{field} must be null for a guided_spec')
    report.check(bool(e.get('done_when_md')), where,
                 f'{eid} needs a concrete done_when_md self-check')
    return
  if status != 'bundled_runnable':
    report.error(where, f'{eid}.starter_status must be '
                        'bundled_runnable or guided_spec')
    return
  lab = f'labs/lecture_{lid[1:]}'
  expected = {
      'starter_file': f'{lab}/exercises.py',
      'test_file': f'{lab}/lab_test.py',
      'test_command_cwd': lab,
  }
  for field, value in expected.items():
    report.check(e.get(field) == value, where, f'{eid}.{field} must be {value}')
  command = e.get('test_command') or ''
  report.check(bool(TEST_COMMAND.fullmatch(command)), where,
               f'{eid}.test_command must be LAB_STARTER=1 python -m pytest <target>')
  if not all((root / lab / name).is_file() for name in LAB_FILES):
    return  # check_labs reports the missing files.
  try:
    tests = _definitions(root / lab / 'lab_test.py')
    starter = _definitions(root / lab / 'exercises.py')
    solution = _definitions(root / lab / 'solutions.py')
  except SyntaxError as error:
    report.error(lab, f'{Path(error.filename or "file").name} does not parse: {error}')
    return
  report.check(e.get('test_class') in tests, where,
               f'{eid}.test_class {e.get("test_class")} is not in {lab}/lab_test.py')
  target = command.partition('::')[2].split('::')[0]
  report.check(not target or target in tests, where,
               f'{eid}.test_command names unknown test class {target}')
  for name in e['functions'] + e.get('stretch_functions', []):
    short = name.split('.')[0].split('(')[0]
    for label, found in (('exercises.py', starter), ('solutions.py', solution)):
      report.check(short in found, where, f'{eid}: {short} is not in {lab}/{label}')


def check_labs(root, course, lectures, report):
  labs = root / 'labs'
  used = {f'lecture_{lid[1:]}' for lid, l in lectures.items()
          if any(e.get('starter_status') == 'bundled_runnable'
                 for e in l['exercises'])}
  present = {p.name for p in labs.iterdir()
             if p.is_dir() and p.name not in IGNORED_DIRS} if labs.is_dir() else set()
  for name in sorted(used - present):
    report.error(f'labs/{name}', 'folder is missing')
  for name in sorted(present - used):
    report.warn(f'labs/{name}', 'no exercise uses this folder')
  for name in sorted(present):
    files = {p.name for p in (labs / name).iterdir() if p.name not in IGNORED_DIRS}
    if files != LAB_FILES:
      report.error(f'labs/{name}', 'must contain exactly '
                                   f'{", ".join(sorted(LAB_FILES))}; '
                                   f'found {", ".join(sorted(files)) or "nothing"}')
  declared = course.get('labs')
  if declared:
    for status in ('bundled_runnable', 'guided_spec'):
      actual = sorted(lid for lid, l in lectures.items() if any(
          e.get('starter_status') == status for e in l['exercises']))
      report.check(sorted(declared.get(status, [])) == actual, 'course.json',
                   f'labs.{status} should be {json.dumps(actual)}')
  served = {m['file'] for l in lectures.values() for m in l['media'] if m.get('file')}
  media = root / 'media'
  if media.is_dir():
    for path in sorted(media.rglob('*')):
      rel = path.relative_to(media).as_posix()
      if path.is_file() and path.name != '.gitkeep' and rel not in served:
        report.warn(f'media/{rel}', 'no lecture uses this file')


def check_sources(root, course, graph, lectures, sources, report):
  where = 'source_catalog.json'
  entries = sources['sources']
  for dup in _duplicates(_href(s['url']) for s in entries):
    report.error(where, f'{dup} is listed twice')
  for dup in _duplicates(s['source_id'] for s in entries if 'source_id' in s):
    report.error(where, f'source_id {dup} is used twice')
  known = {_href(s['url']): s for s in entries}
  source_ids = {s.get('source_id') for s in entries}
  used = {}

  def cite(owner, url, context):
    if not url:
      return
    url = _href(url)
    if url not in known:
      report.error(where, f'{context} cites {url}, which is not listed')
    used.setdefault(url, set()).add(owner)

  for lid, l in lectures.items():
    for kind, key in (('resources', 'resource_id'), ('media', 'media_id')):
      for item in l[kind]:
        cite(lid, item.get('url'), item[key])
  for c in graph['concepts']:
    for r in c['remedial_resources']:
      cite('concept_graph', r['url'], c['concept_id'])
  for p in graph.get('propositions', []):
    for citation in p['citations']:
      cite('concept_graph', citation.get('url'), p['proposition_id'])
      sid = citation.get('source_id')
      report.check(sid is None or sid in source_ids, where,
                   f'{p["proposition_id"]} cites unknown source_id {sid}')
  for url, s in known.items():
    if 'used_in' in s:
      # Roadmap stubs may name sources before their lecture is written.
      written = {u for u in s['used_in'] if u == 'concept_graph' or u in lectures}
      report.check(written == used.get(url, set()), where,
                   f'{url}: used_in should be {json.dumps(sorted(used.get(url, [])))}')
  counts = {'total': len(entries), 'used_by_course': len(set(used) & set(known))}
  kinds = Counter(s['kind'] for s in entries)
  for kind in ('book', 'doc', 'paper', 'playlist', 'repo', 'video'):
    counts[kind] = kinds[kind]
  for owner, got in ((where, sources.get('counts')),
                     ('course.json', course.get('source_catalog', {}).get('counts'))):
    if got is not None:
      report.check(got == counts, owner, f'source counts should be {json.dumps(counts)}')
  notice = root / 'COPYRIGHT.md'
  if notice.is_file():
    text = notice.read_text(encoding='utf-8')
    for url in sorted(set(used) & set(known)):
      if known[url]['url'] not in text:
        report.warn('COPYRIGHT.md', f'does not declare {url}')


def _run_lab(source, classes):
  """Returns the problems found in one lab folder."""
  problems = []
  with tempfile.TemporaryDirectory() as tmp:
    # A copy proves that the folder works on its own, as learners get it.
    lab = Path(tmp) / source.name
    shutil.copytree(source, lab, ignore=shutil.ignore_patterns(*IGNORED_DIRS))
    results = Path(tmp) / 'starter.xml'

    def pytest(**env):
      base = {k: v for k, v in os.environ.items() if k != 'LAB_STARTER'}
      done = subprocess.run(
          [sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider',
           f'--junitxml={results}', 'lab_test.py'],
          cwd=lab, env={**base, **env}, capture_output=True, text=True, check=False)
      return done.returncode, (done.stdout + done.stderr)[-1500:]

    code, output = pytest()
    if code:
      problems.append(f'the reference solution fails its tests\n{output}')
    results.unlink(missing_ok=True)
    code, output = pytest(LAB_STARTER='1')
    if code not in (0, 1) or not results.is_file():
      return problems + [f'the starter does not load cleanly\n{output}']
    unfinished = set()
    for case in ElementTree.parse(results).iter('testcase'):
      text = ''.join(ElementTree.tostring(c, encoding='unicode') for c in case)
      # A test may check how a stub is wrapped before calling it, so a plain
      # assertion counts too. Anything else means the starter itself is broken.
      if 'NotImplementedError' in text or 'AssertionError' in text:
        unfinished.add(case.get('classname', '').split('.')[-1])
    for name in sorted(classes - unfinished):
      problems.append(f'{name} passes on the unfinished starter, or fails '
                      'for a reason other than an unfinished function')
  return problems


def run_labs(root, lectures, report):
  """Solutions must pass; each core test class must fail on the starter."""
  jobs = []
  # Labs are independent, so run a few at a time.
  with ThreadPoolExecutor(max(1, (os.cpu_count() or 2) // 2)) as pool:
    for lid, lecture in lectures.items():
      classes = {e['test_class'] for e in lecture['exercises']
                 if e.get('starter_status') == 'bundled_runnable'}
      source = root / 'labs' / f'lecture_{lid[1:]}'
      if classes and source.is_dir():
        jobs.append((source.name, pool.submit(_run_lab, source, classes)))
  for name, job in jobs:
    problems = job.result()
    for problem in problems:
      report.error(f'labs/{name}', problem)
    print(f'labs/{name}: {"FAILED" if problems else "OK"}')


def validate(root, labs=False):
  report = Report()
  check_tree(root, report)
  course = _load(root, 'course.json', report)
  if course is None or not _schema(root, 'course', course, 'course.json', report):
    return report
  files = course.get('files', {})
  graph_file = files.get('concept_graph', 'concept_graph.json')
  source_file = files.get('source_catalog', 'source_catalog.json')
  graph = _load(root, graph_file, report)
  sources = _load(root, source_file, report)
  if graph is None or sources is None:
    return report
  graph_ok = _schema(root, 'concept_graph', graph, graph_file, report)
  sources_ok = _schema(root, 'source_catalog', sources, source_file, report)
  if not (graph_ok and sources_ok):
    return report
  for name, data in ((graph_file, graph), (source_file, sources)):
    report.check(data.get('course_id', course['course_id']) == course['course_id'],
                 name, 'course_id disagrees with course.json')
  check_course(course, report)
  check_graph(course, graph, report)
  _check_text({k: v for k, v in course.items() if k != 'gap_policy'},
              'course.json', report)
  _check_text(graph, graph_file, report)

  planned = {l['lecture_id'] for l in course['lectures'] if l['status'] == 'roadmap'}
  roadmap_file = files.get('roadmap')
  if planned or roadmap_file:
    roadmap_file = roadmap_file or 'lectures/roadmap.json'
    roadmap = _load(root, roadmap_file, report)
    if roadmap and _schema(root, 'roadmap', roadmap, roadmap_file, report):
      stubs = {s['lecture_id'] for s in roadmap['lectures']}
      for lid in sorted(planned - stubs):
        report.error(roadmap_file, f'{lid} has status roadmap but no stub')
      if roadmap.get('status') != 'archival':
        for lid in sorted(stubs - planned):
          report.error(roadmap_file, f'{lid} has a stub but is not a roadmap lecture')
        _check_text(roadmap, roadmap_file, report)

  lectures = {}
  for entry in course['lectures']:
    if entry['status'] != 'full':
      continue
    lecture = _load(root, entry['file'], report)
    if lecture and _schema(root, 'lecture', lecture, entry['file'], report):
      check_lecture(root, course, entry, lecture, graph, report)
      _check_text(lecture, entry['file'], report)
      lectures[entry['lecture_id']] = lecture
  full = sum(l['status'] == 'full' for l in course['lectures'])
  if len(lectures) == full:
    check_labs(root, course, lectures, report)
    check_sources(root, course, graph, lectures, sources, report)
  if labs:
    run_labs(root, lectures, report)
  print(f'{course["course_id"]} {course["version"]}: {full} full and '
        f'{len(planned)} roadmap lectures, {len(graph["concepts"])} concepts, '
        f'{len(graph.get("propositions", []))} propositions, '
        f'{len(sources["sources"])} sources')
  return report


def main():
  parser = argparse.ArgumentParser(
      description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
  parser.add_argument('root', nargs='?', type=Path,
                      default=Path(__file__).resolve().parent.parent,
                      help='course folder (default: this repository)')
  parser.add_argument('--release', action='store_true',
                      help='treat warnings, including leftover TODOs, as errors')
  parser.add_argument('--labs', action='store_true',
                      help='run every bundled lab; needs its requirements')
  args = parser.parse_args()
  report = validate(args.root.resolve(), labs=args.labs)
  for w in report.warnings:
    print(f'warning  {w}')
  for e in report.errors:
    print(f'ERROR    {e}')
  failed = bool(report.errors or (args.release and report.warnings))
  print(f'{len(report.errors)} errors, {len(report.warnings)} warnings: '
        f'{"not ready" if failed else "OK"}')
  return int(failed)


if __name__ == '__main__':
  sys.exit(main())
