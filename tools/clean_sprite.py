"""clean_sprite.py: cuts the white background out of sprite pictures (JPEGs) for sprites/extra/.
Re-run it after adding a new sprite: it rebuilds every file in sprites/extra/ from the uploads."""
import sys
from collections import deque
from PIL import Image
import numpy as np
U='/root/.claude/uploads/b4a34188-f336-5936-9cd2-c0582cb812ff/'
def bgmask(a, lo=200, sat=38):
    mn=a[...,:3].min(-1).astype(int); mx=a[...,:3].max(-1).astype(int)
    return (mn>lo)&((mx-mn)<sat)
def flood(cand):
    h,w=cand.shape; out=np.zeros_like(cand); q=deque()
    for x in range(w):
        for y in (0,h-1):
            if cand[y,x] and not out[y,x]: out[y,x]=1; q.append((y,x))
    for y in range(h):
        for x in (0,w-1):
            if cand[y,x] and not out[y,x]: out[y,x]=1; q.append((y,x))
    while q:
        y,x=q.popleft()
        for dy,dx in ((1,0),(-1,0),(0,1),(0,-1)):
            ny,nx=y+dy,x+dx
            if 0<=ny<h and 0<=nx<w and cand[ny,nx] and not out[ny,nx]: out[ny,nx]=1; q.append((ny,nx))
    return out
def comps(m):
    h,w=m.shape; lab=np.zeros((h,w),int); n=0; sizes=[]
    for y in range(h):
        for x in range(w):
            if m[y,x] and not lab[y,x]:
                n+=1; q=deque([(y,x)]); lab[y,x]=n; c=0
                while q:
                    cy,cx=q.popleft(); c+=1
                    for dy,dx in ((1,0),(-1,0),(0,1),(0,-1)):
                        ny,nx=cy+dy,cx+dx
                        if 0<=ny<h and 0<=nx<w and m[ny,nx] and not lab[ny,nx]: lab[ny,nx]=n; q.append((ny,nx))
                sizes.append(c)
    return lab,sizes
def clean(im, pockets=False):
    a=np.array(im.convert('RGBA')); 
    bg=flood(bgmask(a))
    if pockets:  # enclosed pure-white pockets (e.g. inside a halo ring)
        cand=bgmask(a,232,25)&~bg; lab,sz=comps(cand)
        for i,s in enumerate(sz,1):
            if s>=25: bg|=(lab==i)
    # light fringe left by JPEG next to the background
    for _ in range(3):
        nb=np.zeros_like(bg); nb[1:]|=bg[:-1]; nb[:-1]|=bg[1:]; nb[:,1:]|=bg[:,:-1]; nb[:,:-1]|=bg[:,1:]
        bg|=nb&bgmask(a,175,45)
    a[bg]=(0,0,0,0)
    # drop tiny light specks floating in the background
    op=a[...,3]>0; lab,sz=comps(op)
    for i,s in enumerate(sz,1):
        if s<12:
            m=lab==i
            if a[m][:,:3].min(-1).mean()>120 or s<4: a[m]=(0,0,0,0)
    out=Image.fromarray(a); bb=out.getbbox(); return out.crop(bb)
def split(im, top=0.0):
    a=np.array(im.convert('RGB')); h,w,_=a.shape; a=a[int(h*top):]
    fg=~bgmask(np.dstack([a,np.full(a.shape[:2],255,np.uint8)]),200,38)
    col=fg.sum(0); lo,hi=int(w*.38),int(w*.62); c=lo+int(np.argmin(col[lo:hi]))
    t=int(h*top); return im.crop((0,t,c,h)), im.crop((c,t,w,h))
def save(im,n,h=360):
    if im.height>h: im=im.resize((max(1,round(im.width*h/im.height)),h),Image.LANCZOS)
    im.save(f'sprites/extra/{n}.webp','WEBP',quality=90,method=6); print(n,im.size)
L=lambda f: Image.open(U+f+'-image.jpg')
save(clean(L('84ef74ff')),'c0140'); save(clean(L('f871db56')),'c0141'); save(clean(L('72315823')),'hole_v3')
save(clean(L('66b14f77'),True),'hole_devil')
a,d=split(L('5ce4ff7e'),.15); save(clean(a),'c0140_atk'); save(clean(d),'c0140_ko')
a,d=split(L('0ccbcfb0'),.15); save(clean(a),'hole_atk'); save(clean(d),'hole_ko')
a,d=split(L('351194e1')); save(clean(a,True),'hole_devil_atk'); save(clean(d,True),'hole_devil_ko')
a,d=split(L('920a0aea')); save(clean(a,True),'hole_devil_atk2'); save(clean(d,True),'hole_devil_ko2')
