#!/usr/bin/env python3
# Packages from Proton's private registries can't be downloaded. This strips the private registries and writes a copy of lockfile without them.

import base64, hashlib, json, sys, urllib.parse, urllib.request
import yaml

# Scopes that .npmrc points at Proton's registries. pnpm leaves their
# tarball URL out of the lockfile.
PRIVATE_SCOPES = ('@proton/', '@protontech/', '@proton-meet/', '@proton-docs/', '@tpe/')


def same_on_npmjs(name, ver, integrity):
    url = 'https://registry.npmjs.org/' + urllib.parse.quote(name, safe='@')
    try:
        with urllib.request.urlopen(url) as r:
            dist = json.load(r).get('versions', {}).get(ver, {}).get('dist', {})
    except OSError:
        return False
    if not dist:
        return False
    if dist.get('integrity') == integrity:
        return True
    # Proton's registry may record another hash (sha256) for the same tarball.
    algo, digest = integrity.split('-', 1)
    with urllib.request.urlopen(dist['tarball']) as r:
        return base64.b64encode(hashlib.new(algo, r.read()).digest()).decode() == digest


src, out = sys.argv[1:]
with open(src) as f:
    lock = [d for d in yaml.safe_load_all(f) if d and 'importers' in d][-1]

dropped = set()
for key, pkg in list(lock['packages'].items()):
    res = pkg.get('resolution', {})
    if 'protontech.ch' not in res.get('tarball', '') and not key.startswith(PRIVATE_SCOPES):
        continue
    name, ver = key[:key.index('@', 1)], key[key.index('@', 1) + 1:]
    if same_on_npmjs(name, ver, res['integrity']):
        res.pop('tarball', None)
        print('npmjs:', key)
    else:
        del lock['packages'][key]
        dropped.add(key)
        print('dropped:', key)

lock['snapshots'] = {k: v for k, v in lock['snapshots'].items()
                     if k.split('(')[0] not in dropped}

with open(out, 'w') as f:
    yaml.safe_dump(lock, f, sort_keys=False)
