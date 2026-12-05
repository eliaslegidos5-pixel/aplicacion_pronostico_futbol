import json, math, os, random, tempfile
from datetime import datetime, timedelta, timezone
import update as u
assert len(u.LEAGUE_INFO)==22 and len({n for n,_ in u.LEAGUE_INFO.values()})==22 and u.TOP_DIVISIONS<=set(u.LEAGUE_INFO),"22 divisiones con nombre único"
random.seed(7)
NOW=datetime(2026,12,5,10,0,tzinfo=timezone.utc)
def rpois(l):
    L=math.exp(-l);k=0;p=1.0
    while True:
        p*=random.random()
        if p<=L:return k
        k+=1
TEAMS=[f"Club{i:02d}" for i in range(12)]
TA={t:math.exp(random.gauss(0,0.28)) for t in TEAMS};TD={t:math.exp(random.gauss(0,0.28)) for t in TEAMS}
sa=sum(TA.values())/12;sd=sum(TD.values())/12
TA={t:v/sa for t,v in TA.items()};TD={t:v/sd for t,v in TD.items()}
MU,HFA=1.15,1.30
def lam(h,a):return MU*HFA*TA[h]*TD[a],MU*TA[a]*TD[h]
def odds_cols(h,a):
    lh,la=lam(h,a);p1,px,p2,po=u.probs(lh,la,-0.05);n=lambda:random.uniform(0.985,1.015)
    c={}
    for k,p in (("H",p1),("D",px),("A",p2)):
        o=1/(p*1.05)*n();c["PS"+k]=f"{o:.2f}";c["Avg"+k]=f"{o*0.97:.2f}";c["Max"+k]=f"{o*1.04:.2f}";c["B365"+k]=f"{o*0.98:.2f}"
    for k,p in ((">2.5",po),("<2.5",1-po)):
        o=1/(p*1.05)*n();c["P"+k]=f"{o:.2f}";c["Avg"+k]=f"{o*0.97:.2f}";c["Max"+k]=f"{o*1.04:.2f}";c["B365"+k]=f"{o*0.98:.2f}"
    for k,p in (("H",p1),("D",px),("A",p2)): c["PSC"+k]=f"{1/(p*1.03)*n():.2f}"
    for k,p in ((">2.5",po),("<2.5",1-po)): c["PC"+k]=f"{1/(p*1.03)*n():.2f}"
    c["AHh"]="-0.5";c["PAHH"]="1.95";c["PAHA"]="1.95";c["MaxAHH"]="2.0";c["MaxAHA"]="2.02";c["AvgAHH"]="1.92";c["AvgAHA"]="1.93";c["B365AHH"]="1.9";c["B365AHA"]="1.95"
    return c
HEAD="Div,Date,Time,HomeTeam,AwayTeam,FTHG,FTAG,HTHG,HTAG,HS,AS,HST,AST,HC,AC,HY,AY"
OC=list(odds_cols("Club00","Club01").keys())
def season_csv(start,rounds):
    rows=[];d=start
    for r in range(rounds):
        order=TEAMS[:];random.shuffle(order)
        for i in range(0,12,2):
            h,a=(order[i],order[i+1]) if (r%2==0) else (order[i+1],order[i])
            lh,la=lam(h,a);hg,ag=rpois(lh),rpois(la)
            hh=sum(1 for _ in range(hg) if random.random()<0.44);ha=sum(1 for _ in range(ag) if random.random()<0.44)
            hst=rpois(lh*3.2);ast=rpois(la*3.2)
            hc=rpois(5.5*TA[h]/TD[a]**0.3);ac=rpois(4.4*TA[a]/TD[h]**0.3);hy=rpois(1.9);ay=rpois(2.1)
            oc=odds_cols(h,a)
            rows.append([ "E0",d.strftime("%d/%m/%Y"),"15:00",h,a,hg,ag,hh,ha,hst*3,ast*3,hst,ast,hc,ac,hy,ay]+[oc[k] for k in OC])
        d+=timedelta(days=7)
    return ",".join(HEAD.split(","))+","+",".join(OC)+"\n"+"\n".join(",".join(map(str,r)) for r in rows)+"\n"
PREV=season_csv(datetime(2025,8,16),22)
CUR=season_csv(datetime(2026,8,15),16)
fx_rows=[]
for h,a in (("Club00","Club01"),("Club02","Club03"),("Club04","ClubNEW")):
    oc=odds_cols(h,a) if a!="ClubNEW" else odds_cols("Club04","Club05")
    fx_rows.append(["E0","06/12/2026","16:30",h,a]+[oc[k] for k in OC])
fx_rows.append(["ZZ","06/12/2026","16:30","Aaa","Bbb"]+[""]*len(OC))   # división desconocida sin datos
fx_rows.append(["E0","30/12/2026","16:30","Club06","Club07"]+[""]*len(OC))   # fuera de ventana
FX="Div,Date,Time,HomeTeam,AwayTeam,"+",".join(OC)+"\n"+"\n".join(",".join(r) for r in fx_rows)+"\n"
# --- parsers
assert u.parse_dt("05/12/2026","15:00")==datetime(2026,12,5,15,0,tzinfo=timezone.utc)
assert u.parse_dt("05/08/2026","15:00")==datetime(2026,8,5,14,0,tzinfo=timezone.utc)
assert u.parse_dt("05/12/26","")==datetime(2026,12,5,12,0,tzinfo=timezone.utc) and u.parse_dt("xx","1")is None
o=u.parse_odds({"PSH":"2.1","AvgH":"2.0","MaxH":"2.2","B365H":"2.05","PSD":"3.4","PSA":"3.6","AHh":"-0.25","MaxAHH":"1.9","MaxAHA":"2.0"})
assert o["1"]=={"s":2.1,"a":2.0,"b":2.2,"c":2.05} and o["X"]=={"s":3.4} and o["ah"]["l"]==-0.25 and "O" not in o
ms=u.parse_matches(CUR);assert len(ms)==96 and ms[0]["hg"]>=0 and ms[0]["odds"]["1"]["b"]>1
assert len(u.parse_matches(FX,fixtures=True))==5
# --- ajuste del modelo: recupera la fuerza real de los equipos
allm=sorted(u.parse_matches(PREV)+ms,key=lambda m:m["date"]);u.add_effective_goals(allm)
f=u.fit_rates(allm,NOW,"gh","ga")
def corr(a,b):
    ma,mb=sum(a)/len(a),sum(b)/len(b);return sum((x-ma)*(y-mb) for x,y in zip(a,b))/math.sqrt(sum((x-ma)**2 for x in a)*sum((y-mb)**2 for y in b))
ca=corr([f["att"][t] for t in TEAMS],[TA[t] for t in TEAMS]);cd=corr([f["def"][t] for t in TEAMS],[TD[t] for t in TEAMS])
print(f"correlación ataque {ca:.2f}, defensa {cd:.2f}, mu {f['mu']:.2f} (real {MU}), hfa {f['hfa']:.2f} (real {HFA})")
assert ca>0.7 and cd>0.6 and abs(f["mu"]-MU)/MU<0.2 and abs(f["hfa"]-HFA)/HFA<0.3,"el ajuste no recupera los parámetros"
assert u.fit_rates(allm[:10],NOW,"gh","ga") is None
assert abs(sum(sum(r) for r in u.score_matrix(1.3,1.1,-0.08))-1)<1e-9
# --- backtest: el modelo mejora o iguala al azar y el peso del mercado es razonable
bt=u.backtest(allm,ms,n=30);print("backtest",bt)
assert bt["n"]>=20 and 0.2<=bt["w1"]<=0.9 and bt["b"]<=min(bt["m"],bt["k"])+1e-9 and bt["k"]<1.09
# --- pipeline completo con red simulada
tmp=tempfile.mkdtemp();u.OUT=os.path.join(tmp,"data","data.json");u.time.sleep=lambda s:None
def fake(url):
    if url.endswith("fixtures.csv"):return FX
    if "/2627/E0.csv" in url:return CUR
    if "/2526/E0.csv" in url:return PREV
    raise RuntimeError("HTTP 404 "+url)
u.http_text=fake;u.LEAGUE_INFO={"E0":("Premier League","Inglaterra"),"SP1":("LaLiga","España")}   # SP1 no sale en fixtures.csv: no se procesa; ZZ sí (se descubre sola)
CLOCK=[NOW]
class D(datetime):
    @classmethod
    def now(cls,tz=None):return CLOCK[0]
u.datetime=D
u.main();d=json.load(open(u.OUT))
import shutil;shutil.copy(u.OUT,os.path.join(os.path.dirname(os.path.abspath(__file__)),"mock.json"))
L=d["leagues"][0];assert len(d["leagues"])==1 and "ZZ" in d["errors"][0] and len(d["errors"])==1
assert L["cn"]=="Inglaterra" and L["t"]==1
assert len(L["fixtures"])==3,len(L["fixtures"])               # el de +24 días queda fuera
assert L["fixtures"][0]["odds"]["1"]["b"]>1 and L["fixtures"][0]["date"]=="2026-12-06T16:30Z"
assert L["teams"]["ClubNEW"]["a"]==1.0 and L["teams"]["ClubNEW"]["r"][0]==0       # equipo sin historial => neutro
p=L["p"];assert all(k in p for k in("mu","hfa","rho","r1","c","y","w1","w2","bt")) and -0.25<=p["rho"]<=0.05 and 0.3<p["r1"]<0.6
assert all(r["hg"] is not None for r in L["results"]) and len(L["results"])>=1 and all(r["date"]>="2026-11-19" for r in L["results"])
assert "ca" in L["teams"]["Club00"] and "ya" in L["teams"]["Club00"]
print("tamaño data.json:",os.path.getsize(u.OUT),"bytes")
# --- datos nuevos: cierres, descanso, local/visitante, H2H, ROI simulado
assert all(r["c"] and all(k in r["c"] for k in("1","X","2")) for r in L["results"]),L["results"][:1]
tm=L["teams"]["Club00"];assert tm["lm"]<"2026-12-05T10:00Z" and tm["ho"][0]+tm["aw"][0]==tm["r"][0] and tm["ho"][4]+tm["aw"][4]==tm["r"][4]
h=L["fixtures"][0]["h2h"];assert 1<=len(h)<=3 and all(set(x)=={"d","h","a","s"} and "-" in x["s"] for x in h) and {h[0]["h"],h[0]["a"]}=={"Club00","Club01"}
assert "nb" in p["bt"] and ("roi" in p["bt"])
# --- seguimiento: registra una vez, no duplica y se corrige cuando llegan resultados
lg=d["log"];assert len(lg)==3 and all(abs(sum(e["p"])-1)<1e-3 and e["r"] is None and e["od"].get("1") for e in lg),lg[:1]
assert d["track"]["n"]==3 and d["track"]["g"]==0
u.main();assert len(json.load(open(u.OUT))["log"])==3
extra=[]
for e in lg:
    oc=odds_cols(e["h"],e["a"]) if e["a"]!="ClubNEW" else odds_cols("Club04","Club05")
    extra.append(["E0","06/12/2026","16:30",e["h"],e["a"],2,1,1,0,10,8,5,3,6,5,2,3]+[oc[k] for k in OC])
CUR2=CUR+"\n".join(",".join(map(str,r)) for r in extra)+"\n"
def fake3(url):
    return CUR2 if "/2627/E0.csv" in url else fake(url)
u.http_text=fake3;CLOCK[0]=datetime(2026,12,8,10,0,tzinfo=timezone.utc)
u.main();d3=json.load(open(u.OUT));tr=d3["track"]
print("seguimiento:",{k:v for k,v in tr.items() if k!="bins"})
assert tr["g"]==3 and all(e["r"]==0 and e["ov"]==1 for e in d3["log"]) and len(tr["bins"])==10 and 0<tr["m"]<5 and sum(b[0] for b in tr["bins"])==9
assert len(d3["log"])==3,"no debe duplicar al avanzar el tiempo"
u.http_text=fake;CLOCK[0]=NOW
# --- si todo falla, conserva el anterior
u.http_text=lambda url:(_ for _ in ()).throw(RuntimeError("sin red"))
before=open(u.OUT).read();u.main();assert open(u.OUT).read()==before
print("update.py: todas las pruebas OK")
