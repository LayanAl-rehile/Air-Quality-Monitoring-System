import json,sys,glob,collections
same=diff=0; ex=None
for f in sorted(glob.glob(sys.argv[1]+'/sensor_community_v2_*.json')):
    d=json.load(open(f)); g=collections.defaultdict(list)
    for r in d: g[r['id']].append(r)
    for k,rs in g.items():
        if len(rs)>1:
            js={json.dumps(r,sort_keys=True) for r in rs}
            if len(js)==1: same+=1
            else:
                diff+=1
                if ex is None: ex=(f.split('/')[-1],rs)
print('identical dup groups',same,'differing dup groups',diff)
if ex:
    print(ex[0])
    for r in ex[1]: print(r['id'],r['timestamp'],r['sensor']['id'],r['location']['id'],[(v['value_type'],v['value']) for v in r['sensordatavalues']])
import json,sys,glob,collections
split=conf=0
for f in sorted(glob.glob(sys.argv[1]+'/sensor_community_v2_*.json')):
    g=collections.defaultdict(list)
    for r in json.load(open(f)): g[r['id']].append(r)
    for rs in g.values():
        if len(rs)<2: continue
        vals=collections.defaultdict(set)
        for r in rs:
            for v in r['sensordatavalues']: vals[v['value_type']].add(str(v['value']))
        if any(len(s)>1 for s in vals.values()): conf+=1
        else: split+=1
print('split-only groups',split,'groups with conflicting same-type values',conf)
