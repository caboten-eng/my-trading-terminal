import datetime as dt,math,unittest
from paper import seed,step,impulse,recovery200,COST,tradable,START
def mk():
 start=dt.date(2025,1,1)
 ds=[(start+dt.timedelta(days=x)).isoformat() for x in range(400)]
 d=ds[-1]
 def history(close):
  return {k:[k,close,close+1,close-1,close,20] for k in ds}
 return ds,d,history
class Lab(unittest.TestCase):
 def test_budgets(self):
  for market in ['JP','US']:
   b=[seed(market,s) for s in ['trend200','absorption']]
   self.assertEqual(sum(x['initial_jpy'] for x in b),10_000_000)
   self.assertAlmostEqual(sum(x['cash'] for x in b),10_000_000/(1 if market=='JP' else 161.24))
 def test_next_open_and_no_reuse(self):
  ds,d,make=mk(); bm=make(100); bars={s:make(100) for s in ['A','B']}
  b=seed('JP','trend200');b['cash']=100;b['nav']=500_000
  b['positions']={'A':dict(qty=10000,price=100,entry=100,entry_date=ds[-3],days=2)}
  b['pending']=[dict(symbol='A',side='SELL',signal_date=ds[-2]),dict(symbol='B',side='BUY',signal_date=ds[-2])]
  step(b,d,ds,bm,bars,{'A':[],'B':[]},{'A':100,'B':100},1,100)
  self.assertEqual([(x['side'],x['symbol'],x['price']) for x in b['trades']],[('SELL','A',100)])
  self.assertFalse(b['positions'])
  self.assertAlmostEqual(b['cash'],100+1_000_000*(1-COST))
 def test_trade_tranches(self):
  ds,d,make=mk();bars={'A':make(100)}
  b=seed('JP','absorption')
  b['pending']=[dict(symbol='A',side='BUY',signal_date=ds[-2])]
  step(b,d,ds,make(100),bars,{'A':[]},{'A':100},1,100)
  self.assertEqual(b['trades'][0]['qty']%100,0)
  self.assertEqual(b['positions']['A']['days'],1)
  self.assertEqual(b['trades'][0]['date'],d)
  self.assertAlmostEqual(b['nav'],b['initial_cash']-b['trades'][0]['fee'])
  self.assertEqual(b['weeks'][0]['trades'],1)
 def test_locked_and_missing(self):
  self.assertFalse(tradable(['2026-12-14',100,100,100,100,2000]))
  self.assertFalse(tradable(None))
 def test_fixed_rules(self):
  ds,d,make=mk(); h=list(make(100).values())[-22:]
  h[-1]=[d,98.8,99.9,98.5,99.8,150]
  self.assertIsNotNone(impulse(h));h[-1][4]=98.9;self.assertIsNone(impulse(h))
  z=[[d,400-i,401-i,399-i,400-i,20] for i in range(264)]
  z.append([d,220,251,200,240,30]);self.assertIsNotNone(recovery200(z))
  z[-1][4]=280;self.assertIsNone(recovery200(z))
if __name__=='__main__':unittest.main()
