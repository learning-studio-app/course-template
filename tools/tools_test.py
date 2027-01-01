"""Tests for the template's tools. Generated courses do not get this file."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import catalog_entry
import new_course
import validate_course

ROOT = Path(__file__).resolve().parent.parent


def set_at(*path, value):
  def change(data):
    for key in path[:-1]:
      data = data[key]
    data[path[-1]] = value
  return change


# (file, change, text the checker must print). Each breaks one promise.
L01 = 'lectures/L01.json'
GRAPH = 'concept_graph.json'
BREAKS = {
    'gap in the timeline': (
        L01, set_at('segments', 3, 'start_min', value=14), 'L01.S04 starts at'),
    'unknown quiz': (
        L01, set_at('segments', 4, 'content', 'quiz_ids', value=['L01.Q99']),
        'unknown id L01.Q99'),
    'answer out of range': (
        L01, set_at('quizzes', 0, 'answer_index', value=4), 'out of range'),
    'index drift': (
        L01, set_at('title', value='Other'), 'title disagrees'),
    'missing media': (
        L01, set_at('media', 0, 'file', value='lecture_01/nope.png'),
        'does not exist'),
    'unsafe command': (
        L01, set_at('exercises', 0, 'test_command', value='pytest; rm -rf x'),
        'test_command must be'),
    'unknown test class': (
        L01, set_at('exercises', 0, 'test_class', value='NopeTest'),
        'NopeTest is not in'),
    'guided spec with files': (
        L01, set_at('exercises', 0, 'starter_status', value='guided_spec'),
        'must be null'),
    'unlisted source': (
        L01, set_at('resources', 0, 'url', value='https://example.org/x'),
        'which is not listed'),
    'LaTeX': (
        L01, set_at('summary', value=r'\frac{1}{2}'), 'contains LaTeX'),
    'HTML': (
        L01, set_at('summary', value='<b>bold</b>'), 'contains raw HTML'),
    'one-way edge': (
        GRAPH, set_at('concepts', 0, 'dependents', value=[]),
        'dependents is missing'),
    'cycle of premises': (
        GRAPH, set_at('propositions', 0, 'premises',
                      value=['P-search.lower_upper_split']), 'form a cycle'),
    'schema error': (
        'course.json', set_at('lectures', 0, 'status', value='done'),
        'schema: lectures.0.status'),
    'wrong total': (
        'course.json', set_at('total_lectures', value=3), 'total_lectures is 3'),
}


class TemplateTest(unittest.TestCase):

  def setUp(self):
    folder = tempfile.TemporaryDirectory()
    self.addCleanup(folder.cleanup)
    self.tmp = Path(folder.name)

  def copy(self):
    dest = self.tmp / 'course'
    shutil.rmtree(dest, ignore_errors=True)
    shutil.copytree(ROOT, dest, ignore=shutil.ignore_patterns(
        '.git', *validate_course.IGNORED_DIRS))
    return dest

  def test_example_is_ready_to_release(self):
    report = validate_course.validate(ROOT)
    self.assertEqual(([], []), (report.errors, report.warnings))

  def test_each_broken_promise_is_reported(self):
    for name, (rel, change, expected) in BREAKS.items():
      with self.subTest(name):
        path = self.copy() / rel
        data = json.loads(path.read_text(encoding='utf-8'))
        change(data)
        path.write_text(json.dumps(data), encoding='utf-8')
        errors = '\n'.join(validate_course.validate(self.tmp / 'course').errors)
        self.assertIn(expected, errors)

  def test_math_brackets_are_not_html(self):
    for math in ('dS = P · (dP − <P, dP>)', 'a < b and b > c', 'f<T>'):
      self.assertIsNone(validate_course.HTML.search(math), math)
    for tag in ('<br>', '<br/>', '</p>', '<a href="https://example.org">'):
      self.assertIsNotNone(validate_course.HTML.search(tag), tag)

  def test_labs_catch_bad_solutions_and_finished_starters(self):
    lab = self.copy() / 'labs/lecture_01'
    classes = {'TraceTest', 'MidpointTest'}
    self.assertEqual([], validate_course._run_lab(lab, classes))
    solution = (lab / 'solutions.py').read_text(encoding='utf-8')
    (lab / 'exercises.py').write_text(solution, encoding='utf-8')
    (lab / 'solutions.py').write_text(
        solution.replace('lo = mid + 1', 'lo = mid + 2'), encoding='utf-8')
    problems = '\n'.join(validate_course._run_lab(lab, classes))
    self.assertIn('reference solution fails', problems)
    self.assertIn('TraceTest passes on the unfinished starter', problems)

  def test_new_courses_are_valid_apart_from_todos(self):
    for lectures, phases in ((1, 1), (7, 3), (24, 6), (99, 25)):
      with self.subTest(lectures=lectures):
        dest = self.tmp / f'course-{lectures}'
        new_course.create(dest, dest.name, 'A "quoted" title', lectures, phases)
        report = validate_course.validate(dest)
        self.assertEqual([], report.errors)
        self.assertIn('LICENSE: choose a license before publishing',
                      report.warnings)
        self.assertTrue(any('TODO' in w for w in report.warnings))

  def test_new_course_never_overwrites(self):
    (self.tmp / 'keep.txt').write_text('mine')
    done = subprocess.run(
        [sys.executable, ROOT / 'tools/new_course.py', self.tmp, '--id', 'x1',
         '--title', 'X'], capture_output=True, text=True, check=False)
    self.assertEqual(2, done.returncode)
    self.assertEqual(['keep.txt'], [p.name for p in self.tmp.iterdir()])

  def test_catalog_entry_totals(self):
    entry = catalog_entry.entry(ROOT, 'reliable-search', 'https://example.org/c.git')
    self.assertEqual('available', entry['status'])
    self.assertEqual(
        entry['lecture_count'],
        entry['authored_lectures'] + entry['roadmap_lectures'])
    self.assertEqual(entry['concept_graph_summary']['edge_count'],
                     len(entry['concept_graph_preview']['edges']))


if __name__ == '__main__':
  unittest.main()
