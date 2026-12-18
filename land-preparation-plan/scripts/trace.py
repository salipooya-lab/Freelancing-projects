import cv2, numpy as np, json
im=cv2.imread('/home/hatch/workspace/user/media_library/image/IMG_20261218_161009_902.jpg')
b,g,r=[im[:,:,i].astype(int) for i in range(3)]
pink=((r>215)&(g>140)&(g<200)&(b>145)&(b<205)&(r-g>40)).astype(np.uint8)*255
core=cv2.erode(pink,np.ones((7,7),np.uint8))
n,lab,st,cen=cv2.connectedComponentsWithStats(core)
blocks=[]
for i in range(1,n):
    if st[i,4]<100: continue
    seed=(lab==i).astype(np.uint8)*255
    # reconstruct full block: geodesic dilation within pink
    m=seed.copy()
    for _ in range(10):
        m=cv2.dilate(m,np.ones((3,3),np.uint8))&pink
    m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
    cs,_=cv2.findContours(m,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)
    c=max(cs,key=cv2.contourArea)
    ap=cv2.approxPolyDP(c,2.5,True).reshape(-1,2)
    blocks.append(dict(bbox=cv2.boundingRect(c),pts=ap.tolist()))
blocks.sort(key=lambda d:(d['bbox'][1]//40,d['bbox'][0]))
# boundary
red=((r-g>35)&(r>170)&(g<200)).astype(np.uint8)*255
red=red&~cv2.dilate(pink,np.ones((3,3),np.uint8)) | ((r-g>35)&(g<160)).astype(np.uint8)*255
nb,lb,sb,_=cv2.connectedComponentsWithStats(red)
k=1+np.argmax(sb[1:,2]*sb[1:,3])
ring=(lb==k).astype(np.uint8)*255
ring=cv2.dilate(ring,np.ones((5,5),np.uint8))
ff=ring.copy();h,w=ff.shape;mask=np.zeros((h+2,w+2),np.uint8)
cv2.floodFill(ff,mask,(0,0),128)
inside=((ff!=128)).astype(np.uint8)*255
cs,_=cv2.findContours(inside,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)
c=max(cs,key=cv2.contourArea)
ap=cv2.approxPolyDP(c,3,True).reshape(-1,2)
json.dump(dict(blocks=blocks,boundary=ap.tolist()),open('work/trace_raw.json','w'))
print(len(blocks),'blocks; boundary',ap.tolist())
for j,bl in enumerate(blocks): print(j,bl['bbox'],bl['pts'])
