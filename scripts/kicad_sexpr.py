"""Small lossless-enough KiCad S-expression reader/writer (no dependencies)."""
import json
import re

class Q(str):
    pass

def parse(text):
    tokens = re.findall(r'"(?:\\.|[^"\\])*"|\(|\)|[^\s()]+', text)
    stack = []
    root = None
    for t in tokens:
        if t == '(':
            node = []
            if stack:
                stack[-1].append(node)
            else:
                root = node
            stack.append(node)
        elif t == ')':
            stack.pop()
        else:
            stack[-1].append(Q(json.loads(t)) if t.startswith('"') else t)
    return root

def dumps(x, level=0):
    if isinstance(x, Q):
        return json.dumps(str(x), ensure_ascii=False)
    if not isinstance(x, list):
        return str(x)
    if not any(isinstance(y, list) for y in x):
        return '(' + ' '.join(dumps(y) for y in x) + ')'
    lead = []
    rest = []
    for y in x:
        (rest if isinstance(y, list) or rest else lead).append(y)
    return '(' + ' '.join(dumps(y) for y in lead) + ''.join('\n' + '  '*(level+1) + dumps(y, level+1) for y in rest) + ')'

def children(node, key):
    return [n for n in node if isinstance(n, list) and n and n[0] == key]

def child(node, key, default=None):
    return next(iter(children(node, key)), default)

def prop(node, name, default=''):
    return next((p[2] for p in children(node, 'property') if p[1] == name), default)
