"""Wave 74 native term-placenta and three-vessel cord author.
Copyright (c) 2026 Timothy Charles Holborn
CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from math import sin, cos, pi, sqrt, exp, dist, acos, degrees
from pathlib import Path
from struct import unpack_from, iter_unpack
from importlib.util import spec_from_file_location, module_from_spec
from functools import lru_cache
import io
import json
import os
import re
import subprocess
import sys
sys.dont_write_bytecode=True


def sha(path):
    with Path(path).open("rb") as stream:
        from hashlib import file_digest
        return file_digest(stream,"sha256").hexdigest()

def native(args, log, check=True):
    if sha(SYNTH) != SYNTH_SHA:
        raise RuntimeError("Pinned Synth executable digest changed")
    env = dict(os.environ,SYNTH_INPUT_ROOT=r"C:\github",SYNTH_OUTPUT_ROOT=str(HERE))
    result = subprocess.run([str(SYNTH),*map(str,args)],cwd=HERE,env=env,
                            capture_output=True,encoding="utf-8",timeout=2400)
    log.write_text(result.stdout+"\n"+result.stderr,encoding="utf-8")
    if check and result.returncode:
        raise RuntimeError(f"Pinned Synth failed ({result.returncode}), see {log}")
    return result

def invoke(name, operation, args):
    return f'let {name} = capability.invoke("hypermedia.{operation}", {args});'

def source(blocks, resources, inputs=()):
    files=[f'{{key:"{filename}",resource:{resource}}}' for filename,resource in resources.items()]
    files += [f'{{key:"{name}",kind:"{kind}",input:"{name}"}}' for name,kind in inputs]
    return "\n".join([*blocks,"let mut asset = {files:["+",\n".join(files)+"]};",""])

def preflight(vibe):
    denied = r'boolean_3d"\s*,\s*\{[^}]*op\s*:\s*"union"|seal_leaf_assembly_10d|compile_vertebrate_anatomy_10d|import_mesh|fovea_cutter|scale\s*:\s*\[\s*-\d'
    if re.search(denied,vibe):
        raise RuntimeError("Generated Vibe contains a forbidden operation")

def execute_vibe(folder,vibe,out,inputs=()):
    folder.mkdir(parents=True,exist_ok=True)
    preflight(vibe)
    file=folder/"source.vibe"
    if file.exists() and file.read_text(encoding="utf-8") != vibe:
        raise RuntimeError(f"Retain existing source and use a new run: {file}")
    if (folder/out).exists():
        if not (folder/"export").is_dir():
            raise RuntimeError(f"Existing native bundle lacks its export: {folder/out}")
        return
    file.write_text(vibe,encoding="utf-8")
    args=["produce","--profile","files","--quality-profile","production16","--source",file]
    for key,kind,path in inputs:
        args.extend(["--input",key,kind,path])
    native([*args,"--out",folder/out,"--export-dir",folder/"export"],folder/"produce.log")

def inspect_leaf(path):
    raw = path.read_bytes()
    if raw[:6] != b"10d\0\2\0":
        raise RuntimeError(f"Expected v2 10D: {path}")
    table, count = unpack_from("<II", raw, 56)
    sections = {}
    for row in range(table, table + count*24, 24):
        offset, length = unpack_from("<II", raw, row+4)
        sections[raw[row]] = raw[offset:offset+length]
    identity = sections[15]
    typed = {unpack_from("<H", identity, row+8)[0]
             for row in range(112, len(identity), 48)}
    mesh = sections[1]
    flags, vertices, triangles = unpack_from("<HxxII", mesh)
    end = 40 + 6*vertices
    points = list(iter_unpack("<HHH", mesh[40:end]))
    faces = [tuple(points[index] for index in tri)
             for tri in iter_unpack("<HHH" if flags & 1 else "<III", mesh[end:])]
    edges = Counter()
    directed = Counter()
    incident = defaultdict(list)
    for index, (a, b, c) in enumerate(faces):
        for vertex in (a, b, c):
            incident[vertex].append(index)
        for edge in ((a,b), (b,c), (c,a)):
            edges[tuple(sorted(edge))] += 1
            directed[edge] += 1
    pending = set(range(len(faces)))
    shells = []
    while pending:
        active = [pending.pop()]
        six_volume = 0
        size = 0
        while active:
            i = active.pop()
            a, b, c = faces[i]
            size += 1
            six_volume += (a[0]*(b[1]*c[2]-b[2]*c[1])
                           - a[1]*(b[0]*c[2]-b[2]*c[0])
                           + a[2]*(b[0]*c[1]-b[1]*c[0]))
            for point in (a, b, c):
                for neighbor in incident[point]:
                    if neighbor in pending:
                        pending.remove(neighbor)
                        active.append(neighbor)
        shells.append({"triangles": size, "signedSixVolumeQuantized": six_volume})
    return {
        "meshTriangles": triangles, "meshVertices": vertices,
        "coordinateWeldedVertices": len(set(points)), "coordinateWeldedEdges": len(edges),
        "coordinateWeldedEulerCharacteristic": len(set(points))-len(edges)+triangles,
        "hasHolo": 0x306 in typed, "hasSdfb": 0x307 in typed and 0x18 in sections,
        "hasCbld": 0x305 in typed, "hasSkl2": 0x10 in sections, "hasAref": 0x301 in typed,
        "boundaryEdges": sum(n == 1 for n in edges.values()),
        "nonmanifoldEdges": sum(n > 2 for n in edges.values()),
        "unbalancedEdges": sum(directed[a,b] != directed[b,a] for a,b in edges),
        "degenerateFaces": sum(len(set(face)) < 3 for face in faces),
        "shells": sorted(shells, key=lambda shell: abs(shell["signedSixVolumeQuantized"]), reverse=True),
    }

def save(path, data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps({**RIGHTS,**data},indent=2)+"\n",encoding="utf-8")

def sha_mesh(path):
    raw=path.read_bytes()
    table,count=unpack_from("<II",raw,56)
    for row in range(table,table+count*24,24):
        if raw[row]==1:
            offset,length=unpack_from("<II",raw,row+4)
            return sha256(raw[offset:offset+length]).hexdigest()
    raise RuntimeError(f"No inline mesh in {path}")

def decode_geometry(path):
    raw=path.read_bytes()
    table,count=unpack_from("<II",raw,56)
    entry=next(row for row in range(table,table+count*24,24) if raw[row]==1)
    offset,length=unpack_from("<II",raw,entry+4)
    mesh=raw[offset:offset+length]
    flags,_,nv,nt,*bounds=unpack_from("<HHII6f",mesh)
    end=40+nv*6
    coords=[tuple(lo+(hi-lo)*k/65535 for lo,hi,k in zip(bounds[:3],bounds[3:],vertex))
            for vertex in iter_unpack("<HHH",mesh[40:end])]
    faces=list(iter_unpack("<HHH" if flags&1 else "<III",mesh[end:]))
    if len(faces)!=nt:
        raise RuntimeError(f"Unexpected section mesh layout for {path}")
    return coords,faces

def section_contours(mesh, plane):
    points, faces = mesh
    distances=[sum(a*b for a,b in zip(p,plane))+plane[3] for p in points]
    pivot=max(range(3),key=lambda i:abs(plane[i]))
    u,v=[i for i in range(3) if i != pivot]
    links=defaultdict(set)
    for a,b,c in faces:
        cross=[]
        for i,j in ((a,b),(b,c),(c,a)):
            di,dj=distances[i],distances[j]
            if (di < 0)==(dj < 0):
                continue
            t=di/(di-dj)
            cross.append(tuple(round(points[i][k]+t*(points[j][k]-points[i][k]),8) for k in (u,v)))
        if len(cross)==2 and cross[0] != cross[1]:
            a,b=cross
            links[a].add(b)
            links[b].add(a)
    if any(len(adj)!=2 for adj in links.values()):
        raise ValueError("Non-closed section intersection")
    unseen=set(links)
    rings=[]
    while unseen:
        first=unseen.pop()
        ring=[first]
        prev,current=first,min(links[first])
        while current != first:
            unseen.remove(current)
            ring.append(current)
            prev,current=current,next(p for p in links[current] if p!=prev)
        rings.append(ring)
    def inside(point, ring):
        x,y=point
        return sum((a[1]>y)!=(b[1]>y) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]
                   for a,b in zip(ring,ring[1:]+ring[:1]))%2
    results=[]
    for ring in rings:
        nested=sum(inside(ring[0],other) for other in rings if other is not ring)%2==1
        area=abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(ring,ring[1:]+ring[:1])))/(2*abs(plane[pivot]))
        mins=[min(p[k] for p in ring) for k in range(2)]
        maxs=[max(p[k] for p in ring) for k in range(2)]
        results.append(dict(enclosedPositiveContour=nested,areaM2=area,
                            axes=[u,v],boundsM=[mins,maxs],vertices=len(ring)))
    return sorted(results,key=lambda row:-row["areaM2"])

def pin(path):
    return {"path":path.resolve().as_posix(),"sha256":sha(path),"bytes":path.stat().st_size}

def write_doc(run, name, content):
    path=run/name
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(content,encoding="utf-8")

def read_cbor(stream):
    # QBDL v1 writes a definite-length CBOR footer.
    def take(count):
        data = stream.read(count)
        if len(data) != count:
            raise ValueError("Truncated CBOR footer")
        return data

    header = take(1)[0]
    kind, extra = divmod(header, 32)
    if extra >= 28:
        raise ValueError("Unsupported CBOR header")
    value = extra if extra < 24 else int.from_bytes(take(1 << (extra - 24)), "big")
    if kind == 0:
        return value
    if kind == 1:
        return -1 - value
    if kind == 2:
        return take(value)
    if kind == 3:
        return take(value).decode("utf-8")
    if kind == 4:
        return [read_cbor(stream) for _ in range(value)]
    if kind == 5:
        return {read_cbor(stream): read_cbor(stream) for _ in range(value)}
    if kind == 7 and extra in (20, 21, 22):
        return {20: False, 21: True, 22: None}[extra]
    raise ValueError("Unsupported CBOR type in package index")

def verify_hmc_members(bundle, export, names):
    """Verify native bundle contents against their indexed and exported bytes."""
    verified = {}
    with bundle.open("rb") as stream:
        header = stream.read(64)
        version, flags, count, start, size, total = unpack_from("<HHIQQQ", header, 4)
        if header[:4] != b"QBDL" or version != 1 or total != bundle.stat().st_size or start+size != total:
            raise RuntimeError(f"Invalid QBDL bundle structure: {bundle}")
        stream.seek(start)
        index = io.BytesIO(stream.read(size))
        rows = read_cbor(index)
        entries = {row["key"]:row for row in rows}
        if count != len(entries) or index.tell() != size:
            raise RuntimeError(f"Invalid QBDL member index: {bundle}")
        for name in names:
            key = "outputs/" + name
            row = entries[key]
            offset,length = row["offset"],row["length"]
            if offset < 64 or offset%(4096 if flags & 1 else 64) or offset+length > start:
                raise RuntimeError(f"Invalid QBDL member extent: {key}")
            stream.seek(offset)
            data = stream.read(length)
            digest = sha256(data).hexdigest()
            if digest != bytes(row["sha256"]).hex() or digest != sha(export/name):
                raise RuntimeError(f"QBDL member digest mismatch: {key}")
            verified[key] = digest
    return verified

def vibe_data(obj):
    return re.sub(r'"([A-Za-z_][A-Za-z_0-9]*)":', r'\1:', json.dumps(obj,separators=(",",":")))

def sq(value):
    return json.dumps(value,ensure_ascii=False)

def claim(iri, predicate, obj):
    return f"<{iri}> {predicate} {obj} .\n"

def q_hash(iri):
    value=0xcbf29ce484222325
    for char in iri.encode("utf-8"):
        value=((value^char)*0x100000001b3)&0xffffffffffffffff
    return value&0x0fffffffffffffff

def decode_field(field):
    from itertools import product
    from functools import lru_cache
    raw=field.read_bytes()
    version,encoding,count=unpack_from("<HBxI",raw,4)
    if raw[:4]!=b"SDFB" or version not in (2,3) or encoding!=1:
        raise ValueError("Unrecognized native sparse signed field")
    origin=unpack_from("<3f",raw,12)
    basis=unpack_from("<3f",raw,24)
    scale=unpack_from("<f",raw,36)[0]
    stride=(len(raw)-64)//count
    bricks={}
    for byte in range(64,len(raw),stride):
        x,y,z,level=unpack_from("<IIIB",raw,byte)
        bricks[(level,x,y,z)]=byte+64
    top=max(row[0] for row in bricks)
    shape=tuple((n*8-1)*2**top+1 for n in unpack_from("<3I",raw,40))
    spacing=tuple(d/2**top for d in basis)
    @lru_cache(maxsize=180000)
    def sdf(index,level=top):
        x,y,z=index
        key=(level,x//8,y//8,z//8)
        if key in bricks:
            idx=x%8+8*(y%8)+64*(z%8)
            value=unpack_from("<h",raw,bricks[key]+2*idx)[0]
            if value:
                return value*scale
            occupied=raw[bricks[key]+1024+idx//8]&(1<<(idx%8))
            return (-.25 if occupied else .25)*scale
        if level==0:
            return 32767*scale
        axes=[[(v//2,1.)] if not v%2 else [(v//2,.5),(v//2+1,.5)] for v in index]
        return sum(wx*wy*wz*sdf((i,j,k),level-1) for (i,wx),(j,wy),(k,wz) in product(*axes))
    def metres(p):
        return tuple(o+i*d for i,o,d in zip(p,origin,spacing))
    def index(p):
        return tuple(max(0,min(n-1,round((w-o)/d))) for w,o,d,n in zip(p,origin,spacing,shape))
    return shape, spacing, sdf, metres, index

def flood_14(start, shape, signed, metres, permitted=lambda p:True, target=None):
    from collections import deque
    from itertools import product
    if signed(start)<=0:
        raise RuntimeError(f"Signed flood seed is not positive: {metres(start)}")
    axial=[tuple(sign*j for j in edge) for edge in product((0,1),repeat=3) if any(edge) for sign in (-1,1)]
    queued=deque((start,)); prev={start:None}
    boundary=False
    while queued:
        point=queued.popleft()
        boundary|=any(i in (0,n-1) for i,n in zip(point,shape))
        if point==target:
            path=[point]
            while prev[path[-1]] is not None:
                path.append(prev[path[-1]])
            return dict(reachedTarget=True,visited=len(prev),pathM=[metres(p) for p in path[::-1]])
        for edge in axial:
            candidate=tuple(i+d for i,d in zip(point,edge))
            if (candidate not in prev and all(0<=i<n for i,n in zip(candidate,shape))
                    and permitted(metres(candidate)) and signed(candidate)>0):
                prev[candidate]=point
                queued.append(candidate)
    pts=[metres(p) for p in prev]
    extrema=[tuple(f(p[c] for p in pts) for c in range(3)) for f in (min,max)]
    return dict(reachedTarget=False,visited=len(prev),boundaryEscape=boundary,boundsM=extrema)

def bind(run, pairs):
    bindings=[]
    for key,kind,path in pairs:
        alias=f"bound-{len(bindings)}"+Path(key).suffix
        bindings.append((key,kind,alias,path))
    blocks=HEADER.copy()
    files=[f'{{key:{sq(key)},kind:{sq(kind)},input:{sq(alias)}}}' for key,kind,alias,_ in bindings]
    vibe="\n".join([*blocks, "let mut asset = {files:["+",\n".join(files)+"]};",""])
    execute_vibe(run,vibe,SLUG+".hmc",[(a,k,p) for _,k,a,p in bindings])
    return [row[0] for row in bindings]

def sparql(run,vault,statement,tag,limit=320):
    result=native(["sparql","--vault",vault,"--query",statement,"--format","json","--limit",limit],run/(tag+".log"))
    return json.loads(result.stdout)["bindings"]


HERE=Path(__file__).resolve().parent
SYNTH=Path("C:/github/synth/target-prod/debug/synth.exe")
SYNTH_SHA="8f482ddbda9bf10644d927b88e6f6a25159f6f4ace2f8bcd087a06382a177e04"
PRIOR=Path("C:/github/synth/production/anatomy-wave69/dev-term-placenta-cord-r2")
SLUG="term-discoid-placenta-maternal-cotyledons-chorionic-plate-and-helical-three-vessel-umbilical-cord-skl2"
ASSET="urn:qualia:anatomy:medical-atlas:development:placenta:"+SLUG+":r3"
JOB="DEV-TERM-PLACENTA-CORD"
PRODUCER="w74-p8-dev-term-placenta-umbilical-vessels"
NS="https://schema.qualiadb.org/medical-atlas#"
MEMBER="outputs/"+SLUG+".10d"
RIGHTS={"copyright":"Copyright (c) 2026 Timothy Charles Holborn","license":"CC BY-NC-ND 4.0","licenseUrl":"https://creativecommons.org/licenses/by-nc-nd/4.0/"}
NOTICE="# "+RIGHTS["copyright"]+"\n# "+RIGHTS["license"]+" "+RIGHTS["licenseUrl"]+"\n"
HEADER=["// "+RIGHTS["copyright"],"// "+RIGHTS["license"]+" "+RIGHTS["licenseUrl"],'requires [capability("capability.invoke")];']
CAVITIES={"vein":ASSET+"#umbilical-vein-oxygenated-lumen",
 "arteries":ASSET+"#paired-umbilical-arteries-lumen",
 "maternal":ASSET+"#placental-cotyledon-intervillous-chamber"}
NEUTRAL=ASSET+"#unassigned-mixed-compartment-control"
WALL=ASSET+"#placental-tissue-and-umbilical-wall"
ROUTES=("vein","artery-a","artery-b")
ROUTE_PHASE={"vein":0.,"artery-a":2*pi/3,"artery-b":4*pi/3}
C0=.0215
C1=.1505
START=.0235
END=.1485
PITCH=.050
MID=.087
DISK=[
 (-.0150,.089,.081),(-.0140,.091,.084),(-.0120,.094,.086),(-.0080,.100,.091),
 (-.0030,.105,.094),(.0014,.106,.095),(.0060,.103,.093),(.0100,.099,.090),
 (.0134,.090,.080),(.0162,.075,.066),(.0182,.050,.043),(.0191,.022,.018),
]
INTERVILLOUS=[
 (-.0104,.050,.044),(-.0093,.062,.057),(-.0067,.074,.066),(-.0035,.083,.074),(.000,.087,.078),
 (.004,.086,.077),(.0074,.083,.075),(.0104,.075,.067),(.0129,.061,.054),(.0143,.043,.037),(.0148,.019,.017),
]
EXACT={"transverse-umbilical-cord":(0.,1.,0.,-MID),"sagittal-placental-disk":(0.,0.,1.,0.),
 "oblique-chorionic-cord-insertion":(.2214037214,.9627023644,.1559857279,-.0182)}
CUTS={"transverse-umbilical-cord-oxygenated-vein":("window-vein","vein",(0.,1.,0.,-MID),"transverse-umbilical-cord"),
 "transverse-umbilical-cord-artery-a":("window-artery-a","arteries",(0.,1.,0.,-MID),"transverse-umbilical-cord"),
 "transverse-umbilical-cord-artery-b":("window-artery-b","arteries",(0.,1.,0.,-MID),"transverse-umbilical-cord"),
 "sagittal-placental-disk-maternal-intervillous-oblique":("maternal","maternal",(.075,.995,.063,-.0078),"sagittal-placental-disk")}

def ring(y,x,z,rx,rz,count,harmonic=0.,phase=0.):
    result=[]
    for i in range(count):
        a=2*pi*i/count
        factor=1+harmonic*(cos(3*a+phase)+.38*sin(5*a-phase)+.21*cos(8*a+phase))
        result.append((round(x+rx*cos(a)*factor,10),round(y,10),round(z-rz*sin(a)*factor,10)))
    return result

def rings_from_profile(profile,count=80,harmonic=.024):
    return [ring(y,0.,0.,rx,rz,count,harmonic,.34+y*22.) for y,rx,rz in profile]

def loft(rows,name,rings,inside=False):
    outward=rings if inside else [r[:1]+r[:0:-1] for r in rings]
    rows.append(invoke(name,"manifold.loft","{sections:"+vibe_data(outward)+',interpolation:"linear",caps:true}'))
    return name

def combine(rows,name,parts):
    rows.append(invoke(name,"manifold.sweep_assembly_profile","{parts:["+",".join(f'{{key:"{p}",mesh:{p},shading:"smooth"}}' for p in parts)+"]}"))
    return name+".mesh"

def difference(rows,name,outer,inner):
    rows.append(invoke(name,"manifold.boolean_3d",f'{{a:{outer},b:{inner},op:"difference"}}'))
    return name

def norm(v):
    n=sqrt(sum(x*x for x in v))
    return tuple(x/n for x in v)

def sub(a,b):
    return tuple(p-q for p,q in zip(a,b))

def vcross(a,b):
    return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])

def tube(rows,name,centres,radii,segments=20,inside=False):
    rings=[]
    for i,(c,r) in enumerate(zip(centres,radii)):
        axis=norm(sub(centres[min(i+1,len(centres)-1)],centres[max(i-1,0)]))
        chosen=(0.,1.,0.) if abs(axis[1])<.9 else (1.,0.,0.)
        u=norm(vcross(chosen,axis))
        v=vcross(u,axis)
        rings.append([tuple(c[k]+r*(u[k]*cos(-2*pi*j/segments)+v[k]*sin(-2*pi*j/segments)) for k in range(3)) for j in range(segments)])
    return loft(rows,name,rings,inside=inside)

def lobe_centres():
    simple=[]
    for group,n,rad in ((0,6,.035),(1,12,.070)):
        for i in range(n):
            a=2*pi*(i+.23*group)/n
            simple.append((rad*cos(a)*1.06,rad*sin(a)*.94,a,group))
    return simple

def placental_disk(rows,details=True,selected=False):
    outer=loft(rows,"disk_outer",rings_from_profile(DISK,96,.033))
    inner=loft(rows,"intervillous_fluid",rings_from_profile(INTERVILLOUS,88,.025))
    disk=difference(rows,"disk_maternal_wall",outer,inner)
    angles=[.20+5.70*i/100 for i in range(101)]
    sine_centre=[(.096*cos(a),.0017+.0007*sin(3*a),.086*sin(a)) for a in angles]
    sine_radii=[.0011+.0019*sin(pi*i/100)**.40 for i in range(101)]
    if not selected:
        sinus=tube(rows,"marginal_sinus",sine_centre,sine_radii,20)
        disk=difference(rows,"disk_physical",disk,sinus)
    return combine(rows,"placenta_chart",[disk,*peripheral_tissue(rows,details)])

def peripheral_tissue(rows,details=True):
    physical=[]
    for i,(x,z,a,group) in enumerate(lobe_centres()):
        width=(.0144 if group else .0138)*(1+.055*sin(1.65*i))
        depth=.0077+.0024*(.5+.5*sin(i*1.93+.8))
        if details:
            profile=[(-.01523-depth,.34),(-.01523-.85*depth,.67),(-.01523-.62*depth,.91),
                     (-.01523-.34*depth,1.),(-.01523-.12*depth,.90),(-.01523,.65)]
            physical.append(loft(rows,"basal_cotyledon_"+str(i+1),
                 [ring(y,x,z,width*r,.94*width*r,44,.10,a+1.96*i) for y,r in profile]))
        profile=[(-.0076,.32),(-.0066,.70),(-.0048,1.),(-.003,.89),(-.0003,.68),(.0015,.46),(.0037,.22)]
        width=.0054+.0015*cos(i*.78)
        physical.append(loft(rows,"villous_body_"+str(i+1),[ring(y,x*.80,z*.82,width*r,width*r*.92,38,.22,a+i) for y,r in profile]))
    return physical

def cord_axis(y):
    t=(y-C0)/(C1-C0)
    return .013+.014*t*t+.0045*sin(pi*t), .004+.011*t*t-.004*sin(2*pi*t)

def vessel_centre(name,y):
    x,z=cord_axis(y)
    a=2*pi*(y-START)/PITCH+ROUTE_PHASE[name]+.38
    r=(.00375 if name=="vein" else .00425)*(1+.025*cos((y-START)*85.))
    return x+r*cos(a),z+r*sin(a)

def vessel_radius(name,y):
    nominal=.00277 if name=="vein" else .00194
    return nominal*(1+.039*cos(108*(y-START)+ROUTE_PHASE[name]))

def cord_stations(lo,hi):
    return sorted({round(lo,7),round(hi,7),*(round(START+.00125*i,7) for i in range(101) if lo<=START+.00125*i<=hi)})

def vessel_rings(name,lo,hi):
    return [ring(y,*vessel_centre(name,y),vessel_radius(name,y),
        vessel_radius(name,y)*(.92 if name=="vein" else .96),40,.017,2*pi*y/PITCH) for y in cord_stations(lo,hi)]

def cord_body(rows):
    ys=[C0,*cord_stations(START,END),C1]
    outer=loft(rows,"cord_jelly_outer",
       [ring(y,*cord_axis(y),.00925*(1+.032*cos(y*64.)),.0088*(1+.039*sin(y*67.)),56,.075,2*pi*y/PITCH) for y in ys])
    for i,name in enumerate(ROUTES):
        contour=loft(rows,"original_"+name.replace("-","_"),vessel_rings(name,START,END))
        outer=difference(rows,"cord_with_channels_"+str(i+1),outer,contour)
    return outer

def chorionic_tree(rows):
    tubes=[]
    for i in range(9):
        a=2*pi*i/9+.095*sin(i*1.83)
        path=[]
        radii=[]
        for j in range(16):
            t=j/15
            r=.0128+.073*t
            theta=a+.085*sin(2.8*t+i*.55)*t
            y=.0207+.0052*sin(pi*t)-.0031*t+.0017*(1.-t)**6
            path.append((.013+r*cos(theta),y,.004+r*sin(theta)*.91))
            radii.append(.00142*(1-.54*t))
        tubes.append(tube(rows,"fetal_ray_"+str(i),path,radii))
        for side in (-1,1):
            branch=[]
            thickness=[]
            for j in range(11):
                d=j/10
                theta=a+side*(.052+.113*d)
                r=.045+.045*d
                branch.append((.013+r*cos(theta),.0271-.0062*d+.0009*side+.00135*(1.-d)**2,.004+r*sin(theta)*.91))
                thickness.append(.00063*(1-.57*d))
            tubes.append(tube(rows,"fetal_branch_"+str(i)+"_"+str(side+1),branch,thickness,16))
    return combine(rows,"chorionic_radiating_tree",tubes)


def attached_whole(rows):
    # One native shell carries the basal/chorionic disk and the entire outer cord sheath.
    margin=rings_from_profile(DISK[:-1],96,.033)
    shoulder=[
       (.01910,.013,.004,.0149,.0132),
       (.01965,.01301,.004,.0112,.0104),
       (.02042,.01301,.004,.00991,.00950),
    ]
    margin.extend(ring(y,x,z,rx,rz,96,.033,2*pi*y/PITCH) for y,x,z,rx,rz in shoulder)
    ys=[C0,*cord_stations(START,END),C1]
    margin.extend(ring(y,*cord_axis(y),.00925*(1+.032*cos(y*64.)),.0088*(1+.039*sin(y*67.)),96,.075,2*pi*y/PITCH) for y in ys)
    shell=loft(rows,"continuous_placental_and_umbilical_sheath",margin)
    maternal=loft(rows,"registered_inward_intervillous_boundary",rings_from_profile(INTERVILLOUS,88,.025),inside=True)
    angles=[.20+5.70*i/100 for i in range(101)]
    sinus=tube(rows,"registered_inward_marginal_sinus",
       [(.096*cos(a),.0017+.0007*sin(3*a),.086*sin(a)) for a in angles],
       [.0011+.0019*sin(pi*i/100)**.40 for i in range(101)],20,inside=True)
    lumen=[loft(rows,"inward_full_"+name.replace("-","_"),vessel_rings(name,START,END),inside=True) for name in ROUTES]
    return combine(rows,"registered_attached_whole_specimen",(shell,maternal,sinus,*lumen,*peripheral_tissue(rows),chorionic_tree(rows)))


def rig_entries():
    parts=[(ASSET,None,0.),(ASSET+"#maternal-basal-plate",0,0.),(ASSET+"#fetal-chorionic-plate",0,0.),
        (ASSET+"#placental-cord-insertion",2,0.),(ASSET+"#cord-proximal-flexure",3,.14),
        (ASSET+"#cord-midshaft-flexure",4,.16),(ASSET+"#cord-distal-flexure",5,.18),
        (ASSET+"#fetal-chorionic-radiating-vessels",2,0.),(ASSET+"#marginal-sinus",1,0.),
        (CAVITIES["maternal"],1,0.),(CAVITIES["vein"],4,0.),(CAVITIES["arteries"],4,0.),
        (ASSET+"#umbilical-artery-a",11,0.),(ASSET+"#umbilical-artery-b",11,0.)]
    for i in range(18):
        parts.append((ASSET+"#maternal-cotyledon-"+str(i+1),1,0.))
    return [dict(iri=iri,swing_twist_rad=[angle,angle,-angle,angle],**({"parent":parent} if parent is not None else {})) for iri,parent,angle in parts]

def seal_mesh(rows,mesh,field_name,lumen,resolution=48,refine=None,entity=ASSET):
    extras="" if refine is None else ",refinement_bounds:"+json.dumps(refine)
    rows.append(invoke(field_name,"manifold.seal_sdf_brick_10d",f'{{mesh:{mesh},entity_iri:"{entity}",wall_iri:"{WALL}",lumen_iri:"{lumen}",resolution:{resolution},padding:0.003,narrow_band_voxels:4.0{extras}}}'))
    return {field_name+"-section-source.10d":field_name+".asset",field_name+".sdfb":field_name+".field"}

def stage(key):
    rows=HEADER.copy()
    if key=="primary":
        physical=attached_whole(rows)
        exports=seal_mesh(rows,physical,"primary",NEUTRAL,56)
        rows.append(invoke("rigged","kinetics.compile_skl2_rig","{source:primary.asset,joints:"+vibe_data(rig_entries())+"}"))
        exports.update({SLUG+".10d":"rigged.container_10d",SLUG+".sdfb":"primary.field"})
    elif key=="maternal":
        disk=placental_disk(rows,details=False,selected=True)
        exports=seal_mesh(rows,disk,"maternal",CAVITIES["maternal"])
    elif key=="cord":
        mesh=cord_body(rows)
        exports=seal_mesh(rows,mesh,"cord",NEUTRAL,56)
    elif key=="gross":
        physical=attached_whole(rows)
        rows.append(invoke("gross","manifold.compile_10d",f'{{mesh:{physical},entity_iri:"{ASSET}"}}'))
        exports={"gross-placental-reference.10d":"gross"}
    elif key.startswith("window-"):
        name=key.removeprefix("window-")
        lo,hi=MID-.00575,MID+.00575
        ys=[lo-.00125,*cord_stations(lo,hi),hi+.00125]
        radii=[vessel_radius(name,y)+.00090 for y in ys]
        shell=loft(rows,"wall_window",[ring(y,*vessel_centre(name,y),r,r*.97,40,.013,2*pi*y/PITCH) for y,r in zip(ys,radii)])
        lumen=loft(rows,"exact_crop_of_vessel",vessel_rings(name,lo,hi))
        physical=difference(rows,"regional_tissue_wall",shell,lumen)
        field_name=key.replace("-","_")
        resources=seal_mesh(rows,physical,field_name,CAVITIES["vein" if name=="vein" else "arteries"])
        exports={k.replace("_","-"):v for k,v in resources.items()}
    elif key.startswith("fluid-"):
        name=key.removeprefix("fluid-")
        physical=loft(rows,"actual_enclosed_route_fluid",vessel_rings(name,START,END))
        field_name=key.replace("-","_")
        resources=seal_mesh(rows,physical,field_name,NEUTRAL,entity=ASSET+"#"+name+"-signed-fluid-domain")
        exports={k.replace("_","-"):v for k,v in resources.items()}
    else:
        raise ValueError(f"Unknown placental build {key}")
    execute_vibe(stage_dir(key),source(rows,exports),key+".hmc")

def stage_dir(key):
    return HERE/("seal-"+key+("-attached" if key in ("primary","gross") else "-outward"))

def leaf(key):
    return stage_dir(key)/"export"/(key+"-section-source.10d")

if __name__=="__main__" and sys.argv[1]=="seal":
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(stage,sys.argv[2:]))

def normalized_plane(raw):
    n=sqrt(sum(x*x for x in raw[:3]))
    return tuple(v/n for v in raw)

def section_assignments():
    return {name:(stage,scope,normalized_plane(plane),ref) for name,(stage,scope,plane,ref) in CUTS.items()}

def cuts(probe_only=False):
    rows=HEADER.copy()
    exports={}
    inputs=[]
    for name,(key,scope,plane,reference) in section_assignments().items():
        if probe_only and (scope=="maternal" or not leaf(key).exists()):
            continue
        handle=name.replace("-","_")
        rows.append(invoke(handle,"manifold.configure_interactive_cutaway",
           "{source:"+sq(key+".10d")+",plane_abcd:"+json.dumps(plane)+"}"))
        exports["sections/"+name+".json"]=handle+".descriptor"
        inputs.append((key+".10d","10d",leaf(key)))
    for i,(name,raw) in enumerate(EXACT.items() if not probe_only else ()):
        key="cord" if name.startswith("transverse") else "primary"
        source_alias=f"control-{i}.10d"
        rows.append(invoke(f"control_{i}","manifold.configure_interactive_cutaway",
          "{source:"+sq(source_alias)+",plane_abcd:"+json.dumps(normalized_plane(raw))+"}"))
        exports["controls/"+name+".json"]=f"control_{i}.descriptor"
        ref=leaf(key)
        if key=="primary":
            ref=ref.parent/(SLUG+".10d")
        inputs.append((source_alias,"10d",ref))
    execute_vibe(HERE/("native-section-probe-outward" if probe_only else "native-sections-attached"),source(rows,exports),"placental-native-cutaways.hmc",inputs)

def context():
    rows=HEADER.copy()
    physical=attached_whole(rows)
    exports={}
    for index,(name,plane) in enumerate({**EXACT,"registered-maternal-intervillous-view":CUTS["sagittal-placental-disk-maternal-intervillous-oblique"][2]}.items()):
        p=normalized_plane(plane)
        origin=[-p[3]*x for x in p[:3]]
        rows.append(invoke(f"opened_{index}","manifold.bisect_plane",
             "{mesh:"+physical+",plane_origin:"+json.dumps(origin)+",plane_normal:"+json.dumps(p[:3])+",clear_outer:true,fill_cap:false}"))
        rows.append(invoke(f"surface_{index}","manifold.compile_10d",
             f'{{mesh:opened_{index},entity_iri:"{ASSET}#{name}-untyped-native-tissue-display"}}'))
        exports[name+".10d"]=f"surface_{index}"
    path=HERE/"native-open-context-attached"
    execute_vibe(path,source(rows,exports),"placental-exact-anatomical-views.hmc")
    for name in EXACT:
        if not (path/name).exists():
            native(["preview","--asset",path/"export"/(name+".10d"),"--out",path/name],path/(name+".log"))

def bounds_delta(a,b):
    return max(abs(p-q) for x,y in zip(a["boundsM"],b["boundsM"]) for p,q in zip(x,y))

def check_sections():
    path=HERE/"native-sections-attached/export"
    observed={}
    for name,(key,scope,plane,ref) in section_assignments().items():
        local=leaf(key)
        intact=leaf("primary") if scope=="maternal" else leaf("cord")
        desc=path/"sections"/(name+".json")
        actual=json.loads(desc.read_bytes())
        positive=[v for v in section_contours(decode_geometry(local),plane) if v["enclosedPositiveContour"]]
        intact_positive=[v for v in section_contours(decode_geometry(intact),plane) if v["enclosedPositiveContour"]]
        match=None
        if len(positive)==1 and intact_positive:
            match=min(intact_positive,key=lambda p:bounds_delta(positive[0],p))
        delta=bounds_delta(positive[0],match) if match else None
        area_err=abs(positive[0]["areaM2"]-match["areaM2"])/match["areaM2"] if match else None
        groups={str(v["surface_region"]):v["iri"] for v in actual.get("pick_groups",[])}
        ok=bool(match and delta<.00005 and area_err<.0075 and actual["lumen_triangles"]>=450
          and actual["cut_wall_triangles"]>=200 and actual["source_sha256"]==sha(local) and
          groups.get("1")==WALL and groups.get("2")==CAVITIES[scope])
        observed[name]=dict(pass_=ok,cavityScope=scope,source=pin(local),field=pin(local.parent/(key+".sdfb")),
            sourcePlaneABCD=plane,exactAnatomicalControl=ref,
            angleFromExactNormalDegrees=degrees(acos(min(1.,abs(sum(a*b for a,b in zip(plane[:3],EXACT[ref][:3])))))),
            descriptor=pin(desc),wallTriangles=actual["cut_wall_triangles"],lumenTriangles=actual["lumen_triangles"],
            tissueAndLumenIris=groups,localPhysicalPositiveContours=positive,intactPhysicalPositiveContours=intact_positive,
            matchedIntactContour=match,boundsResidualM=delta,relativeSectionAreaError=area_err)
    controls={}
    for name,plane in EXACT.items():
        source=leaf("cord") if name.startswith("transverse") else leaf("primary").parent/(SLUG+".10d")
        desc=path/"controls"/(name+".json")
        raw=json.loads(desc.read_bytes())
        controls[name]=dict(sectionSource=pin(source),exactPlaneABCD=plane,descriptor=pin(desc),
                 scope="Exact untyped comparative tissue view, neutral positive-space identifier.",
                 physicalContourRings=section_contours(decode_geometry(source),normalized_plane(plane)),
                 wallTriangles=raw["cut_wall_triangles"],rawUnassignedTriangles=raw["lumen_triangles"])
    save(HERE/"native-section-audit.json",dict(scored=observed,exactControls=controls))
    if not all(v["pass_"] for v in observed.values()):
        raise RuntimeError("A native section failed area, source, physical registration, or the 450/200 triangle gate")
    return observed,controls

def point_seed(point,shape,index,phi,world,tolerance=.0015):
    idx=index(point)
    if phi(idx)>0:
        return idx
    from itertools import product
    near=[]
    for step in product((-1,0,1),repeat=3):
        q=tuple(a+b for a,b in zip(idx,step))
        if all(0<=a<n for a,n in zip(q,shape)) and phi(q)>0:
            near.append((dist(point,world(q)),q))
    if not near or min(near)[0]>tolerance:
        raise RuntimeError(f"No intended sampled native fluid seed at {point}, nearest is {world(idx)}")
    return min(near)[1]

def node_components(phi,shape,starts):
    from collections import deque
    from itertools import product
    steps=[tuple(s*v for v in u) for u in product((0,1),repeat=3) if any(u) for s in (-1,1)]
    mapping={}
    by_component=[]
    for name,start in starts.items():
        if phi(start)<=0:
            mapping[name]=None
            continue
        prior=next((i for i,(_,nodes) in enumerate(by_component) if start in nodes),None)
        if prior is not None:
            mapping[name]=prior
            continue
        visited={start}
        pending=deque((start,))
        exterior=0
        while pending:
            q=pending.popleft()
            exterior+=any(x in (0,n-1) for x,n in zip(q,shape))
            for step in steps:
                p=tuple(x+d for x,d in zip(q,step))
                if p not in visited and all(0<=x<n for x,n in zip(p,shape)) and phi(p)>0:
                    visited.add(p)
                    pending.append(p)
        mapping[name]=len(by_component)
        by_component.append((dict(nodes=len(visited),exteriorNodes=exterior,closed=not exterior),visited))
    return mapping,[r for r,nodes in by_component]

def route_point(name,y):
    x,z=vessel_centre(name,y)
    return (x,y,z)

def cord_visibility(route,y,point):
    center=route_point(route,y)
    return dist(point,center)

def field_checks(probe_only=False):
    results={}
    stations=[.0275+(.145-.0275)*i/16 for i in range(17)]
    for route in ROUTES:
        key="fluid-"+route
        ref=leaf(key)
        field=ref.parent/(key+".sdfb")
        shape,step,signed,world,index=decode_field(field)
        phi=lambda p:-signed(p)
        starts={str(i):point_seed(route_point(route,y),shape,index,phi,world) for i,y in enumerate(stations)}
        mapping,closed=node_components(phi,shape,starts)
        if len(closed)!=1 or not closed[0]["closed"] or set(mapping.values())!={0}:
            raise RuntimeError(f"Actual native full-cord fluid route disconnects: {route}")
        others={}
        for other in ROUTES:
            if other==route:
                continue
            values=[signed(index(route_point(other,y))) for y in stations]
            if min(values)<=0:
                raise RuntimeError(f"Unrelated route seed crosses vessel fluid: {route}/{other}")
            others[other]=dict(seededStations=len(values),minPositiveExteriorDistanceM=min(values))
        results[key]=dict(source=pin(ref),field=pin(field),dimensions=shape,spacingM=step,
              signedConvention="Native fluid-as-solid leaf, negative means physical fluid and positive means exterior.",
              nativeClosedComponent=closed[0],routeAnchors=[dict(intendedM=route_point(route,y),actualM=world(starts[str(i)]),
                   signedNativeValueM=signed(starts[str(i)])) for i,y in enumerate(stations)],excludedOtherRoutes=others)
    for key in ("cord","primary"):
        ref=leaf(key)
        if probe_only and not ref.exists():
            continue
        field=ref.parent/(key+".sdfb")
        dims,steps,phi,world,index=decode_field(field)
        stations2=[.033,.052,.074,MID,.107,.128,.142]
        raw={name+str(i):index(route_point(name,y)) for name in ROUTES for i,y in enumerate(stations2)}
        mapping,components=node_components(phi,dims,raw)
        route_assignments={name:sorted({mapping[name+str(i)] for i in range(len(stations2)) if mapping[name+str(i)] is not None}) for name in ROUTES}
        qualifies=(all(len(v)==1 for v in route_assignments.values())
            and len({tuple(v) for v in route_assignments.values()})==3
            and all(mapping[k] is not None for k in raw)
            and all(components[v[0]]["closed"] for v in route_assignments.values() if v))
        results[key]=dict(source=pin(ref),field=pin(field),dimensions=dims,spacingM=steps,
          commonFieldQualifiesAllThreeRoutes=qualifies,components=components,routeComponentIDs=route_assignments,
          sampledAnchorValuesM={k:phi(v) for k,v in raw.items()},scope="Full physical chart retained. Report measured sampling at all three real bands.")
    mater=leaf("maternal")
    field=mater.parent/"maternal.sdfb"
    dims,step,phi,world,index=decode_field(field)
    points=[(0.,.007,0.),(.047,.0065,.021),(-.050,.005,-.018),(.020,.003,.049)]
    starts={str(j):point_seed(p,dims,index,phi,world,tolerance=.003) for j,p in enumerate(points)}
    mapping,comp=node_components(phi,dims,starts)
    if set(mapping.values())!={0} or not comp[0]["closed"]:
        raise RuntimeError("Native maternal field does not isolate an intervillous chamber")
    negatives=[]
    for i,(x,z,_,_) in enumerate(lobe_centres(),start=1):
        p=(x*.80,-.0044,z*.82)
        v=phi(index(p))
        negatives.append(dict(villousBody=i,pointM=world(index(p)),signedDistanceM=v,fetalTissue=v<0.))
    results["maternal"]=dict(source=pin(mater),field=pin(field),dimensions=dims,spacingM=step,
       closedIntervillousComponent=comp[0],anchorsM=[world(s) for s in starts.values()],
       occupiedVillousTissueControls=negatives,negativeVillousSeedCount=sum(v["fetalTissue"] for v in negatives),
       scope="Maternal fluid component between fetal chorionic and maternal basal boundaries preserves the modeled fetal villous profiles. Native closed teaching boundary abstracts spiral-artery and venous terminals.")
    save(HERE/("native-signed-route-probe.json" if probe_only else "native-signed-route-audit.json"),results)
    return results

def topology_components(points,faces):
    # Weld by exact decoded native metric coordinates to account for face-split indices.
    identities={}
    verts=[]
    for p in points:
        if p not in identities:
            identities[p]=len(identities)
        verts.append(identities[p])
    parent=list(range(len(identities)))
    def root(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]]
            i=parent[i]
        return i
    for a,b,c in faces:
        roots=[root(verts[i]) for i in (a,b,c)]
        winner=min(roots)
        for r in roots:
            parent[r]=winner
    groups=defaultdict(dict)
    for p,idx in identities.items():
        groups[root(idx)].setdefault("vertices",[]).append(p)
    for face in faces:
        group=groups[root(verts[face[0]])]
        group["triangles"]=group.get("triangles",0)+1
    for group in groups.values():
        rows=group.pop("vertices")
        group["boundsM"]=[tuple(f(p[i] for p in rows) for i in range(3)) for f in (min,max)]
        group["centreM"]=tuple(sum(p[k] for p in rows)/len(rows) for k in range(3))
        group["vertexCount"]=len(rows)
    return list(groups.values())

def native_crossing_screen(path):
    from crossings import surface_pair_screen
    return surface_pair_screen(*decode_geometry(path))



def insertion_witness(points,faces,components):
    # A transverse ray through the fixed insertion axis detects any residual material gap.
    x,z=cord_axis(C0)
    p=(x+.0000000013,z+.0000000017)
    intersections=[]
    for i,j,k in faces:
        a,b,c=(points[v] for v in (i,j,k))
        if min(a[0],b[0],c[0])<=p[0]<=max(a[0],b[0],c[0]) and min(a[2],b[2],c[2])<=p[1]<=max(a[2],b[2],c[2]):
            u=sub(b,a)
            v=sub(c,a)
            dx,dz=p[0]-a[0],p[1]-a[2]
            denom=u[0]*v[2]-u[2]*v[0]
            if abs(denom)<1e-18:
                continue
            q=(dx*v[2]-dz*v[0])/denom
            r=(u[0]*dz-u[2]*dx)/denom
            if q>=0. and r>=0. and q+r<=1.:
                hit=a[1]+q*u[1]+r*v[1]
                intersections.append(hit)
    extents=[entry for entry in components if entry["boundsM"][0][1]<-.0149 and entry["boundsM"][1][1]>.1504]
    interval=(.0178,.02325)
    hits=[hit for hit in intersections if interval[0]<=hit<=interval[1]]
    inside=sum(hit>interval[0] for hit in intersections)%2
    if len(extents)!=1 or hits or not inside:
        raise RuntimeError(f"The native outer sheath did not remain continuously attached to the chorionic plate: {hits}")
    return dict(singleContinuousOuterBoundaryComponent=extents[0],sharedInsertionColumnXZMetres=p,
          uninterruptedTissueIntervalYM=interval,physicallyMeasuredSheathToDiscGapM=0.,
          nativeBoundaryHitsWithinTissueInterval=hits,lowerEndpointInsidePhysicalTissue=True,
          scope="An actual common native tissue shell and uninterrupted insertion-centre tissue witness join disc and proximal sheath.")

def nearest_native_triangle(point,mesh):
    def dot(a,b):
        return sum(x*y for x,y in zip(a,b))
    pts,faces=mesh
    best=None
    for ordinal,face in enumerate(faces):
        a,b,c=(pts[i] for i in face)
        r=sub(b,a)
        s=sub(c,a)
        d=sub(point,a)
        rr,ss,rs=dot(r,r),dot(s,s),dot(r,s)
        denom=rr*ss-rs*rs
        candidates=[]
        if denom>1e-24:
            u=(dot(d,r)*ss-dot(d,s)*rs)/denom
            v=(dot(d,s)*rr-dot(d,r)*rs)/denom
            if min(u,v)>=0 and u+v<=1:
                candidates.append((1.-u-v,u,v))
        for x,y in ((0,1),(1,2),(2,0)):
            start,end=pts[face[x]],pts[face[y]]
            tangent=sub(end,start)
            n=dot(tangent,tangent)
            ratio=max(0.,min(1.,dot(sub(point,start),tangent)/n)) if n else 0.
            weights=[0.,0.,0.]
            weights[x]=1.-ratio
            weights[y]=ratio
            candidates.append(tuple(weights))
        for weights in candidates:
            q=tuple(a[i]*weights[0]+b[i]*weights[1]+c[i]*weights[2] for i in range(3))
            delta=dist(point,q)
            if best is None or delta<best[0]:
                best=(delta,ordinal,face,weights,q)
    return dict(distanceM=best[0],triangle=best[1],triangleVertexIndices=best[2],weights=best[3],pointM=best[4])

def check_geometry():
    primary=leaf("primary")
    gross=stage_dir("gross")/"export/gross-placental-reference.10d"
    same=sha_mesh(gross)==sha_mesh(primary)
    if not same:
        raise RuntimeError("Whole signed leaf does not contain byte-identical physical assembly vertices")
    mesh=decode_geometry(primary)
    ptop=inspect_leaf(primary)
    crossing_path=HERE/"native-proper-crossing-screen.json"
    if crossing_path.exists():
        prior=json.loads(crossing_path.read_bytes())
        physical_crossings=prior["physicalNativeMesh"] if prior["sourceMeshSha256"]==sha_mesh(primary) else native_crossing_screen(primary)
    else:
        physical_crossings=native_crossing_screen(primary)
    save(crossing_path,dict(source=pin(primary),sourceMeshSha256=sha_mesh(primary),physicalNativeMesh=physical_crossings))
    if ptop["meshTriangles"]<5500 or physical_crossings["crossingPairs"] or any(ptop[k] for k in ("boundaryEdges","nonmanifoldEdges","unbalancedEdges","degenerateFaces")):
        raise RuntimeError(f"Primary geometric integrity gate failed, see {crossing_path}")
    if sum(v["signedSixVolumeQuantized"]<0 for v in ptop["shells"])!=5:
        raise RuntimeError("Native physical boundaries do not have exactly five inward cavity shells")
    components=topology_components(*mesh)
    sinus_rows=[c for c in components if c["triangles"]==4040]
    sinus_shells=[c for c in ptop["shells"] if c["triangles"]==4040 and c["signedSixVolumeQuantized"]<0]
    if len(sinus_rows)!=1 or len(sinus_shells)!=1:
        raise RuntimeError("The physical crescent marginal venous channel is absent from its native envelope")
    basal=[c for c in components if -.01530<c["boundsM"][1][1]<-.01517 and c["boundsM"][0][1]<-.022]
    villous=[c for c in components if abs(c["boundsM"][0][1]+.0076)<.00002 and abs(c["boundsM"][1][1]-.0037)<.00002]
    if len(basal)!=18 or len(villous)!=18:
        raise RuntimeError(f"Expected 18 physically distinct basal profiles and villous groups; observed {len(basal)}/{len(villous)}")
    full_rows={str(i):dict(basal=min(basal,key=lambda q:dist((x,z),(q["centreM"][0],q["centreM"][2]))),
       fetalVillous=min(villous,key=lambda q:dist((x*.80,z*.82),(q["centreM"][0],q["centreM"][2])))) for i,(x,z,_,_) in enumerate(lobe_centres(),start=1)}
    from itertools import product
    bins=defaultdict(list)
    def box(p):
        return tuple(int(v//.000018) for v in p)
    for p in mesh[0]:
        bins[box(p)].append(p)
    arm={}
    tree=HERE/"native-chorionic-tree-attached/export/registered-chorionic-plate-vessel-profile.10d"
    chorionic_mesh=decode_geometry(tree)
    for route in ROUTES:
        ref=leaf("fluid-"+route)
        points,faces=decode_geometry(ref)
        worst=0.
        for p in points:
            cell=box(p)
            trial=[v for step in product((-1,0,1),repeat=3) for v in bins.get(tuple(a+b for a,b in zip(cell,step)),[])]
            if not trial:
                raise RuntimeError(f"Sealed {route} fluid-domain surface is absent from actual full design: {p}")
            worst=max(worst,min(dist(p,q) for q in trial))
        if worst>5e-6:
            raise RuntimeError(f"Physical coregistration exceeded encoding tolerance {route}: {worst}")
        rings=[]
        angles=[]
        from math import atan2
        for y in cord_stations(START,END)[::5]:
            rim=[p for p in points if abs(p[1]-y)<.000003]
            if len(rim)<32:
                raise RuntimeError("Native helical angular witness did not contain the expected section")
            x,z=(sum(p[k] for p in rim)/len(rim) for k in (0,2))
            bx,bz=cord_axis(y)
            angles.append(atan2(z-bz,x-bx))
            rings.append(dict(yM=y,centerXM=x,centerZM=z,authoringCentreResidualM=dist((x,z),vessel_centre(route,y))))
        winding=sum((b-a+pi)%(2*pi)-pi for a,b in zip(angles,angles[1:]))/(2*pi)
        if winding<2.35:
            raise RuntimeError(f"Modeled fluid source did not complete the required helical traverse: {route}")
        proximal=(rings[0]["centerXM"],rings[0]["yM"],rings[0]["centerZM"])
        distal=(rings[-1]["centerXM"],rings[-1]["yM"],rings[-1]["centerZM"])
        arm[route]=dict(source=pin(ref),matchedFullWallResidualM=worst,triangles=len(faces),registeredWholeCircuitStations=rings,
              measuredTurns=winding,coilLengthM=(rings[-1]["yM"]-rings[0]["yM"])/winding,
              endpointRegistration=dict(actualNativeProximalCentroidM=proximal,actualNativeDistalCentroidM=distal,
                  proximalAuthorCoordinateResidualM=dist(proximal,route_point(route,START)),
                  distalAuthorCoordinateResidualM=dist(distal,route_point(route,END)),
                  nearestChorionicBranchSource=pin(tree),nearestRenderedChorionicBranchPoint=nearest_native_triangle(proximal,chorionic_mesh),
                  scope="Finite native fetal-fluid ends are registered to the true lumen walls. The nearest rendered branch is a measured neighboring part, and the chart contains no connector past the proximal finite plane."))
    clear=[]
    for y in cord_stations(START,END):
        for i,a in enumerate(ROUTES):
            for b in ROUTES[i+1:]:
                d=dist(route_point(a,y),route_point(b,y))-1.025*(vessel_radius(a,y)+vessel_radius(b,y))
                clear.append((d,a,b,y))
    if min(clear)[0]<=.001:
        raise RuntimeError("Actual helical cross-section bounded lumen spacing failed")
    return dict(physicalSource=pin(primary),grossSource=pin(gross),nativeInlineGeometrySHA256=sha_mesh(primary),
       identicalGrossMesh=same,geometry=ptop,properCrossingScreen=physical_crossings,
       primaryPlacentalInsertionWitness=insertion_witness(*mesh,components),
       nativeMarginalVenousSinus=dict(metricComponent=sinus_rows[0],inwardShell=sinus_shells[0],
         tissueBoundedIndependentlyOfCentralIntervillousCompartment=True,selectedTarget=False),
       basalCotyledonCount=len(basal),intactVillousProfiles=len(villous),anatomicalComponents=full_rows,
       nativeWholeVesselSurfaceBindings=arm,minimumCrossSectionTissueSeparatorM=dict(value=min(clear)[0],pair=min(clear)[1:3],stationM=min(clear)[3]),
       scope="Wharton's jelly solid retains all three physical vascular wall domains, true maternal core separately encloses the modeled complete villous tissue profiles. Fetal chorionic branches and marginal sinus are represented in teaching anatomy. Native registered tissue-shell boundaries are finite at attachment cut planes.")

def functional_rig():
    entries=rig_entries()
    bounds=[row["swing_twist_rad"][0] for row in entries if row["iri"].endswith("-flexure")]
    stations=cord_stations(START,END)
    minimum=float("inf")
    reports=[]
    for pose in ((0.,0.,0.),(.10,-.08,.12),(-.10,.10,-.15),(.16,0.,0.)):
        is_admitted=all(abs(a)<=b for a,b in zip(pose,bounds))
        if not is_admitted:
            reports.append(dict(jointAnglesRad=pose,admitted=False))
            continue
        px,pz=cord_axis(START)
        anchor=(px,START,pz)
        posed=[anchor]
        rigid_invariance=[]
        angles=[]
        for i,(y0,y1) in enumerate(zip(stations,stations[1:])):
            t=(y1-START)/(END-START)
            pose_index=min(2,int(t*3))
            blend=(t*3)-pose_index
            angle=sum(pose[:pose_index])+pose[pose_index]*(blend*blend*(3.-2.*blend))
            angles.append(angle)
            a=posed[-1]
            old0=cord_axis(y0);old1=cord_axis(y1)
            dx=old1[0]-old0[0];dy=y1-y0
            posed.append((a[0]+cos(angle)*dx+sin(angle)*dy,
                          a[1]-sin(angle)*dx+cos(angle)*dy,a[2]+old1[1]-old0[1]))
            # The same rotation acts on all three native full-length tube anchors at each section.
            x,z=old1
            actual={name:(posed[-1][0]+cos(angle)*(r[0]-x),posed[-1][1]-sin(angle)*(r[0]-x),posed[-1][2]+r[1]-z)
                     for name in ROUTES for r in [vessel_centre(name,y1)]}
            for pair in (("artery-a","artery-b"),("vein","artery-a"),("vein","artery-b")):
                before=dist(route_point(pair[0],y1),route_point(pair[1],y1))
                after=dist(*[actual[name] for name in pair])
                rigid_invariance.append(abs(before-after))
                minimum=min(minimum,after)
        if max(rigid_invariance)>1e-12 or posed[0]!=anchor:
            raise RuntimeError("Cord actuation moved the placental anchor or collapsed the native routed cross-sections")
        reports.append(dict(jointAnglesRad=pose,admitted=True,scopedFixedPlacentalInsertionM=anchor,
            posedDistalM=posed[-1],originDistalM=(cord_axis(END)[0],END,cord_axis(END)[1]),
            maxCrossSectionDistanceErrorM=max(rigid_invariance),transformedCentrelineM=posed))
    if [v["admitted"] for v in reports]!=[True,True,True,False]:
        raise RuntimeError("Bounded joint admission behavior failed")
    return dict(skl2InputBendingLimitsRad=bounds,poses=reports,minimumTransformedPairDistanceM=minimum,
       scope="Executably bounded illustrative three-segment cord bending, fixed insertion and shared transverse-frame transport. Tissue dynamics or clinical stress limits remain outside this fixture.")

def iri(value):
    return "<"+value+">"

PREFIX=NOTICE+f"@prefix a: <{NS}> .\n@prefix dct: <http://purl.org/dc/terms/> .\n@prefix sh: <http://www.w3.org/ns/shacl#> .\n@prefix skos: <http://www.w3.org/2004/02/skos/core#> .\n"
SHAPES=PREFIX+"""a:ReferenceShape a sh:NodeShape ; sh:targetClass a:PlacentalReference ; sh:property a:CavitySet, a:CordRouteSet .
a:CavitySet a sh:PropertyShape ; sh:path a:registeredCavity ; sh:minCount 3 ; sh:maxCount 3 ; sh:class a:FluidSpace .
a:CordRouteSet a sh:PropertyShape ; sh:path a:fetalCordRoute ; sh:minCount 3 ; sh:maxCount 3 ; sh:class a:FetalCordVessel .
"""
SHEX=NOTICE+f"""PREFIX a: <{NS}>
a:PlacentalReference {{ a:registeredCavity @a:FluidSpace {{3}} ; a:fetalCordRoute @a:FetalCordVessel {{3}} }}
a:FluidSpace {{ a:fluidOrigin [a:MaternalBlood a:FetalBlood] }}
a:FetalCordVessel {{ a:vesselClass [a:UmbilicalArtery a:UmbilicalVein] ; a:flowDirection [a:FetusToPlacenta a:PlacentaToFetus] }}
"""
CLINICAL_SCOPE="Synthetic term developmental engineering reference. Marginal sinus, maternal cotyledon relief and fetal villous groupings are procedural gross teaching anatomy. The continuous cord sheath and placental collar, finite sampled vessel ends, separate signed domains, and simplified chorionic branch components are explicit. Clinical, patient-specific, hemodynamic and external-validation holds apply."
PRODUCT_SCOPE="Term discoid placenta with 18 actual maternal cotyledon profiles, intact modeled villous tissue in the maternal intervillous space, marginal sinus and fetal chorionic branches, and a registered helical two-artery/one-vein umbilical cord with separated signed routes and bounded insertion-anchored flexure."
REFERENCE_URIS={
 "term-coiling-and-placental-insertion":"https://pubmed.ncbi.nlm.nih.gov/20832856/",
 "two-arteries-one-vein-sonographic-cohort":"https://pmc.ncbi.nlm.nih.gov/articles/PMC5450453/",
 "intervillous-flow-primary-mri":"https://doi.org/10.1371/journal.pbio.3000676",
 "term-chorionic-corrosion-cast":"https://pmc.ncbi.nlm.nih.gov/articles/PMC2375851/",
 "maternal-basal-arterial-perfusion":"https://pubmed.ncbi.nlm.nih.gov/7202298/",
}
R2_ASSET="urn:qualia:anatomy:medical-atlas:development:term:term-placenta-and-three-vessel-umbilical-cord-skl2:r2"
ROUTE_URI={"vein":ASSET+"#umbilical-vein-route","artery-a":ASSET+"#umbilical-artery-a","artery-b":ASSET+"#umbilical-artery-b"}


def lookup_terms(run):
    root=Path("C:/github/ontology/biomedical")
    fma="http://purl.org/sig/ont/fma/fma"
    uberon="http://purl.obolibrary.org/obo/UBERON_"
    records={}
    target={"FMA":(root/"FMA/fma.q42",{"placenta":fma+"63934","umbilical artery":fma+"18820",
                  "umbilical vein":fma+"70317","villous group":fma+"322203"}),
            "UBERON":(root/"uberon/uberon.q42",{"placenta":uberon+"0001987","villous group":uberon+"0007106"})}
    pred="<http://www.w3.org/2000/01/rdf-schema#label>"
    for name,(vault,terms) in target.items():
        found={}
        labels={}
        for term,address in terms.items():
            query=f"SELECT ?label WHERE {{ <{address}> {pred} ?label }}"
            readable=sparql(run,vault,query,name+"-"+term.replace(" ","-")+"-label")
            if not readable:
                raise RuntimeError(f"No admitted native placenta/cord ontology label returned from {name}: {address}")
            found[term]=[address]
            labels[address]=[v["?label"] for v in readable]
        records[name]=dict(referenceVault=pin(vault),terms=found,actualNativeLabels=labels)
    return records

def graph_source(vocabulary,cuts_found,geometry):
    g=PREFIX+claim(ASSET,"a","a:PlacentalReference")
    g+=claim(ASSET,"dct:creator",sq("Timothy Charles Holborn"))
    g+=claim(ASSET,"dct:rights",sq(RIGHTS["copyright"]))
    g+=claim(ASSET,"dct:license",iri(RIGHTS["licenseUrl"]))
    g+=claim(ASSET,"a:previousNativeRegionalAsset",iri(R2_ASSET))
    g+=claim(ASSET,"a:clinicalReleaseState",sq("held"))
    g+=claim(ASSET+"#placental-cord-insertion","a:outerTissueContinuity","a:NativeContinuousChorionicUmbilicalBoundary")
    g+=claim(ASSET,"a:nativeWholeGeometrySHA256",sq(geometry["nativeInlineGeometrySHA256"]))
    for key,address in REFERENCE_URIS.items():
        g+=claim(ASSET,"dct:source",iri(address))+claim(address,"a:referenceScope",sq(key))
    for family,record in vocabulary.items():
        for term,matches in record["terms"].items():
            structure={"placenta":ASSET,"umbilical cord":ASSET+"#placental-cord-insertion",
                       "umbilical artery":CAVITIES["arteries"],"umbilical vein":CAVITIES["vein"],"villous group":ASSET+"#intact-modeled-chorionic-villi"}.get(term,ASSET)
            for address in matches:
                g+=claim(structure,"skos:closeMatch",iri(address))
    for scope,cavity in CAVITIES.items():
        source_class="a:MaternalBlood" if scope=="maternal" else "a:FetalBlood"
        g+=claim(ASSET,"a:registeredCavity",iri(cavity))
        g+=claim(cavity,"a","a:FluidSpace")
        g+=claim(cavity,"a:fluidOrigin",source_class)
    g+=claim(ASSET+"#maternal-spiral-arterial-supply","a:anatomicalFlowTo",iri(CAVITIES["maternal"]))
    g+=claim(CAVITIES["maternal"],"a:anatomicalFlowTo",iri(ASSET+"#maternal-basal-venous-drainage"))
    g+=claim(CAVITIES["maternal"],"a:interfacesWith",iri(ASSET+"#intact-modeled-chorionic-villi"))
    sinus=ASSET+"#marginal-sinus"
    g+=claim(sinus,"a","a:MarginalMaternalVenousSpace")
    g+=claim(sinus,"a:fluidOrigin","a:MaternalBlood")
    g+=claim(sinus,"a:positionWithin","a:PlacentalPeriphery")
    g+=claim(sinus,"a:tissueBoundedSeparatelyFrom",iri(CAVITIES["maternal"]))
    g+=claim(sinus,"a:nativePhysicalShellTriangleCount",str(geometry["nativeMarginalVenousSinus"]["inwardShell"]["triangles"]))
    for route in ROUTES:
        node=ROUTE_URI[route]
        scope="vein" if route=="vein" else "arteries"
        g+=claim(ASSET,"a:fetalCordRoute",iri(node))
        g+=claim(node,"a","a:FetalCordVessel")
        g+=claim(node,"a:vesselClass","a:UmbilicalVein" if route=="vein" else "a:UmbilicalArtery")
        g+=claim(node,"a:flowDirection","a:PlacentaToFetus" if route=="vein" else "a:FetusToPlacenta")
        g+=claim(node,"a:oxygenation","a:RelativelyOxygenated" if route=="vein" else "a:RelativelyDeoxygenated")
        g+=claim(node,"a:physicalFluidDomain",iri(ASSET+"#"+route+"-signed-fluid-domain"))
        mapping=geometry["nativeWholeVesselSurfaceBindings"][route]["endpointRegistration"]
        for end,field in (("proximal","actualNativeProximalCentroidM"),("distal","actualNativeDistalCentroidM")):
            fiducial=ASSET+"#"+route+"-"+end+"-fluid-domain-datum"
            g+=claim(node,"a:"+end+"NativeFiducial",iri(fiducial))
            for predicate,value in zip(("coordinateXM","coordinateYM","coordinateZM"),mapping[field]):
                g+=claim(fiducial,"a:"+predicate,format(value,".12f"))
        g+=claim(node,"a:nearestRenderedChorionicBranchDistanceM",format(mapping["nearestRenderedChorionicBranchPoint"]["distanceM"],".12f"))
        g+=claim(CAVITIES[scope],"a:hasRegisteredRoute",iri(node))
    for ordinal in range(1,19):
        cot=ASSET+f"#maternal-cotyledon-{ordinal}"
        g+=claim(ASSET,"a:hasMaternalCotyledon",iri(cot))+claim(cot,"a","a:MaternalCotyledonProfile")
        g+=claim(cot,"a:associatedWithModeledVillousGroup",iri(ASSET+f"#villous-group-{ordinal}"))
    for i,row in enumerate(rig_entries()):
        name=row["iri"]
        g+=claim(name,"a:skl2Slot",str(i))
        if "parent" in row:
            g+=claim(name,"a:skl2Parent",iri(rig_entries()[row["parent"]]["iri"]))
    for key,row in cuts_found.items():
        view=ASSET+"#"+key
        g+=claim(view,"a:cutTarget",iri(CAVITIES[row["cavityScope"]]))
        g+=claim(view,"a:boundSourceSha256",sq(row["source"]["sha256"]))
        g+=claim(view,"a:boundDescriptorSha256",sq(row["descriptor"]["sha256"]))
        g+=claim(view,"a:effectiveLumenTriangleCount",str(row["lumenTriangles"]))
    return g

def shex_profile_check(shex,triples):
    # Resolve the three known compact ShEx shapes against the native Q42 readback.

    reference=re.search(r"a:PlacentalReference \{ a:registeredCavity @a:FluidSpace \{(\d+)\} ; a:fetalCordRoute @a:FetalCordVessel \{(\d+)\} \}",shex)
    origin=re.search(r"a:FluidSpace \{ a:fluidOrigin \[(.*?)\] \}",shex)
    vessel=re.search(r"a:FetalCordVessel \{ a:vesselClass \[(.*?)\] ; a:flowDirection \[(.*?)\] \}",shex)
    if not all((reference,origin,vessel)):
        raise RuntimeError("Unexpected ShExC structure for this compact published term profile")
    normalized=defaultdict(set)
    for subject,predicate,obj in triples:
        normalized[(subject,predicate)].add(obj)
    def objects(subject,predicate):
        return normalized[(subject,NS+predicate)]
    def expand(compact):
        return {NS+t.split(":",1)[1] for t in compact.split()}
    cavities=objects(ASSET,"registeredCavity")
    routes=objects(ASSET,"fetalCordRoute")
    if len(cavities)!=int(reference.group(1)) or len(routes)!=int(reference.group(2)):
        return False
    return all(len(objects(v,"fluidOrigin"))==1 and objects(v,"fluidOrigin")<=expand(origin.group(1)) for v in cavities) and all(
        len(objects(v,"vesselClass"))==1 and objects(v,"vesselClass")<=expand(vessel.group(1)) and
        len(objects(v,"flowDirection"))==1 and objects(v,"flowDirection")<=expand(vessel.group(2)) for v in routes)

def metadata(run,cuts_found,geometry):
    voc=lookup_terms(run)
    graph=graph_source(voc,cuts_found,geometry)
    write_doc(run,"element.n3",graph)
    write_doc(run,"element.shacl.ttl",SHAPES)
    write_doc(run,"element.shex",SHEX)
    write_doc(run,"authorship.n3",PREFIX+claim(ASSET,"dct:creator",sq("Timothy Charles Holborn"))+
              claim(ASSET,"dct:rights",sq(RIGHTS["copyright"]))+claim(ASSET,"dct:license",iri(RIGHTS["licenseUrl"])))
    strata={"L0":"Metre-valued native signed placenta, cord and separate complete fluid domains","L1":"Native SKL2 insertion-fixed three-segment flexure",
        "L2":"Geometric villous, cotyledon and chorionic profiles","L3":"Biochemical concentration and exchange outside fixture",
        "L4":"Term-stage placental reference","L5":"Human developmental teaching exemplar","L6QuantumPhysics":"Outside anatomical representation"}
    write_doc(run,"manifest.q42.yaml",NOTICE+"schema: yaml-ld-q42/v2\nid: "+sq(ASSET)+"\nstrata:\n"+
        "".join(f"  {name}: {sq(desc)}\n" for name,desc in strata.items()))
    links="".join(f"\n- [{label.replace('-', ' ')}]({link})" for label,link in REFERENCE_URIS.items())
    write_doc(run,"species.md",f"""# Term placenta and three-vessel umbilical cord

{RIGHTS["copyright"]}  
{RIGHTS["license"]} {RIGHTS["licenseUrl"]}

{PRODUCT_SCOPE} {CLINICAL_SCOPE}

The placenta is oriented with +Y from the maternal basal face to the fetal chorionic face. The cord continues along +Y. The umbilical vein carries relatively oxygenated fetal blood from placenta toward fetus. The paired umbilical arteries return relatively deoxygenated fetal blood toward the placenta. The registered maternal intervillous space surrounds the modeled intact villous profiles. Fetal and maternal route graphs remain separate across the interface.

The plate represents a terminal term-stage gross teaching chart. Its rig provides bounded engineering flexure at a fixed insertion, and the physical vascular lumen centerlines are independently registered from proximal to distal chart stations. The 129 mm cord remains a finite modeled segment with a 50 mm modeled helix pitch. The continuous physical sheath collar seats on the chorionic plate. Each modeled vessel has measured fetal and placental-domain endpoints. The vascular charts terminate at these finite planes, and nearest chorionic branch geometry is recorded as a local registration witness.

Both palmate basal cotyledon relief and intact modeled villi remain physical tissue. The maternal compartment is a signed space between the physical basal and chorionic boundaries. The crescent marginal sinus is a separate finite maternal venous lumen at the periphery. Maternal physiological inflow and outflow continue beyond the modeled tissue-boundary chart.

The exact three anatomical views have neutral positive-space semantics. An explicitly registered region supplies each true tissue and lumen pick. Separate native full-length vessel fluid domains use inside-negative convention. Their geometries register to the actual inward walls of the intact cord. The ordinary complete-system field has broader spacing and its measured coarse values remain in the evidence.
{links}
""")
    verification={"localVocabulary":voc,"vaults":{}}
    for stem in ("element",SLUG):
        vault=run/(stem+".q42")
        if not vault.exists():
            native(["compile","--source",run/"element.n3","--out",vault,"--format","n3"],run/("compile-"+stem+".log"))
        hot=sparql(run,vault,"SELECT ?s ?p ?o WHERE { ?s ?p ?o }",stem+"-all-actual",limit=380)
        triples=[tuple(row[k] for k in ("?s","?p","?o")) for row in hot]
        graph_triples=set(triples)
        actual_cavities={o for s,p,o in triples if s==ASSET and p==NS+"registeredCavity"}
        actual_routes={o for s,p,o in triples if s==ASSET and p==NS+"fetalCordRoute"}
        if actual_cavities!=set(CAVITIES.values()) or actual_routes!=set(ROUTE_URI.values()):
            raise RuntimeError("Actual canonical vault is missing an admitted placenta target or route")
        for route,node in ROUTE_URI.items():
            direction=NS+("PlacentaToFetus" if route=="vein" else "FetusToPlacenta")
            if (node,NS+"flowDirection",direction) not in graph_triples or (CAVITIES["maternal"],NS+"hasRegisteredRoute",node) in graph_triples:
                raise RuntimeError(f"Native route polarity or maternal/fetal separation differs for {route}")
        if (ASSET,"http://purl.org/dc/terms/license",RIGHTS["licenseUrl"]) not in graph_triples:
            raise RuntimeError("Machine-readable native Q42 license missing")
        if not shex_profile_check((run/"element.shex").read_text(encoding="utf-8"),triples):
            raise RuntimeError("Actual native Q42 readback did not meet the compact ShExC profile")
        remove=(ASSET,NS+"fetalCordRoute",ROUTE_URI["artery-b"])
        bad=[t for t in triples if t!=remove]
        wrong=[(s,p,NS+"VenousDrainage") if s==ROUTE_URI["vein"] and p==NS+"flowDirection" else (s,p,o) for s,p,o in triples]
        if any(shex_profile_check(SHEX,mutation) for mutation in (bad,wrong)):
            raise RuntimeError("The actual ShExC predicate/value/count controls admitted a malformed route")
        verification["vaults"][stem]=dict(vault=pin(vault),actualCavityIRIs=sorted(actual_cavities),
            actualFetalRouteIRIs=sorted(actual_routes),nativeShExCSubset=dict(valid=True,missingRouteRejected=True,unregisteredFlowValueRejected=True))
    save(run/"ontology-verification.json",verification)
    return graph

def native_rig(primary,run):
    raw=primary.read_bytes()
    table,count=unpack_from("<II",raw,56)
    chunks={}
    for entry in range(table,table+count*24,24):
        start,size=unpack_from("<II",raw,entry+4)
        chunks[raw[entry]]=raw[start:start+size]
    rig=chunks[16]
    major,_,num=unpack_from("<HHH",rig,4)
    expected=rig_entries()
    if rig[:4]!=b"SKL2" or major!=2 or num!=len(expected):
        raise ValueError("Invalid native placental rig")
    cbl=[]
    for section in chunks.values():
        for target in re.finditer(b"CBLD",section):
            start=target.start()
            if start+16>len(section):
                continue
            version,_,size=unpack_from("<HHI",section,start+4)
            if version==1 and start+16+size<=len(section):
                value=read_cbor(io.BytesIO(section[start+16:start+16+size]))
                if isinstance(value,dict):
                    cbl.extend(value.get("nquins",[]))
    parent_predicate=q_hash("https://qualiadb.org/ontology/kinematics#parentJoint")
    slots={}
    sealed_bending={}
    for slot,row in enumerate(expected):
        name=row["iri"]
        hash_,parent=unpack_from("<QH",rig,32+slot*64)
        if hash_!=q_hash(name) or parent!=row.get("parent",65535) or name.encode() not in chunks[8]:
            raise ValueError(f"Native SLOT differs at {slot}")
        if parent!=65535 and not any(q[:3]==[hash_,parent_predicate,q_hash(expected[parent]["iri"])] for q in cbl):
            raise ValueError(f"Native CBLD lacks placental parent fact {slot}")
        slots[name]=slot
        values=unpack_from("<4f",rig,32+64*slot+16)
        if any(abs(actual-modeled)>1e-6 for actual,modeled in zip(values,row["swing_twist_rad"])):
            raise RuntimeError(f"Native SKL2 swing–twist numeric record differs at {name}: {values}")
        if name.endswith("-flexure"):
            sealed_bending[name]=values
    for stem in ("element",SLUG):
        found=sparql(run,run/(stem+".q42"),f"SELECT ?iri ?slot WHERE {{ ?iri {iri(NS+'skl2Slot')} ?slot }}",stem+"-rig-readback")
        if {r["?iri"]:int(r["?slot"]) for r in found}!=slots:
            raise RuntimeError(f"Native SKL2 and Q42 placental slot set differ: {stem}")
    return dict(skl2=slots,cbldNQuinCount=len(cbl),actualSealedSwingTwistRadians=sealed_bending)



def validate_model(run,primary,graph,shapes):
    positions,_=decode_geometry(primary)
    extent=max(max(p[k] for p in positions)-min(p[k] for p in positions) for k in range(3))
    fields=[("height_or_length_m",extent,"Derived"),("body_mass_kg","Unknown","Unknown"),
      ("cortical_bmd_g_cm3","Unknown","Unknown"),("kinematic_solver_regime","Bounded placental insertion and three-segment umbilical cord flexure","ModelAssumption"),
      ("joint_swing_twist_limits",[.16,.16,-.16,.16],"ModelAssumption"),
      ("musculotendon_actuation_pathways","Unknown","Unknown"),
      ("multiscale_strata_l0_l6",["L0","L1","L2","L3","L4","L5","L6QuantumPhysics"],"Derived")]
    payload=dict(subject_class="HumanAnatomy",asset_10d_path=str(primary),
      fields=[dict(name=key,value=value,claim_basis=basis) for key,value,basis in fields],shapes_ttl=shapes)
    master=ASSET
    link=claim(ASSET,"a:registeredCavity",iri(CAVITIES["maternal"]))
    wrong=claim(ASSET,"a:registeredCavity",sq(CAVITIES["maternal"]))
    duplicated=claim(ASSET,"a:registeredCavity",iri(NEUTRAL))
    variants={2:graph,3:graph.replace(link,"",1),4:graph.replace(link,wrong,1),5:graph+duplicated}
    messages=[
      dict(jsonrpc="2.0",id=1,method="initialize",params={"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":PRODUCER,"version":"1"}}),
      dict(jsonrpc="2.0",method="notifications/initialized")]
    for key,variant in variants.items():
        messages.append(dict(jsonrpc="2.0",id=key,method="tools/call",
            params={"name":"synth_validate_model","arguments":dict(payload,data_ttl=variant)}))
    env=dict(os.environ,SYNTH_INPUT_ROOT=r"C:\github",SYNTH_OUTPUT_ROOT=str(HERE))
    proc=subprocess.run([str(SYNTH),"mcp"],cwd=HERE,env=env,input="".join(json.dumps(m)+"\n" for m in messages),
         capture_output=True,encoding="utf-8",check=True,timeout=180)
    write_doc(run,"native-model.log",proc.stdout+"\n"+proc.stderr)
    reports={}
    for line in proc.stdout.splitlines():
        if line.startswith("{"):
            doc=json.loads(line)
            if doc.get("id") in variants:
                rep=doc["result"]
                reports[doc["id"]]=rep.get("structuredContent") or json.loads(rep["content"][0]["text"])
    if reports[2]["status"]!="pass" or not reports[2]["shacl_extension_validation"]["conforms"]:
        raise RuntimeError("Actual positive graph failed native model validation")
    rejected={}
    for test,key in (("missing",3),("mistyped-literal",4),("extra-cavity",5)):
        outcome=reports[key]["shacl_extension_validation"]
        if outcome["conforms"] or not any(master in row["focus_node"] for row in outcome["results"]):
            raise RuntimeError(f"Native SHACL accepted invalid placental binding: {test}")
        rejected[test]=outcome
    return dict(model=reports[2],nativeRejections=rejected)



def maternal_probe():
    rows=HEADER.copy()
    _,_,raw,_=CUTS["sagittal-placental-disk-maternal-intervillous-oblique"]
    p=normalized_plane(raw)
    rows.append(invoke("maternalprobe","manifold.configure_interactive_cutaway",
      "{source:"+sq("maternal.10d")+",plane_abcd:"+json.dumps(p)+"}"))
    execute_vibe(HERE/"native-maternal-probe-outward",source(rows,{"maternal-probe.json":"maternalprobe.descriptor"}),"maternal-probe.hmc",[("maternal.10d","10d",leaf("maternal"))])

def gross_probe():
    pro=stage_dir("gross")/"export/gross-placental-reference.10d"
    ptop=inspect_leaf(pro)
    crossing=native_crossing_screen(pro)
    save(HERE/"native-proper-crossing-screen.json",dict(source=pin(pro),sourceMeshSha256=sha_mesh(pro),physicalNativeMesh=crossing))
    c=topology_components(*decode_geometry(pro))
    save(HERE/"native-gross-probe.json",dict(topology=ptop,crossing=crossing,components=c))
    if not (stage_dir("gross")/"preview").exists():
        native(["preview","--asset",pro,"--out",stage_dir("gross")/"preview"],stage_dir("gross")/"preview.log")
    print(json.dumps(dict(topology=ptop,screen=crossing)))


def vessel_dissection():
    rows=HEADER.copy()
    paths=[loft(rows,"dissected_"+name.replace("-","_"),vessel_rings(name,START,END)) for name in ROUTES]
    mesh=combine(rows,"registered_vessel_domains",paths)
    rows.append(invoke("dissection","manifold.compile_10d",
        f'{{mesh:{mesh},entity_iri:"{ASSET}#full-cord-native-three-vessel-dissection"}}'))
    run=HERE/"native-vessel-dissection-outward"
    leafname="registered-three-vessel-lumen-dissection.10d"
    execute_vibe(run,source(rows,{leafname:"dissection"}),"registered-vessel-dissection.hmc")
    if not (run/"preview").exists():
        native(["preview","--asset",run/"export"/leafname,"--out",run/"preview"],run/"preview.log")
    path=run/"export"/leafname
    cross=native_crossing_screen(path)
    if cross["crossingPairs"]:
        raise RuntimeError("The independently registered visual vessel beams overlap")
    save(run/"dissection-verification.json",dict(geometry=inspect_leaf(path),source=pin(path),independentProperCrossingScreen=cross,
        scope="Three measured native full-length fluid geometries expose true helical course in the common anatomical frame."))




def basal_display():
    # Display-space-only rigid half turn. The registered anatomical corpus retains its original axes.
    def rotate(rings):
        return [[(x,-y,-z) for x,y,z in ring] for ring in rings]
    rows=HEADER.copy()
    parts=[loft(rows,"maternal_datum_view",rotate(rings_from_profile(DISK,96,.033)))]
    for i,(x,z,a,group) in enumerate(lobe_centres()):
        width=(.0144 if group else .0138)*(1+.055*sin(1.65*i))
        depth=.0077+.0024*(.5+.5*sin(i*1.93+.8))
        profile=[(-.01523-depth,.34),(-.01523-.85*depth,.67),(-.01523-.62*depth,.91),
                 (-.01523-.34*depth,1.),(-.01523-.12*depth,.90),(-.01523,.65)]
        rings=[ring(y,x,z,width*r,.94*width*r,44,.10,a+1.96*i) for y,r in profile]
        parts.append(loft(rows,"basal_profile_view_"+str(i+1),rotate(rings)))
    mesh=combine(rows,"basal_surface_view",parts)
    rows.append(invoke("surface","manifold.compile_10d",
          f'{{mesh:{mesh},entity_iri:"{ASSET}#maternal-basal-rotated-display-only"}}'))
    root=HERE/"native-basal-display"
    name="maternal-basal-cotyledons-rotated-display.10d"
    execute_vibe(root,source(rows,{name:"surface"}),"maternal-basal-display.hmc")
    if not (root/"preview").exists():
        native(["preview","--asset",root/"export"/name,"--out",root/"preview"],root/"preview.log")
    save(root/"display-registration.json",dict(source=pin(root/"export"/name),physicalCotyledonProfiles=18,
       intrinsicToDisplayRotation=[(1,0,0),(0,-1,0),(0,0,-1)],
       scope="Rigid display-only half turn of the same eighteen native basal profiles and opaque external disc. Native signed members retain original world-space placement."))




def chorionic_tree_probe():
    rows=HEADER.copy()
    tree=chorionic_tree(rows)
    rows.append(invoke("plate_vessels","manifold.compile_10d",
         f'{{mesh:{tree},entity_iri:"{ASSET}#native-chorionic-plate-vessel-profile"}}'))
    work=HERE/"native-chorionic-tree-attached"
    name="registered-chorionic-plate-vessel-profile.10d"
    execute_vibe(work,source(rows,{name:"plate_vessels"}),"registered-chorionic-tree.hmc")
    sourcepath=work/"export"/name
    result=native_crossing_screen(sourcepath)
    save(work/"chorionic-clearance.json",dict(source=pin(sourcepath),physicalNativeMesh=result,topology=inspect_leaf(sourcepath),
       scope="Same-coordinate fetal plate branch source, used to verify the localized repaired stem/branch-relative registration."))
    if result["crossingPairs"]:
        raise RuntimeError("Repaired chorionic branch source retains a physical intersection")
    if not (work/"preview").exists():
        native(["preview","--asset",sourcepath,"--out",work/"preview"],work/"preview.log")



def named_plane_rows():
    return {key:dict(member="outputs/controls/"+key+".json",
        reason=reason) for key,reason in {
         "transverse-umbilical-cord":"Exact common-cord cross-section. Three true physical outlines are verified against separately typed regional vessel windows.",
         "sagittal-placental-disk":"Exact registered sagittal placental anatomy. A separately named oblique samples the actual maternal space while retaining the villous tissue.",
         "oblique-chorionic-cord-insertion":"Exact registered oblique insertion, fetal plate and basal thickness context. Mixed air and cavity labels are neutral."}.items()}

def final():
    run=HERE/"canonical-attached"
    run.mkdir(exist_ok=True)
    geometry=check_geometry()
    save(HERE/"native-physical-tissue-and-vessel-fit.json",geometry)
    fields=field_checks()
    endpoints={name:row["endpointRegistration"] for name,row in geometry["nativeWholeVesselSurfaceBindings"].items()}
    scope_hold=CLINICAL_SCOPE+" The native sheath has a continuous chorionic insertion with measured gap 0 mm. Vessel chart endpoints retain finite registration, and trans-insertion vascular patency remains unverified."
    for route,end in endpoints.items():
        a=", ".join(f"{v*1000:.4f}" for v in end["actualNativeProximalCentroidM"])
        b=", ".join(f"{v*1000:.4f}" for v in end["actualNativeDistalCentroidM"])
        d=end["nearestRenderedChorionicBranchPoint"]["distanceM"]*1000
        scope_hold+=f" {route} native proximal ({a}) mm and distal ({b}) mm, with {d:.3f} mm to the nearest rendered chorionic branch from its proximal datum."
    if not fields["primary"]["commonFieldQualifiesAllThreeRoutes"]:
        scope_hold+=" The complete-system 56³ field retains measured coarse cord sampling limits. Complete common cord and individually signed wall and fluid members carry the resolved vessel evidence."
    if not fields["cord"]["commonFieldQualifiesAllThreeRoutes"]:
        scope_hold+=" Independent closed full-length native fluid domains carry the resolved three-region connectivity where the common cord lattice is underresolved."
    rig= functional_rig()
    save(HERE/"native-bounded-cord-rig.json",rig)
    cuts()
    picked,controls=check_sections()
    graph=metadata(run,picked,geometry)
    save(HERE/"source-admission-and-registration.json",dict(previousRegionalAsset=R2_ASSET,
       priorNativeSelection=pin(PRIOR/"canonical/selection-row.json"),sourceRefs=REFERENCE_URIS,
       nativePrimary=pin(leaf("primary")),nativeCommonCord=pin(leaf("cord")),
       wholePhysicalMeshDigest=geometry["nativeInlineGeometrySHA256"],registeredViews=named_plane_rows()))
    primary_dir=leaf("primary").parent
    pairs=[(SLUG+ext,ext[1:],primary_dir/(SLUG+ext)) for ext in (".10d",".sdfb")]
    stages=("cord","maternal",*("window-"+name for name in ROUTES),*("fluid-"+name for name in ROUTES))
    for key in stages:
        f=leaf(key)
        pairs.extend(((f.name,"10d",f),(key+".sdfb","sdfb",f.parent/(key+".sdfb")),
            ("authoring/"+key+".vibe","vibe",f.parent.parent/"source.vibe")))
    pairs.append(("authoring/whole-term-placenta.vibe","vibe",primary_dir.parent/"source.vibe"))
    pairs.append(("authoring/native-sections.vibe","vibe",HERE/"native-sections-attached/source.vibe"))
    for label,keys in (("sections",picked),("controls",controls)):
        for name in keys:
            rel=label+"/"+name+".json"
            pairs.append((rel,"json",HERE/"native-sections-attached/export"/rel))
    for name in ("element.n3","element.shacl.ttl","element.shex","authorship.n3","element.q42",SLUG+".q42",
                 "manifest.q42.yaml","ontology-verification.json","species.md"):
        pairs.append((name,"text" if name.endswith(".md") else name.rsplit(".",1)[-1],run/name))
    proofs_root=("native-physical-tissue-and-vessel-fit.json","native-proper-crossing-screen.json",
                 "native-signed-route-audit.json","native-bounded-cord-rig.json","native-section-audit.json","source-admission-and-registration.json")
    for evidence in proofs_root:
        pairs.append(("verification/"+evidence,"json",HERE/evidence))
    for algo in ("author.py","crossings.py"):
        pairs.append(("verification/"+algo,"text",HERE/algo))
    open_root=HERE/"native-open-context-attached"
    pairs.append(("authoring/exact-native-cut-displays.vibe","vibe",open_root/"source.vibe"))
    for display in sorted((open_root/"export").glob("*.10d")):
        pairs.append(("supplementary/native-open-context/"+display.name,"10d",display))
    for image in sorted(open_root.glob("*/*-view-assumed.png")):
        pairs.append(("supplementary/native-open-context/"+image.parent.name+"/"+image.name,"png",image))
    dis=HERE/"native-vessel-dissection-outward"
    pairs.append(("authoring/registered-helical-vessel-dissection.vibe","vibe",dis/"source.vibe"))
    pairs.append(("supplementary/vessel-dissection/registered-three-vessel-lumen-dissection.10d","10d",dis/"export/registered-three-vessel-lumen-dissection.10d"))
    pairs.append(("supplementary/vessel-dissection/dissection-verification.json","json",dis/"dissection-verification.json"))
    for png in sorted((dis/"preview").glob("*-view-assumed.png")):
        pairs.append(("supplementary/vessel-dissection/"+png.name,"png",png))
    basal=HERE/"native-basal-display"
    pairs.append(("authoring/maternal-basal-display.vibe","vibe",basal/"source.vibe"))
    for name in ("maternal-basal-cotyledons-rotated-display.10d","display-registration.json"):
        pairs.append(("supplementary/maternal-basal-display/"+name,"10d" if name.endswith(".10d") else "json",basal/("export/"+name if name.endswith(".10d") else name)))
    for png in sorted((basal/"preview").glob("*-view-assumed.png")):
        pairs.append(("supplementary/maternal-basal-display/"+png.name,"png",png))
    chorionic=HERE/"native-chorionic-tree-attached"
    pairs.append(("authoring/chorionic-plate-vessels.vibe","vibe",chorionic/"source.vibe"))
    pairs.append(("supplementary/chorionic-tree/registered-chorionic-plate-vessel-profile.10d","10d",chorionic/"export/registered-chorionic-plate-vessel-profile.10d"))
    pairs.append(("supplementary/chorionic-tree/chorionic-clearance.json","json",chorionic/"chorionic-clearance.json"))
    for png in sorted((chorionic/"preview").glob("*-view-assumed.png")):
        pairs.append(("supplementary/chorionic-tree/"+png.name,"png",png))
    names=bind(run,pairs)
    package=run/(SLUG+".hmc")
    save(run/"member-verification.json",verify_hmc_members(package,run/"export",names))
    strict=run/"strict"
    strict.mkdir(exist_ok=True)
    replay=strict/package.name
    if not replay.exists():
        native(["produce","--reopen",package,"--out",replay,"--export-dir",strict/"export"],run/"reopen.log")
    if sha(replay)!=sha(package):
        raise RuntimeError("Placental HMC strict reopen differs")
    primary=run/"export"/(SLUG+".10d")
    if not (run/"preview").exists():
        native(["preview","--asset",primary,"--out",run/"preview","--hmc",package,"--asset-key",MEMBER],run/"preview.log")
    verify=native(["verify-outputs",run/"export"],run/"verify.log")
    if json.loads(verify.stdout)["overall_technical_status"]!="pass":
        raise RuntimeError("Native output verification failed")
    body=inspect_leaf(primary)
    if body["meshTriangles"]<5500 or not all(body[key] for key in ("hasHolo","hasSdfb","hasCbld","hasSkl2")) or sha_mesh(primary)!=geometry["nativeInlineGeometrySHA256"]:
        raise RuntimeError("Published whole native geometry, field, or rig does not meet primary requirement")
    save(run/"native-model-validation.json",validate_model(run,primary,graph,SHAPES))
    save(run/"native-rig-q42-parity.json",native_rig(primary,run))
    previews={label:pin(run/"preview"/(stem+"-view-assumed.png")) for label,stem in
        (("front","front"),("side","side"),("threeQuarter","three-quarter"))}
    published={key:pin(value) for key,value in {"leaf":primary,"field":primary.with_suffix(".sdfb"),"bundle":package,
        "elementVault":run/"element.q42","structureVault":run/(SLUG+".q42")}.items()}
    proofs=[pin(HERE/n) for n in proofs_root]+[pin(run/n) for n in ("member-verification.json","native-model-validation.json","native-rig-q42-parity.json","ontology-verification.json")]
    selection=HERE/"selection.json"
    mainrow=dict(job=JOB,assetId=ASSET,producer=PRODUCER,scope=PRODUCT_SCOPE,openScope=scope_hold)
    save(selection,dict(rows=[dict(**mainrow,mode="repaired",packageRoot=HERE.as_posix(),files=published,threeViews=previews,strictHmc=pin(replay),reviewEvidence=proofs)]))
    artifacts={p for p in run.rglob("*") if p.is_file() and "strict/export" not in p.as_posix() and not p.name.endswith(".lock")}
    artifacts.update(Path(p["path"]) for p in proofs)
    artifacts.update((selection,HERE/"author.py",HERE/"crossings.py"))
    save(HERE/"producer-handoff.json",dict(**mainrow,canonicalSlug=SLUG,candidateRun=run.as_posix(),
         package=pin(package),strict=pin(replay),reopenMatch=True,primary=body,cutaways=picked,
         exactControls=controls,planeReviews=named_plane_rows(),cavityIriGate={"pass":True},
         attachmentAndVascularEndpoints={"continuousSheath":geometry["primaryPlacentalInsertionWitness"],"vesselEndpointRegistration":endpoints},
         artifacts=[pin(p) for p in sorted(artifacts)]))

if __name__=="__main__" and sys.argv[1]!="seal":
    options={"final":final,"context":context,"cuts":cuts,"probe-windows":lambda:cuts(True),"probe-maternal":maternal_probe,
             "gross-probe":gross_probe,"dissection":vessel_dissection,"basal-display":basal_display,"chorionic-probe":chorionic_tree_probe,"geometry":check_geometry,"fields":field_checks,"probe-fields":lambda:field_checks(True),"rig":functional_rig}
    result=options[sys.argv[1]]()
    if isinstance(result,dict):
        print(json.dumps(result))
