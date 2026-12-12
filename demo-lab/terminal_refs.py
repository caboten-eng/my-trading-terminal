"""Record source references without touching production outputs."""
import argparse,hashlib,json,pathlib,subprocess
p=argparse.ArgumentParser();p.add_argument('repo',type=pathlib.Path);p.add_argument('--state',type=pathlib.Path,default=pathlib.Path('state.json'));a=p.parse_args()
get=lambda x:json.loads(x.read_text())
s=get(a.state)
git=subprocess.check_output(['git','-C',str(a.repo),'rev-parse','HEAD'],text=True).strip()
refs={}
for market in ('JP','US'):
 f=a.repo/'results'/f'ma200_{market.lower()}.json'; obj=get(f)
 d=s['coverage'][market]['session']
 refs[market]=dict(git=git,scanner='results/'+f.name,updated_at=obj.get('updated_at'),sha256=hashlib.sha256(f.read_bytes()).hexdigest(),
  analyzed=obj.get('analyzed'),matching_bar_rows=sum(r.get('BAR_DATE')==d for r in obj.get('stocks',[])),
  matching_same_day_crosses=sum(r.get('Cross_Date')==r.get('BAR_DATE')==d and r.get('Cross_Days_Ago')==0 for r in obj.get('stocks',[])))
s['terminal_sources']=refs
s['production_comparisons']={'legacy_paper':'../compare.html','historical_backtest':'../backtest.html'}
a.state.write_text(json.dumps(s,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
