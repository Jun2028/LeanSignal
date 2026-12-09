import sys, json; sys.path.insert(0,'work/leansignal-wt/45/scripts')
import numpy as np, allocation as al, early_abort as ea
from pathlib import Path
al.BUDGETS_PRIMARY=(0.1,)
R=Path('data/002-rollouts-v2-20261114')
F=Path('data/002-features-v2-20261114/bank/valid')
th,_=ea.load_bank(R,'valid',16,keep_tokens=True)
b=al.Bank.from_theorems(th)
p,c,h,_=al.load_signals(th,F)
curves,qs,raw=al.build_policies(b,'full',(p,c,h))
W=al.boot_matrix(b.n,2000,0)
out={}
for a,base in [('M1_prompt_l27','U'),('M1_prompt_l27','S+L'),('M1_prompt_l27','S'),('S+L','U'),('S','U'),('O','U')]+[(m,'U') for m in al.MODEL_POLICIES[1:]]:
    d=al.compare(b,curves,a,base,W)
    out[a+'_over_'+base]={k:v for k,v in d.items() if k.startswith('budget')}
json.dump(out,open('work/tmp45/explore10.json','w'))
for k,v in out.items(): print(k,{t:(round(x['gain'],1),round(x['low95'],1),round(x['high95'],1)) for t,x in v.items()})
