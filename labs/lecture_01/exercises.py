"""Lecture 1: starter exercises for the binary search lab."""

from collections.abc import Sequence


# Exercise 1: trace the loop.
def search_trace(a: Sequence[int], x: int) -> list[tuple[int, int]]:
  """Returns (lo, hi) at every check of `lo < hi` in a lower-bound search.

  The first pair is (0, len(a)). The last pair has lo == hi.
  """
  raise NotImplementedError('search_trace')


# Exercise 2: count probes.
def max_probes(n: int) -> int:
  """Returns the worst-case number of probes for n sorted items; 0 for none."""
  raise NotImplementedError('max_probes')


def count_probes(a: Sequence[int], x: int) -> int:
  """Returns how many items a lower-bound search for x looks at."""
  raise NotImplementedError('count_probes')


# Exercise 3: both bounds, without importing bisect.
def lower_bound(a: Sequence[int], x: int) -> int:
  """Returns the first index with a[i] >= x, or len(a)."""
  raise NotImplementedError('lower_bound')


def upper_bound(a: Sequence[int], x: int) -> int:
  """Returns the first index with a[i] > x, or len(a)."""
  raise NotImplementedError('upper_bound')


def count_equal(a: Sequence[int], x: int) -> int:
  """Returns how many items equal x, using two searches."""
  raise NotImplementedError('count_equal')


# Exercise 4: reproduce the overflow, then fix it.
def to_int32(n: int) -> int:
  """Wraps n to the value a 32-bit signed integer would hold."""
  raise NotImplementedError('to_int32')


def broken_midpoint(low: int, high: int) -> int:
  """Computes (low + high) / 2 with 32-bit signed arithmetic."""
  raise NotImplementedError('broken_midpoint')


def safe_midpoint(low: int, high: int) -> int:
  """Computes the same midpoint without leaving the 32-bit range."""
  raise NotImplementedError('safe_midpoint')
