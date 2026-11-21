import sys, numpy as np, cadquery as cq, gmsh, skfem
from skfem import *
from skfem.models.elasticity import linear_elasticity, lame_parameters
from skfem.helpers import dot, sym_grad, eye, trace
E, NU = 3500.0, 0.35            # MPa, PLA
def submodelo(step, out):
    c=max(cq.importers.importStep(step).solids().vals(),key=lambda s:s.Volume())
    sub=c.intersect(cq.Solid.makeBox(48,23,36,pnt=cq.Vector(60,9,-137)))
    sols=sub.Solids(); sub=max(sols,key=lambda s:s.Volume())
    cq.exporters.export(cq.Workplane().add(sub), out); return sub
def malla(stepf, h):
    gmsh.initialize(); gmsh.option.setNumber("General.Terminal",0)
    vols=gmsh.model.occ.importShapes(stepf)
    if len(vols)>1: gmsh.model.occ.fuse([vols[0]],vols[1:])
    gmsh.model.occ.removeAllDuplicates(); gmsh.model.occ.synchronize()
    print("volumenes:",len(gmsh.model.getEntities(3)),flush=True)
    gmsh.option.setNumber("Mesh.MeshSizeMax",h); gmsh.option.setNumber("Mesh.MeshSizeMin",h/3)
    gmsh.option.setNumber("Mesh.MeshSizeFromCurvature",12)
    gmsh.model.mesh.generate(3)
    nt,nc,_=gmsh.model.mesh.getNodes(); X=nc.reshape(-1,3)
    et,tags,conn=gmsh.model.mesh.getElements(3)
    T=np.array(conn[0],dtype=int).reshape(-1,4)
    idx=np.zeros(int(nt.max())+1,dtype=int); idx[nt.astype(int)]=np.arange(len(nt))
    gmsh.finalize()
    Tn=idx[T]; used=np.unique(Tn); remap=-np.ones(len(X),int); remap[used]=np.arange(len(used))
    return MeshTet(X[used].T, remap[Tn].T)
def resolver(m, holes, ytop, caso, F=10.0):
    e=ElementVector(ElementTetP2()); ib=Basis(m,e)
    lam,mu=lame_parameters(E,NU)
    K=asm(linear_elasticity(lam,mu),ib)
    fb=m.facets_satisfying(lambda x: np.ones(x.shape[1],bool), boundaries_only=True)
    mid=m.p[:,m.facets[:,fb]].mean(axis=1)
    f=np.zeros(K.shape[0])
    for (hx,hz) in holes:
        r=np.hypot(mid[0]-hx, mid[2]-hz)
        if caso=="vertical":   # cabeza del tornillo jala hacia -y sobre la corona superior
            sel=fb[(abs(mid[1]-ytop)<0.05)&(r>1.75)&(r<3.0)]; d=np.array([0,-1,0])
        else:                  # empuje del tornillo sobre el agujero
            sel=fb[(r<1.85)&(mid[1]>9.4)&(mid[1]<ytop+0.1)]; d=np.array([1,0,0]) if caso=="x" else np.array([0,0,1])
        fbas=FacetBasis(m,e,facets=sel)
        area=asm(Functional(lambda w: 1.0+0*w.x[0]),fbas)
        t=F/area
        f+=asm(LinearForm(lambda v,w: t*dot(np.array(d)[:,None,None]*np.ones_like(w.x[0])[None],v)),fbas)
    fixed=ib.get_dofs(lambda x: x[0]<60.05).all()
    import pyamg, scipy.sparse.linalg as spla
    Kc,fc,xc,I=condense(K,f,D=fixed)
    nd=K.shape[0]; comp=np.zeros(nd,int)
    for k,nm in enumerate(['u^1','u^2','u^3']): comp[ib.get_dofs().all(nm)]=k
    X=ib.doflocs; Bm=np.zeros((nd,6))
    for k in range(3): Bm[comp==k,k]=1
    x,y,z=X
    Bm[comp==1,3]=-z[comp==1]; Bm[comp==2,3]=y[comp==2]
    Bm[comp==0,4]=z[comp==0];  Bm[comp==2,4]=-x[comp==2]
    Bm[comp==0,5]=-y[comp==0]; Bm[comp==1,5]=x[comp==1]
    ml=pyamg.smoothed_aggregation_solver(Kc.tocsr(),B=Bm[I],max_coarse=500)
    res=[]
    xs=ml.solve(fc,tol=1e-9,accel="cg",maxiter=400,residuals=res)
    print("    iter",len(res),"res",res[-1]/res[0],flush=True)
    u=np.zeros(K.shape[0]); u[I]=xs
    # von Mises en los puntos de cuadratura
    ib0=Basis(m,e,intorder=2); du=ib0.interpolate(u)
    eps=sym_grad(du); tr=eps[0,0]+eps[1,1]+eps[2,2]
    s=2*mu*eps+lam*tr*np.eye(3)[:,:,None,None]
    vm=np.sqrt(0.5*((s[0,0]-s[1,1])**2+(s[1,1]-s[2,2])**2+(s[2,2]-s[0,0])**2)+3*(s[0,1]**2+s[1,2]**2+s[0,2]**2))
    xq=ib0.global_coordinates().value
    # excluir 0.6 mm alrededor de las zonas cargadas (singularidad de contacto)
    near=np.zeros(vm.shape,bool)
    for (hx,hz) in holes: near|=np.hypot(xq[0]-hx,xq[2]-hz)<3.6
    vmf=np.where(near,0,vm)
    k=np.unravel_index(np.argmax(vmf),vm.shape)
    umax=np.abs(u.reshape(-1,3) if False else u).max()
    disp=ib.interpolate(u)
    return vmf.max(), xq[:,k[0],k[1]], np.percentile(vm[~near],99.9), vm.max(), np.abs(u).max()
if __name__=="__main__":
    step,label,dx,ytop=sys.argv[1],sys.argv[2],float(sys.argv[3]),float(sys.argv[4])
    sub=submodelo(step,f"sub_{label}.step")
    m=malla(f"sub_{label}.step",1.2)
    print(label,"nodos",m.p.shape[1],"tets",m.t.shape[1],flush=True)
    holes=[(92.1+dx,-109.3),(92.2+dx,-129.3)]
    for caso in ["vertical","x","z"]:
        vmax,loc,p999,vall,um=resolver(m,holes,ytop,caso)
        print(f"  {caso:8s}: VM max (fuera de las orejas) {vmax:6.2f} MPa en x={loc[0]:.1f} y={loc[1]:.1f} z={loc[2]:.1f} | p99.9 {p999:5.2f} | VM max total {vall:6.2f} | desplaz max {um*1000:.1f} um",flush=True)
