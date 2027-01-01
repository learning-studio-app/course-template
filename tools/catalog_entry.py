#!/usr/bin/env python3
"""Prints this course's entry for the Learning Studio catalog.

  python tools/catalog_entry.py --series-id my-course \
      --git-url https://github.com/OWNER/REPO.git > entry.json

Paste the result into `courses` in catalog.json, then fill in `level`, `stack`,
`tags` and `highlights` by hand. Counts and the concept map come from the course,
so run this again whenever those change. Needs only the standard library.
"""

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
MAX_TEXT = 1000


def _first_sentence(text):
  return re.split(r'(?<=[.!?])\s', text.strip(), maxsplit=1)[0][:MAX_TEXT]


def entry(root, series_id, git_url=None):
  course = json.loads((root / 'course.json').read_text(encoding='utf-8'))
  files = course.get('files', {})
  graph = json.loads((root / files.get('concept_graph', 'concept_graph.json'))
                     .read_text(encoding='utf-8'))
  lectures = course['lectures']
  concepts = graph['concepts']
  full = sum(l['status'] == 'full' for l in lectures)
  tiers = Counter(c['tier'] for c in concepts)
  edges = [{'from': p, 'to': c['concept_id']}
           for c in concepts for p in c['prerequisites']]
  return {
      'series_id': series_id,
      'course_id': course['course_id'],
      'title': course['title'],
      'subtitle': course['subtitle'],
      'excerpt': course['description_md'][:MAX_TEXT],
      'level': 'TODO',
      'stack': [],
      'status': 'available' if full and git_url else 'preview',
      'git_url': git_url,
      'lecture_count': len(lectures),
      'authored_lectures': full,
      'roadmap_lectures': len(lectures) - full,
      'estimated_hours': sum(l['duration_min'] for l in lectures) / 60,
      'tags': [],
      'highlights': [],
      'phases_preview': [{
          'phase_id': p['phase_id'],
          'title': p['title'],
          'lecture_count': len(p['lecture_ids']),
      } for p in course['phases']],
      'concept_graph_summary': {
          'concept_count': len(concepts),
          'edge_count': len(edges),
          'tier_counts': {str(t): tiers[t] for t in range(1, 6)},
      },
      'concept_graph_preview': {
          'nodes': [{
              'concept_id': c['concept_id'],
              'title': c['title'],
              'tier': c['tier'],
              'prerequisites': c['prerequisites'],
              'summary': _first_sentence(c['remedial_bridge_summary']),
          } for c in concepts],
          'edges': edges,
      },
  }


def main():
  parser = argparse.ArgumentParser(
      description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
  parser.add_argument('--series-id', required=True,
                      help='stable folder name learners mount the course under')
  parser.add_argument('--git-url', help='HTTPS clone URL once published')
  args = parser.parse_args()
  print(json.dumps(entry(ROOT, args.series_id, args.git_url),
                   ensure_ascii=False, indent=2))


if __name__ == '__main__':
  sys.exit(main())
