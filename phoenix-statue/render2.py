import os, sys, glob
sys.path.append(os.path.expanduser("~/workspace/pylib"))
import numpy as np, trimesh
from PIL import Image

OUT = os.path.expanduser("~/workspace/karlancer/phoenix-statue/final")
def color(name):
    if name.startswith(("01","02","03","04")): return (46,139,116)
    if name.startswith(("05","06","07","08","09","10","12","16b")): return (53,161,132)
    if name.startswith(("11","16")): return (201,138,61)
    if name.startswith(("13","14","17")): return (170,112,46)
    if name.startswith("18"): return (242,234,216)
    return (217,164,65)

meshes=[]
for f in sorted(glob.glob(os.path.join(OUT,"STL_parts","*.stl"))):
    m=trimesh.load(f)
    if hasattr(m,"geometry"): m=trimesh.util.concatenate(list(m.geometry.values()))
    meshes.append((os.path.basename(f)[:-4], np.asarray(m.vertices), np.asarray(m.faces)))

def render(fname, az_deg, el_deg, W=900, H=1250):
    az, el = np.radians(az_deg), np.radians(el_deg)
    # rotate about Z (azimuth, 0=front looking along -Y) then about X
    Rz=np.array([[np.cos(az),-np.sin(az),0],[np.sin(az),np.cos(az),0],[0,0,1]])
    Rx=np.array([[1,0,0],[0,np.cos(el),-np.sin(el)],[0,np.sin(el),np.cos(el)]])
    R=Rx@Rz
    img=np.full((H,W,3),248,np.uint8)
    zbuf=np.full((H,W),-1e18)
    scale=min(W/165, H/245)
    light=np.array([0.35,0.85,0.4]); light/=np.linalg.norm(light)
    for name,v,faces in meshes:
        vr=(R@(v-np.array([0,0,108])).T).T
        tris=vr[faces]
        n=np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0])
        ln=np.linalg.norm(n,axis=1,keepdims=True); ln[ln==0]=1; n=n/ln
        # face normal in original space for lighting: use rotated normal, light in view space
        shade=0.45+0.62*np.abs(n@light)
        base=np.array(color(name),float)
        # mottled patina per-vertex (smooth interpolation across triangles)
        vx=vr[faces]
        noise=0.5+0.5*np.sin(vx[:,:,0]*0.55+np.sin(vx[:,:,2]*0.8)*2.2)*np.sin(vx[:,:,2]*0.65+np.sin(vx[:,:,0]*0.45)*1.8)
        patina=np.array([34,150,122],float); bronze=np.array([196,132,58],float)
        is_green = base[1] > base[0]
        mix = (0.18+0.5*noise) if is_green else (0.62+0.33*noise)
        mottled = patina[None,None,:]*(1-mix[:,:,None]) + bronze[None,None,:]*mix[:,:,None]
        if name.startswith("18"):
            mottled=np.tile(base,(len(tris),3,1))
        cols=np.clip(mottled*shade[:,None,None],0,255)
        px=(tris[:,:,0]*scale+W/2)
        py=(H/2-tris[:,:,2]*scale)
        pz=tris[:,:,1]  # depth, larger = closer to viewer (front +Y)
        for i in range(len(tris)):
            x0,x1=int(max(0,np.floor(px[i].min()))),int(min(W-1,np.ceil(px[i].max())))
            y0,y1=int(max(0,np.floor(py[i].min()))),int(min(H-1,np.ceil(py[i].max())))
            if x1<x0 or y1<y0: continue
            xs,ys=np.meshgrid(np.arange(x0,x1+1),np.arange(y0,y1+1))
            (ax,ay),(bx,by),(cx,cy)=[(px[i,j],py[i,j]) for j in range(3)]
            den=(by-cy)*(ax-cx)+(cx-bx)*(ay-cy)
            if abs(den)<1e-9: continue
            w0=((by-cy)*(xs-cx)+(cx-bx)*(ys-cy))/den
            w1=((cy-ay)*(xs-cx)+(ax-cx)*(ys-cy))/den
            w2=1-w0-w1
            inside=(w0>=-0.001)&(w1>=-0.001)&(w2>=-0.001)
            if not inside.any(): continue
            depth=w0*pz[i,0]+w1*pz[i,1]+w2*pz[i,2]
            sub_z=zbuf[y0:y1+1,x0:x1+1]
            upd=inside&(depth>sub_z)
            if not upd.any(): continue
            sub_z[upd]=depth[upd]
            pix=(w0[:,:,None]*cols[i,0]+w1[:,:,None]*cols[i,1]+w2[:,:,None]*cols[i,2])
            # fine patina speckle (procedural, like cast bronze finish)
            hsh=np.sin((xs//5)*127.1+(ys//5)*311.7)*43758.5453
            speck=hsh-np.floor(hsh)
            gold=np.array([222,170,84],float); deep=np.array([18,92,76],float)
            pix=np.where((speck>0.93)[:,:,None], pix*0.8+gold[None,None,:]*0.2, pix)
            pix=np.where((speck<0.05)[:,:,None], pix*0.8+deep[None,None,:]*0.2, pix)
            img[y0:y1+1,x0:x1+1][upd]=np.clip(pix,0,255)[upd].astype(np.uint8)
    Image.fromarray(img).save(os.path.join(OUT,fname))
    print(fname)

render("preview_front.png",0,4)
render("preview_perspective.png",-32,10)
render("preview_side.png",90,4)
render("preview_back.png",180,6)
