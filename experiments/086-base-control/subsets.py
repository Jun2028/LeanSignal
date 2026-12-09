"""086 post hoc (exploratory): Goedel minus base out-of-fold AUROC on valid theorems with and without public solutions.
Run from the repository root: python3 experiments/086-base-control/subsets.py RUN_DIR"""
import json,sys
import numpy as np
sys.path.insert(0,'scripts')
import early_abort as ea
d=json.load(open('experiments/086-base-control/valid.json'))
pub=set(json.load(open('experiments/051-test-confirmation/public-solutions.json'))['valid'])
# pass counts from bank
th,_=ea.load_bank(__import__('pathlib').Path(sys.argv[1]),'valid',16)
s={t.name:t.solved_samples for t in th}
names=list(d['oof_scores']['H:pca'])
for lab,keep in (('unlisted',[n not in pub for n in names]),('listed',[n in pub for n in names])):
    idx=[i for i,k in enumerate(keep) if k]
    nn=[names[i] for i in idx]; nev=np.array([s[n]==0 for n in nn])
    sc={k:-np.array([d['oof_scores'][k][n] for n in nn]) for k in ('H:pca','Q27:pca','STE:cv')}
    rng=np.random.default_rng(0); diffs=[]
    for _ in range(2000):
        b=rng.integers(0,len(nn),len(nn))
        if nev[b].all() or not nev[b].any(): continue
        diffs.append(ea.auroc(sc['H:pca'][b],nev[b])-ea.auroc(sc['Q27:pca'][b],nev[b]))
    print(lab,len(nn),'never',nev.sum(),{k:round(ea.auroc(v,nev),3) for k,v in sc.items()},'H-Q %.3f (%.3f..%.3f)'%(ea.auroc(sc['H:pca'],nev)-ea.auroc(sc['Q27:pca'],nev),*np.percentile(diffs,[2.5,97.5])))
