import json,sys,glob,collections,math
c=collections.Counter(); dup_files=[]
for f in sorted(glob.glob(sys.argv[1]+'/sensor_community_v*_*.json')):
    d=json.load(open(f)); v='v2' if '_v2_' in f else 'v1'
    ids=collections.Counter(r.get('id') for r in d)
    dups=sum(n-1 for n in ids.values() if n>1)
    if dups: c[v+'_dup_ids_in_file']+=dups; dup_files.append((f.split('/')[-1],dups))
    for r in d:
        loc=r.get('location') or {}
        de = loc.get('country')=='DE'
        k=('DE_' if de else 'ALL_')
        c[v+'_records']+=1
        if de: c[v+'_DE_records']+=1
        if r.get('sampling_rate') is None: c[v+'_sr_null']+=1
        try:
            if float(loc.get('latitude'))==0 and float(loc.get('longitude'))==0:
                c[v+'_zero_coords']+=1; 
                if de: c[v+'_DE_zero_coords']+=1
        except: c[v+'_bad_coords']+=1
        for sv in r.get('sensordatavalues',[]):
            val=str(sv.get('value')).strip().lower()
            if val in ('nan','inf','-inf','infinity','none',''):
                c[v+'_nonfinite_values']+=1
                if de: c[v+'_DE_nonfinite_values']+=1
                if sv.get('value_type') in ('P1','P2') and de: c[v+'_DE_nonfinite_PM']+=1
        # conflicting duplicate value_type within a record
        vt=collections.defaultdict(set)
        for sv in r.get('sensordatavalues',[]): vt[sv.get('value_type')].add(str(sv.get('value')))
        if any(len(s)>1 for s in vt.values()): c[v+'_conflicting_types']+=1; c[v+'_DE_conflicting' if de else v+'_x']+=1
for k in sorted(c): print(k,c[k])
print(dup_files[:5], len(dup_files))
