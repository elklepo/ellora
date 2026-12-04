#!/usr/bin/env python3
"""Summarize native DRC and compare item identities against the approved board."""
import argparse
import json
from collections import Counter
from pathlib import Path


def identity(v):
    return v['type'], tuple(sorted(i['uuid'] for i in v['items']))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', type=Path)
    parser.add_argument('candidate', type=Path)
    args = parser.parse_args()
    before = json.loads(args.baseline.read_text())
    after = json.loads(args.candidate.read_text())
    old = {identity(v) for v in before['violations']}
    added = [v for v in after['violations'] if identity(v) not in old]
    counts = Counter(v['type'] for v in after['violations'])
    print(json.dumps(dict(violations=counts, unconnected=len(after['unconnected_items']),
                         added_violations=len(added)), indent=2))
    for v in added:
        print(v['type'], v['description'])
        for i in v['items']:
            print(' ', i['description'], i['pos'], i['uuid'])


if __name__ == '__main__':
    main()
