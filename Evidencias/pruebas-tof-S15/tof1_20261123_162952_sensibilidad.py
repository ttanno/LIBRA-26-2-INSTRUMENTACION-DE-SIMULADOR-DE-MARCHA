# Analisis de sensibilidad de P-43: medias por toma excluyendo los tramos con interferencia (toma 9: 5.4-8 s; toma 22: 17-18.1 s).
# Correr desde Evidencias/pruebas-tof-S15. No modifica ningun archivo.
import csv, numpy as np
B="tof1_20261123_162952"
T=[t for t in csv.DictReader(open(B+"_tomas.csv",encoding="utf-8")) if t["valida"]=="1"]
excl={9:(5.4,8.0),22:(17.0,18.1)}
def medias(filtrar):
    out=[]
    for t in T:
        k=int(t["toma"]); r=[x for x in csv.DictReader(open(t["archivo"],encoding="utf-8")) if x["usada"]=="1"]
        def m(s):
            v=[float(x[f"dist{s}_mm"]) for x in r if x[f"dist{s}_mm"] and x[f"status{s}"]=="0"
               and not (filtrar and k in excl and excl[k][0]<=float(x["t_rel_s"])<excl[k][1])]
            return np.mean(v)
        out.append((k,float(t["punto_nom_mm"]),float(t["ref_mm"]),m(1),m(2)))
    return np.array(out)
for nombre,f in (("tal cual",False),("sin los 2 transitorios",True)):
    d=medias(f); ref,m1,m2=d[:,2],d[:,3],d[:,4]
    a,b=np.polyfit(ref,m1,1); e=(m1-(a*ref+b))/a; sres=np.sqrt(((m1-(a*ref+b))**2).sum()/(len(ref)-2))
    a2,b2=np.polyfit(ref,m2,1)
    print(f"== {nombre}: a={a:.4f} b={b:.2f} sres={sres:.2f} max|e|={abs(e).max():.2f} (toma {int(d[abs(e).argmax(),0])})")
    print("   ToF2 vs ref ToF1: a2=%.4f b2=%.2f ; ToF2-ToF1 media %.2f sd %.2f"%(a2,b2,(m2-m1).mean(),(m2-m1).std(ddof=1)))
    if not f:
        for row,ee in zip(d,e): print("   toma %2d pto %g ref %.2f T1 %.2f err %+.2f"%(row[0],row[1],row[2],row[3],ee))
