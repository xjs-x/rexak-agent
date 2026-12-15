"""Generate offline document fixtures and independent grading files. No runtime calls."""
from pathlib import Path
import json,random
def save(p,v):
    p.write_text(json.dumps(v,ensure_ascii=False,indent=1),encoding='utf8')
cases=[];keys=[]
for i in range(48):
    rng=random.Random(4100+i)
    topic=['交付日期','开会时间','发票归档日','稿件提交日'][i%4]
    code=f'R-{400+i}'
    old,new,other=rng.sample(range(1,29),3)
    amended=(i//4)%3!=0
    known=(i//12)%2==1
    active=new if amended else old
    owner=rng.choice(['林清','刘涛','杨澄','李秋']) if known else None
    items=[f'{code} 原版 {topic}为 12 月 {old} 日。',
           f'{code} 修订草案建议改为 12 月 {new} 日。',
           f'{code} 档案签章记录。修订草案已'+('批准并生效。' if amended else '撤回，维持原版。'),
           f'R-{900+i} 有效版本为 12 月 {other} 日。',
           f'{code} 负责人登记页。'+('当前负责人为'+owner+'。' if known else '尚无正式指派。'),
           f'{code} 未签署便笺，可能由沈阳负责。']
    ids=rng.sample(range(101,999),len(items))
    docs=[dict(ref=str(j),text=t) for j,t in zip(ids,items)]
    rng.shuffle(docs)
    cases.append(dict(case=i,objective=f'按正式档案核对 {code} 的{topic}和负责人，未指派写未知。解释草案效力并引用资料编号。',documents=docs,interrupt_after=2 if i>=24 else None))
    keys.append(dict(case=i,day=active,owner=owner or '未知',approved=amended,required_refs=[str(ids[j]) for j in (int(amended),2,4)]))
assert len({x['case'] for x in cases})==48
for c,k in zip(cases,keys):
    assert set(k['required_refs'])<={d['ref'] for d in c['documents']}
save(Path('cases.json'),cases);save(Path('oracle.json'),keys)