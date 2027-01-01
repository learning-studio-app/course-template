"""Lecture 1: reference solutions for the binary search lab."""

from collections.abc import Sequence


def search_trace(a: Sequence[int], x: int) -> list[tuple[int, int]]:
  lo, hi = 0, len(a)
  trace = [(lo, hi)]
  while lo < hi:
    mid = lo + (hi - lo) // 2
    if a[mid] < x:
      lo = mid + 1
    else:
      hi = mid
    trace.append((lo, hi))
  return trace


def max_probes(n: int) -> int:
  return n.bit_length()


def count_probes(a: Sequence[int], x: int) -> int:
  # One probe happens between each pair of consecutive checks.
  return len(search_trace(a, x)) - 1


def lower_bound(a: Sequence[int], x: int) -> int:
  lo, hi = 0, len(a)
  while lo < hi:
    mid = lo + (hi - lo) // 2
    if a[mid] < x:
      lo = mid + 1
    else:
      hi = mid
  return lo


def upper_bound(a: Sequence[int], x: int) -> int:
  lo, hi = 0, len(a)
  while lo < hi:
    mid = lo + (hi - lo) // 2
    if a[mid] <= x:
      lo = mid + 1
    else:
      hi = mid
  return lo


def count_equal(a: Sequence[int], x: int) -> int:
  return upper_bound(a, x) - lower_bound(a, x)


def to_int32(n: int) -> int:
  n &= 0xFFFFFFFF
  return n - 2**32 if n >= 2**31 else n


def broken_midpoint(low: int, high: int) -> int:
  return to_int32(low + high) // 2


def safe_midpoint(low: int, high: int) -> int:
  return to_int32(low + to_int32(high - low) // 2)
