import zlib, struct, math, os
S=512
px=[[(0,0,0,0) for _ in range(S)] for _ in range(S)]
def blend(x,y,r,g,b,a=255):
    if 0<=x<S and 0<=y<S:
        px[y][x]=(r,g,b,a)
# rounded rect background
R=96
def inside_round(x,y):
    cx=min(max(x,R),S-1-R); cy=min(max(y,R),S-1-R)
    return (x-cx)**2+(y-cy)**2 <= R*R
for y in range(S):
    for x in range(S):
        if inside_round(x,y):
            t=(y/S)
            px[y][x]=(int(18+8*t),int(22+10*t),int(30+14*t),255)
# hook: arc circle center (256,230) radius 110 from angle -70 to 200 deg, thickness 26
cx,cy,rad=256,240,112
for y in range(S):
    for x in range(S):
        dx=x-cx; dy=y-cy
        d=math.hypot(dx,dy)
        ang=math.degrees(math.atan2(dy,dx))
        # arc from 110deg to 320deg (leaving gap bottom-right) and barb going down-left
        if abs(d-rad)<=18 and (110<=ang<=320 or ang<=-40):
            # red gradient
            px[y][x]=(214,75,75,255)
# barb: line from arc end at angle -40 to point
ex=cx+rad*math.cos(math.radians(-40)); ey=cy+rad*math.sin(math.radians(-40))
# actually put barb at start angle 110 (bottom-left) pointing left
sx=cx+rad*math.cos(math.radians(110)); sy=cy+rad*math.sin(math.radians(110))
bx,by=sx-52,sy+54
for y in range(S):
    for x in range(S):
        vx,vy=bx-sx,by-sy
        wx,wy=x-sx,y-sy
        t=max(0,min(1,(wx*vx+wy*vy)/(vx*vx+vy*vy)))
        d=math.hypot(wx-t*vx,wy-t*vy)
        if d<=15:
            px[y][x]=(214,75,75,255)
# white "OP" pixel font 5x7 at bottom
FONT={
 'O':["01110","10001","10001","10001","10001","10001","01110"],
 'P':["11110","10001","10001","11110","10000","10000","10000"],
}
sc=18
txt="OP"; tw=(5*sc+sc)*len(txt)-sc; th=7*sc
ox=(S-tw)//2; oy=352
for ci,ch in enumerate(txt):
    rows=FONT[ch]
    for ry,row in enumerate(rows):
        for rx,c in enumerate(row):
            if c=='1':
                for yy in range(ry*sc, (ry+1)*sc):
                    for xx in range(rx*sc,(rx+1)*sc):
                        X=ox+ci*(5*sc+sc)+xx; Y=oy+yy
                        if 0<=X<S and 0<=Y<S: px[Y][X]=(242,244,247,255)
raw=b''.join(b'\x00'+bytes([v for p in row for v in p]) for row in px)
def chunk(t,d):
    return struct.pack('>I',len(d))+t+d+struct.pack('>I',zlib.crc32(t+d)&0xffffffff)
png=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',S,S,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(raw,9))+chunk(b'IEND',b'')
out=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'work','apktool_base','res','drawable','openpudge_icon.png')
os.makedirs(os.path.dirname(out),exist_ok=True)
open(out,'wb').write(png)
print('icon',out,len(png))
