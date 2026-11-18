import numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
L=4.44822
e=np.load("t542.npy"); fz=e[:,2]*L; ta=np.arange(len(fz))/1000.0
d=np.load("alin542.npz"); t,F,lag=d["t"],d["F"],float(d["lag"])
b0=fz[(ta>6)&(ta<12)].mean(); fz0=fz-b0
A=np.array([fz0[(ta>tt+lag-0.087)&(ta<=tt+lag)].mean() for tt in t])
As=np.array([fz0[(ta>tt+lag-0.3)&(ta<=tt+lag)].std() for tt in t])
dF=np.r_[np.inf,np.abs(np.diff(F))]; dF2=np.r_[np.abs(np.diff(F)),np.inf]
st=(np.maximum(dF,dF2)<1.0)&(As<3.0)
ipk=np.argmax(F); n=np.arange(len(t))
up=st&(n<ipk)&(A>40)&(A<560); dn=st&(n>ipk)&(A>40)&(A<560)
def fit(m):
    p=np.polyfit(A[m],F[m],1); r=F[m]-np.polyval(p,A[m]); R2=1-r.var()/F[m].var(); return p,r.std(),R2
pu,eu,R2u=fit(up); pd,ed,R2d=fit(dn)
r_all=np.corrcoef(A,F)[0,1]
C_AM,C_UP,C_DN,C_OLD="#8a8a8a","#2a78d6","#e8663c","#3a9d5d"
# ---------- Figura 1 ----------
fig,ax=plt.subplots(1,2,figsize=(15,5.6),gridspec_kw={"width_ratios":[1.35,1]})
fzs=np.convolve(fz0,np.ones(87)/87,mode="same")
ax[0].plot(ta,fzs,color=C_AM,lw=.9,label="AMTI Fz (promedio móvil 87 ms)")
ax[0].plot(t+lag,F,color="#d35400",lw=1.2,marker=".",ms=3,label="Celda + HX711 (~11.5 Hz)")
ax[0].set_xlim(8,92); ax[0].set_xlabel("Tiempo (s, reloj de la AMTI)"); ax[0].set_ylabel("Fuerza (N)")
ax[0].set_title("Carga en escalones: celda y AMTI alineadas en el tiempo",loc="left",fontsize=11)
ax[0].legend(frameon=False,loc="upper left"); ax[0].grid(alpha=.25)
ax[0].annotate("zona muerta:\nla celda sigue en 0",xy=(22,2),xytext=(9,120),fontsize=9,arrowprops=dict(arrowstyle="->",color="k"))
ax[0].annotate("la celda queda en +3.3 N\nal descargar",xy=(86,4),xytext=(80,75),fontsize=9,arrowprops=dict(arrowstyle="->",color="k"))
ax[1].plot(A[n<ipk],F[n<ipk],".",color=C_UP,alpha=.25,ms=3)
ax[1].plot(A[n>ipk],F[n>ipk],".",color=C_DN,alpha=.25,ms=3)
ax[1].plot(A[up],F[up],"o",color=C_UP,ms=4,label="carga (mesetas)")
ax[1].plot(A[dn],F[dn],"o",color=C_DN,ms=4,label="descarga (mesetas)")
x=np.array([0,600])
ax[1].plot(x,np.polyval(pu,x),color=C_UP,lw=1.5,label=f"carga: F = {pu[0]:.2f}·Fz {pu[1]:+.0f} N\nR² = {R2u:.3f}, RMSE = {eu:.1f} N")
ax[1].plot(x,np.polyval(pd,x),color=C_DN,lw=1.5,label=f"descarga: F = {pd[0]:.2f}·Fz {pd[1]:+.0f} N\nR² = {R2d:.3f}, RMSE = {ed:.1f} N")
ax[1].plot(x,x,"k--",lw=1,label="1:1")
ax[1].set_xlim(-10,620); ax[1].set_ylim(-20,640)
ax[1].set_xlabel("Fz AMTI (N)"); ax[1].set_ylabel("Fuerza celda (N)")
ax[1].set_title(f"Correlación celda vs AMTI (r = {r_all:.3f}, todas las muestras)",loc="left",fontsize=11)
ax[1].legend(frameon=False,fontsize=8.5,loc="upper left"); ax[1].grid(alpha=.25)
for a in ax:
    for s in ["top","right"]: a.spines[s].set_visible(False)
fig.text(0.01,0.01,"P-34 · Trial00542 (AMTI, 1000 Hz) e integracion_20261117_180529 (celda, factor 0.00023001 N/cuenta, adaptador montado). Alineación por correlación (desfase 7.59 s). Mesetas: celda estable y AMTI con std < 3 N.",fontsize=7.5,color="#555")
plt.tight_layout(rect=(0,0.03,1,1)); plt.savefig("/mnt/user-data/outputs/amti/P34_escalones_celda_vs_amti_S14.png",dpi=110)
# ---------- Figura 2: comparacion con P-18 (S11) ----------
# P-18 en N/N con el factor nuevo (x0.9311) y Fz en lbf (/4.44822), a partir de los ajustes publicados (datos crudos de la AMTI no disponibles)
k=0.00023001/0.00024704
old=[("S11 · ensayo 1 (Trial00530)",5.15,-26,5.4),("S11 · ensayo 2 (Trial00533)",5.03,-20,5.3)]
fig,ax=plt.subplots(1,2,figsize=(15,5.6))
xo=np.linspace(15,512,50)
for (lab,m,b,rm),ls in zip(old,["-","--"]):
    mN=m*k/L; bN=b*k; rN=rm*k
    ax[0].plot(xo,mN*xo+bN,color=C_OLD,ls=ls,lw=2,label=f"{lab}: F = {mN:.3f}·Fz {bN:+.0f} N, RMSE {rN:.1f} N")
    ax[0].fill_between(xo,mN*xo+bN-rN,mN*xo+bN+rN,color=C_OLD,alpha=.12)
    ax[1].plot(xo,(mN-1)*xo+bN,color=C_OLD,ls=ls,lw=2,label=lab)
    ax[1].fill_between(xo,(mN-1)*xo+bN-rN,(mN-1)*xo+bN+rN,color=C_OLD,alpha=.12)
ax[0].plot(A[up],F[up],"o",color=C_UP,ms=4,label=f"S14 · P-34 carga: F = {pu[0]:.2f}·Fz {pu[1]:+.0f} N, RMSE {eu:.0f} N")
ax[0].plot(A[dn],F[dn],"o",color=C_DN,ms=4,label=f"S14 · P-34 descarga: F = {pd[0]:.2f}·Fz {pd[1]:+.0f} N, RMSE {ed:.0f} N")
ax[0].plot([0,600],[0,600],"k:",lw=1,label="1:1")
ax[0].set_xlabel("Fz AMTI (N)"); ax[0].set_ylabel("Fuerza celda (N)"); ax[0].set_xlim(0,600); ax[0].set_ylim(-20,640)
ax[0].set_title("Celda vs AMTI: S11 (celda sobre la AMTI) y S14 (con adaptador)",loc="left",fontsize=11)
ax[0].legend(frameon=False,fontsize=8,loc="upper left"); ax[0].grid(alpha=.25)
ax[1].plot(A[up],F[up]-A[up],"o",color=C_UP,ms=4,label="S14 · carga")
ax[1].plot(A[dn],F[dn]-A[dn],"o",color=C_DN,ms=4,label="S14 · descarga")
ax[1].axhline(0,color="k",lw=.8)
ax[1].set_xlabel("Fz AMTI (N)"); ax[1].set_ylabel("Error = celda − AMTI (N)"); ax[1].set_xlim(0,600)
ax[1].set_title("Error frente a la AMTI según la carga",loc="left",fontsize=11)
ax[1].legend(frameon=False,fontsize=8.5,loc="upper left"); ax[1].grid(alpha=.25)
ax[1].annotate("histéresis: ~35–40 N\nentre carga y descarga",xy=(205,0),xytext=(400,-38),fontsize=9,arrowprops=dict(arrowstyle="->"))
for a in ax:
    for s in ["top","right"]: a.spines[s].set_visible(False)
fig.text(0.01,0.01,"S11 (P-18): rectas de ajuste de las mesetas del informe de la S11, pasadas a N/N con Fz en lbf (P-25) y el factor nuevo de la celda (×0.931, P-31); franja = ±RMSE. Los archivos crudos de la AMTI de la S11 no están disponibles, por eso no se grafican sus puntos.",fontsize=7.5,color="#555")
plt.tight_layout(rect=(0,0.03,1,1)); plt.savefig("/mnt/user-data/outputs/amti/comparacion_S11_S14_celda_amti.png",dpi=110)
print(pu,eu,R2u,pd,ed,R2d,r_all)
for (lab,m,b,rm) in old: print(lab, m*k/L, b*k, rm*k)
