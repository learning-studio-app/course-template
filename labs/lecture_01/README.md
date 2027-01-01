# Lecture 1 · Binary search lab

Write a binary search you can defend, measure it, and break it the way real
libraries once broke. Everything here uses the Python standard library.

## Run the lab

Edit [the starter](exercises.py) and keep the function signatures. The
[tests](lab_test.py) check [the reference solution](solutions.py) by default.
**Set `LAB_STARTER=1` to check your own code.** Unfinished functions raise
`NotImplementedError`.

From this folder, with Python 3.11 or newer:

```shell
python -m pip install -r requirements.txt
python -m pytest lab_test.py
LAB_STARTER=1 python -m pytest lab_test.py::TraceTest
```

## Exercises

1. **`TraceTest`**: record `(lo, hi)` at every check of the loop.
2. **`ProbeTest`**: predict the worst-case number of probes, then measure it.
3. **`BoundsTest`**: write both bounds without `bisect`, then count copies with
   two searches.
4. **`MidpointTest`**: imitate 32-bit arithmetic, watch the midpoint turn
   negative, and fix it.
