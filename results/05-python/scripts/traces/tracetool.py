#!/usr/bin/env python3
"""Trace inspection and agent-vs-native comparison (task 05: Python PetClinic REST; adapted from tasks 03/04).

  tracetool.py tree    <traces.jsonl>                      span trees of the captured requests
  tracetool.py compare <agent.jsonl> <native.jsonl> [--md out.md] [--json out.json]

Input: OTLP/JSON export batches, one per line (sink.py), written after the capture's warm-up only. Every trace
whose root is an HTTP server span is a captured request; the request key is the root span name (method + route).

Similarity (acceptance criterion of task.md, agreed metric in plan/03-java-native/status.md):
  * spans of a request are matched by tree position + kind + name (pre-order path of "KIND name" labels)
  * every matched span is scored on ALL its attributes = span attributes + resource attributes
      key similarity   = |A ∩ N| / |A ∪ N|                     (Jaccard of attribute keys)
      value similarity = share of common keys with equal values (volatile keys excluded)
  * an unmatched span scores 0 / 0 (it has no counterpart)
  * per request = mean over the union of span positions; acceptance: every request >= 90% keys, >= 80% values
"""
import json
import re
import sys
from collections import defaultdict

KIND = {0: 'UNSPECIFIED', 1: 'INTERNAL', 2: 'SERVER', 3: 'CLIENT', 4: 'PRODUCER', 5: 'CONSUMER'}
KIND_S = {'SPAN_KIND_UNSPECIFIED': 0, 'SPAN_KIND_INTERNAL': 1, 'SPAN_KIND_SERVER': 2, 'SPAN_KIND_CLIENT': 3,
          'SPAN_KIND_PRODUCER': 4, 'SPAN_KIND_CONSUMER': 5}

# Values that differ between any two runs by nature (identity of the process/connection/thread, time),
# so they are excluded from VALUE similarity. Their KEYS still count for key similarity.
VOLATILE = {
    'process.pid', 'process.command_args', 'process.command_line', 'service.instance.id',
    'thread.id', 'thread.name', 'network.peer.port', 'client.port', 'host.id', 'container.id',
    # the two virtual environments differ by path by construction (venv-agent vs venv-native)
    'net.sock.peer.port', 'net.host.port', 'http.client_ip', 'net.peer.port',
    'process.executable.name', 'process.executable.path',
}


# H2's database name is a random UUID per process (generate-unique-name). It appears in span names and in
# db.name, so it is replaced by a placeholder before matching and comparing.
UUID = re.compile(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}')


def norm(x):
    return UUID.sub('<uuid>', x) if isinstance(x, str) else x


def value(v):
    if not v:
        return None
    (t, x), = v.items()
    if t == 'arrayValue':
        return tuple(value(i) for i in x.get('values', []))
    if t == 'kvlistValue':
        return tuple(sorted((kv['key'], value(kv.get('value'))) for kv in x.get('values', [])))
    if t == 'intValue':
        return int(x)
    return norm(x)


def attrs(lst):
    return {a['key']: value(a.get('value')) for a in lst or []}


def load(path):
    """-> {trace_id: [span dicts]} with resource attrs and scope attached."""
    traces = defaultdict(list)
    seen = set()   # a batch delivered twice (collector retry) must not duplicate spans
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            for rs in json.loads(line).get('resourceSpans', []):
                res = attrs(rs.get('resource', {}).get('attributes'))
                for ss in rs.get('scopeSpans', []):
                    scope = ss.get('scope', {})
                    for s in ss.get('spans', []):
                        if s['spanId'] in seen:
                            continue
                        seen.add(s['spanId'])
                        k = s.get('kind', 0)
                        k = KIND_S.get(k, k) if isinstance(k, str) else k
                        traces[s['traceId']].append({
                            'id': s['spanId'], 'parent': s.get('parentSpanId', ''), 'name': norm(s['name']),
                            'kind': KIND.get(k, str(k)), 'attrs': attrs(s.get('attributes')), 'res': res,
                            'scope': scope.get('name', ''), 'scope_version': scope.get('version', ''),
                            'start': int(s['startTimeUnixNano']), 'status': s.get('status', {}).get('code', ''),
                            'events': [e.get('name') for e in s.get('events', [])],
                        })
    return traces


def tree(spans):
    """Pre-order list of (depth, span), children ordered by start time."""
    ids = {s['id'] for s in spans}
    kids = defaultdict(list)
    roots = []
    for s in spans:
        (kids[s['parent']] if s['parent'] in ids else roots).append(s)
    out = []

    def walk(s, d):
        out.append((d, s))
        for c in sorted(kids[s['id']], key=lambda x: x['start']):
            walk(c, d + 1)
    for r in sorted(roots, key=lambda x: x['start']):
        walk(r, 0)
    return out


def request_key(root):
    return root['name']


def captured(traces):
    """-> {request: pre-order span list}; last captured trace per request wins."""
    out = {}
    for spans in sorted(traces.values(), key=lambda sp: min(s['start'] for s in sp)):
        t = tree(spans)
        root = t[0][1]
        if root['kind'] == 'SERVER':
            out[request_key(root)] = t
    return out


def positions(t):
    """-> {position path: span}; path = labels of ancestors + own label + occurrence index among siblings."""
    out = {}
    stack = []
    seen = defaultdict(int)
    for d, s in t:
        stack = stack[:d]
        label = f"{s['kind']} {s['name']}"
        base = tuple(stack) + (label,)
        seen[base] += 1
        stack.append(f'{label}#{seen[base]}')
        out[tuple(stack)] = s
    return out


def all_attrs(s):
    a = {'span.' + k: v for k, v in s['attrs'].items()}
    a.update({'resource.' + k: v for k, v in s['res'].items()})
    return a


def score_span(a, n):
    A, N = all_attrs(a), all_attrs(n)
    keys = len(A.keys() & N.keys()) / max(1, len(A.keys() | N.keys()))
    common = [k for k in A.keys() & N.keys() if k.split('.', 1)[1] not in VOLATILE]
    vals = sum(A[k] == N[k] for k in common) / max(1, len(common))
    return keys, vals, A, N, common


def compare(agent, native):
    report = []
    for req in sorted(set(agent) | set(native)):
        pa = positions(agent.get(req, []))
        pn = positions(native.get(req, []))
        spans = []
        for pos in list(pa) + [p for p in pn if p not in pa]:
            a, n = pa.get(pos), pn.get(pos)
            entry = {'pos': pos, 'label': pos[-1].rsplit('#', 1)[0], 'depth': len(pos) - 1}
            if a and n:
                k, v, A, N, common = score_span(a, n)
                entry.update(keys=k, vals=v, only_agent=sorted(A.keys() - N.keys()),
                             only_native=sorted(N.keys() - A.keys()),
                             diff=sorted((c, A[c], N[c]) for c in common if A[c] != N[c]),
                             volatile=sorted(c for c in A.keys() & N.keys() if c not in common),
                             agent=A, native=N)
            else:
                entry.update(keys=0.0, vals=0.0, missing='native' if a else 'agent', agent=all_attrs(a or n))
            spans.append(entry)
        report.append({'request': req, 'spans': spans,
                       'keys': sum(s['keys'] for s in spans) / max(1, len(spans)),
                       'vals': sum(s['vals'] for s in spans) / max(1, len(spans))})
    return report


def fmt(v):
    s = json.dumps(v) if not isinstance(v, str) else v
    return s if len(s) <= 60 else s[:57] + '...'


def cmd_tree(path):
    for req, t in captured(load(path)).items():
        print(f'== {req}  ({len(t)} spans)')
        for d, s in t:
            print(f"{'  ' * d}{s['kind']:<8} {s['name']}  [{s['scope']}]  {len(s['attrs'])} attrs")


def cmd_compare(pa, pn, md=None, js=None):
    rep = compare(captured(load(pa)), captured(load(pn)))
    ok = True
    for r in rep:
        passed = r['keys'] >= 0.9 and r['vals'] >= 0.8
        ok &= passed
        print(f"{'PASS' if passed else 'FAIL'}  keys {r['keys']:6.1%}  values {r['vals']:6.1%}  "
              f"spans {len(r['spans']):2d}  {r['request']}")
        for s in r['spans']:
            if 'missing' in s:
                print(f"        {'  ' * s['depth']}{s['label']}: missing in {s['missing']}")
            elif s['keys'] < 1 or s['vals'] < 1:
                print(f"        {'  ' * s['depth']}{s['label']}: keys {s['keys']:.0%} values {s['vals']:.0%}"
                      f"  only-agent {s['only_agent']}  only-native {s['only_native']}"
                      f"  diff {[(c, fmt(a), fmt(n)) for c, a, n in s['diff']]}")
    print('ALL PASS' if ok else 'NOT ACCEPTED')
    if js:
        with open(js, 'w') as f:
            json.dump(rep, f, indent=1, default=list)
    if md:
        write_md(rep, md)
    return 0 if ok else 1


def write_md(rep, path):
    L = ['| Request | Spans | Key similarity | Value similarity | Verdict |', '|---|---|---|---|---|']
    for r in rep:
        passed = r['keys'] >= 0.9 and r['vals'] >= 0.8
        L.append(f"| `{r['request']}` | {len(r['spans'])} | {r['keys']:.1%} | {r['vals']:.1%} | "
                 f"{'✅' if passed else '❌'} |")
    with open(path, 'w') as f:
        f.write('\n'.join(L) + '\n')


def md_val(v):
    if v is None:
        return ''
    s = ' '.join(map(str, v)) if isinstance(v, tuple) else str(v)
    s = ' '.join(s.split())   # multi-line values (SQL text) would break the table row
    if len(s) > 70:
        s = s[:67] + '…'
    return '`' + s.replace('|', '\\|').replace('`', "'") + '`'


def cmd_snapshot(pa, pn, request, path):
    """Side-by-side snapshot of one request's trace: span tree, then every attribute of every span with the
    difference marked. Resource attributes are shown once (they are the same on every span of a process)."""
    rep = {r['request']: r for r in compare(captured(load(pa)), captured(load(pn)))}[request]
    mark = {'eq': '✅ same', 'vol': '➖ volatile (value not compared)', 'diff': '⚠️ **different value**',
            'a': '❌ **agent only**', 'n': '❌ **native only**'}

    def rows(a, n, prefix):
        keys = sorted(k for k in set(a) | set(n) if k.startswith(prefix))
        out = []
        for k in keys:
            name = k[len(prefix):]
            if k not in n:
                st = 'a'
            elif k not in a:
                st = 'n'
            elif name in VOLATILE:
                st = 'vol'
            else:
                st = 'eq' if a[k] == n[k] else 'diff'
            out.append(f"| `{name}` | {md_val(a.get(k))} | {md_val(n.get(k))} | {mark[st]} |")
        return out

    L = [f"#### Request `{request}`: key similarity {rep['keys']:.1%}, value similarity {rep['vals']:.1%}", '',
         '| # | Span (kind, name) | Agent | Native | Keys | Values |', '|---|---|---|---|---|---|']
    for i, s in enumerate(rep['spans'], 1):
        ind = '&nbsp;&nbsp;' * 2 * s['depth']
        if 'missing' in s:
            L.append(f"| {i} | {ind}{s['label']} | {'❌' if s['missing'] == 'agent' else '✅'} | "
                     f"{'❌' if s['missing'] == 'native' else '✅'} | 0% | 0% |")
        else:
            L.append(f"| {i} | {ind}{s['label']} | ✅ | ✅ | {s['keys']:.0%} | {s['vals']:.0%} |")
    first = next(s for s in rep['spans'] if 'native' in s)
    L += ['', '**Resource attributes** (identical on every span of the process):', '',
          '| Attribute | Agent | Native | Comparison |', '|---|---|---|---|']
    L += rows(first['agent'], first['native'], 'resource.')
    seen = set()
    for i, s in enumerate(rep['spans'], 1):
        if 'native' not in s or s['label'] in seen:
            continue
        seen.add(s['label'])
        L += ['', f"**Span {i}: {s['label']}**: span attributes", '',
              '| Attribute | Agent | Native | Comparison |', '|---|---|---|---|']
        L += rows(s['agent'], s['native'], 'span.')
    text = '\n'.join(L) + '\n'
    if path:
        with open(path, 'w') as f:
            f.write(text)
    else:
        print(text)


if __name__ == '__main__':
    c = sys.argv[1]
    if c == 'snapshot':
        args = sys.argv[2:]
        cmd_snapshot(args[0], args[1], args[2], args[args.index('--md') + 1] if '--md' in args else None)
    if c == 'tree':
        cmd_tree(sys.argv[2])
    elif c == 'compare':
        args = sys.argv[2:]
        md = args[args.index('--md') + 1] if '--md' in args else None
        js = args[args.index('--json') + 1] if '--json' in args else None
        sys.exit(cmd_compare(args[0], args[1], md, js))
