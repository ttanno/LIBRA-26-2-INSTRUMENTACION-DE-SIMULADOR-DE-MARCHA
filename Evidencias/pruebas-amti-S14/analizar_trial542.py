"""P-34: Trial00542 (AMTI, .bsf en lbf) vs celda (integracion_20261117_180529_raw.log).
Uso: correr desde Evidencias/pruebas-amti-S14/. Convierte el .bsf, alinea por correlacion,
ajusta celda vs AMTI en carga y descarga y genera la grafica."""
import numpy as np
_b=open("Trial00542.bsf","rb").read(); _n=(len(_b)-1920)//48
np.save("t542.npy", np.frombuffer(_b[1920:1920+_n*48],dtype="<f8").reshape(-1,6))
import numpy as np
L=4.44822
e=np.load("t542.npy"); fz=e[:,2]*L; ta=np.arange(len(fz))/1000.0
print("AMTI max lbf", e[:,2].max(), "N", fz.max(), "muestras > 0.99*max:", (fz>0.99*fz.max()).sum())
t=[];F=[]
for l in open("../../Firmware/test_integracion_sensores/visor_python/grabaciones/integracion_20261117_180529_raw.log"):
    p=l.rstrip().split("\t")
    if len(p)==2 and p[1].startswith("H,"):
        q=p[1].split(","); t.append(int(q[2])/1e6); F.append(float(q[4]))
t=np.array(t)-t[0]; F=np.array(F)
# AMTI suavizada con ventana de 87 ms (periodo HX711) centrada
k=87; fzs=np.convolve(fz,np.ones(k)/k,mode="same")
best=None
for lag in np.arange(-5,30,0.005):
    a=np.interp(t+lag,ta,fzs)
    m=(F>5)|(a>5)
    r=np.corrcoef(a,F)[0,1]
    if best is None or r>best[0]: best=(r,lag)
print("mejor desfase AMTI = celda +",round(best[1],3),"s, r=",round(best[0],5))
lag=best[1]; a=np.interp(t+lag,ta,fzs)
# lineas base
b_amti=fz[(ta>6)&(ta<12)].mean(); print("base AMTI 6-12 s",round(b_amti,2),"| AMTI 13-17 s",round(fz[(ta>14)&(ta<17)].mean(),2),"| AMTI post 84-95 s",round(fz[(ta>84)&(ta<95)].mean(),2))
print("base celda inicio",round(F[t<15].mean(),3),"fin",round(F[t>t[-1]-5].mean(),3))
np.savez("alin542.npz",t=t,F=F,a=a,lag=lag)
import numpy as np
L=4.44822
e=np.load("t542.npy"); fz=e[:,2]*L; ta=np.arange(len(fz))/1000.0
d=np.load("alin542.npz"); t,F,lag=d["t"],d["F"],float(d["lag"])
b0=fz[(ta>6)&(ta<12)].mean(); fz0=fz-b0
# AMTI mean over the 87 ms preceding each cell sample (same window the HX711 integrates)
A=np.array([fz0[(ta>tt+lag-0.087)&(ta<=tt+lag)].mean() for tt in t])
As=np.array([fz0[(ta>tt+lag-0.3)&(ta<=tt+lag)].std() for tt in t])
# steady: cell unchanged vs neighbors and AMTI quiet
dF=np.r_[np.inf,np.abs(np.diff(F))]; dF2=np.r_[np.abs(np.diff(F)),np.inf]
st=(np.maximum(dF,dF2)<1.0)&(As<3.0)
ipk=np.argmax(F)
for name,m in [("carga",st&(np.arange(len(t))<ipk)),("descarga",st&(np.arange(len(t))>ipk))]:
    r=m&(A>40)&(A<560)
    p=np.polyfit(A[r],F[r],1); res=F[r]-np.polyval(p,A[r])
    print(f"{name}: n={r.sum()} pendiente={p[0]:.4f} ordenada={p[1]:.2f} N  RMSE={res.std():.2f} N  rango AMTI {A[r].min():.0f}-{A[r].max():.0f}")
r=st&(A>40)&(A<560); p=np.polyfit(A[r],F[r],1); print(f"todo: pendiente={p[0]:.4f} ordenada={p[1]:.2f} RMSE={(F[r]-np.polyval(p,A[r])).std():.2f}")
# dead band: first steady AMTI level where cell still ~0
low=st&(F<1)&(A>2); print("niveles AMTI con celda≈0 (N):",np.unique(np.round(A[low],0)))
# hysteresis at similar AMTI levels
up=st&(np.arange(len(t))<ipk); dn=st&(np.arange(len(t))>ipk)
for lev in [100,200,300,400,500]:
    u=up&(abs(A-lev)<25); w=dn&(abs(A-lev)<25)
    if u.any() and w.any(): print(f"~{lev} N AMTI: celda carga {np.mean(F[u]-A[u]):+.1f} N, descarga {np.mean(F[w]-A[w]):+.1f} N (celda-AMTI)")
print("fin: AMTI",round(fz0[(ta>84)&(ta<95)].mean(),2),"celda",round(F[t>t[-1]-5].mean(),2))
print("pico: celda",F.max(),"AMTI cerca",A[ipk], "AMTI max",fz0.max())
import numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
L=4.44822
e=np.load("t542.npy"); fz=e[:,2]*L; ta=np.arange(len(fz))/1000.0
d=np.load("alin542.npz"); t,F,a,lag=d["t"],d["F"],d["a"],float(d["lag"])
fig,ax=plt.subplots(1,2,figsize=(15,5.5))
ax[0].plot(ta,fz,lw=.4,color="#999",label="AMTI Fz (1000 Hz)")
ax[0].plot(t+lag,F,".-",ms=3,lw=.8,color="C1",label=f"Celda (desplazada {lag:.2f} s)")
ax[0].set_xlabel("t AMTI (s)");ax[0].set_ylabel("N");ax[0].legend();ax[0].grid(alpha=.3)
ax[0].set_xlim(0,100)
ins=ax[0].inset_axes([0.62,0.45,0.35,0.35]); ins.plot(ta,fz,lw=.4,color="#999"); ins.plot(t+lag,F,".-",ms=3,color="C1"); ins.set_xlim(5,30); ins.set_ylim(-3,20); ins.grid(alpha=.3)
ipk=np.argmax(a)
up=np.arange(len(t))<=ipk; dn=~up
ax[1].plot(a[up],F[up],".",ms=4,label="carga")
ax[1].plot(a[dn],F[dn],".",ms=4,label="descarga")
ax[1].plot([0,620],[0,620],"k--",lw=.8,label="1:1")
ax[1].set_xlabel("AMTI Fz (N)");ax[1].set_ylabel("Celda (N)");ax[1].legend();ax[1].grid(alpha=.3)
plt.tight_layout(); plt.savefig("../graficos-S14/P34_trial542_celda_vs_amti.png",dpi=90)
