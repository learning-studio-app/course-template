"""Contracts for the reference lab or, with LAB_STARTER=1, learner code."""

import bisect
import importlib
import itertools
import os
import unittest

# Support both an installed package and a standalone copy of this directory.
_MODULE = 'exercises' if os.environ.get('LAB_STARTER') == '1' else 'solutions'
lab = importlib.import_module(
    f'{__package__}.{_MODULE}' if __package__ else _MODULE
)

# Every sorted list of up to five items drawn from 0, 2 and 4, with duplicates.
SMALL_LISTS = [
    list(items)
    for n in range(6)
    for items in itertools.combinations_with_replacement((0, 2, 4), n)
]
TARGETS = range(-1, 6)


class TraceTest(unittest.TestCase):

  def test_worked_example(self):
    self.assertEqual([(0, 4), (0, 2), (0, 1), (1, 1)],
                     lab.search_trace([1, 3, 3, 5], 3))

  def test_empty_list(self):
    self.assertEqual([(0, 0)], lab.search_trace([], 3))

  def test_range_always_shrinks_to_the_answer(self):
    for a in SMALL_LISTS:
      for x in TARGETS:
        trace = lab.search_trace(a, x)
        sizes = [hi - lo for lo, hi in trace]
        self.assertEqual((0, len(a)), trace[0])
        self.assertEqual(sorted(set(sizes), reverse=True), sizes)
        self.assertEqual((bisect.bisect_left(a, x),) * 2, trace[-1])


class ProbeTest(unittest.TestCase):

  def test_worst_case(self):
    expected = {0: 0, 1: 1, 7: 3, 8: 4, 1_000: 10, 1_000_000: 20}
    for n, probes in expected.items():
      self.assertEqual(probes, lab.max_probes(n), n)

  def test_bound_holds_and_is_reached(self):
    for n in range(40):
      a = list(range(n))
      worst = max(lab.count_probes(a, x) for x in range(-1, n + 1))
      self.assertEqual(lab.max_probes(n), worst, n)


class BoundsTest(unittest.TestCase):

  def test_bounds_match_the_standard_library(self):
    for a in SMALL_LISTS:
      for x in TARGETS:
        self.assertEqual(bisect.bisect_left(a, x), lab.lower_bound(a, x), (a, x))
        self.assertEqual(bisect.bisect_right(a, x), lab.upper_bound(a, x), (a, x))

  def test_count_equal(self):
    for a in SMALL_LISTS:
      for x in TARGETS:
        self.assertEqual(a.count(x), lab.count_equal(a, x), (a, x))


class MidpointTest(unittest.TestCase):

  def test_wraps_like_a_32_bit_integer(self):
    top = 2**31 - 1
    for n, wrapped in ((0, 0), (top, top), (top + 1, -(2**31)), (2**32, 0)):
      self.assertEqual(wrapped, lab.to_int32(n), n)

  def test_small_indices_agree(self):
    for low, high in ((0, 0), (0, 7), (3, 8)):
      self.assertEqual((low + high) // 2, lab.broken_midpoint(low, high))
      self.assertEqual((low + high) // 2, lab.safe_midpoint(low, high))

  def test_large_indices_break_only_the_naive_version(self):
    low, high = 2**30, 2**31 - 2
    self.assertLess(lab.broken_midpoint(low, high), 0)
    self.assertEqual((low + high) // 2, lab.safe_midpoint(low, high))
    self.assertLess(lab.broken_midpoint(2**30, 2**30), 0)


if __name__ == '__main__':
  unittest.main()
