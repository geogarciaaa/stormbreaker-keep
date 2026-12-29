import struct,sys,re,pickle,os
LIBRARY='extracted/APL-C/DipoClient.dll'
# the car's own files are not in the repository: their place is SENSUS_CAPTURE, or a folder `build/capture` that has the library, in this folder or in one of those above it
def capture():
    here=os.path.dirname(os.path.abspath(__file__))
    while not os.path.isfile(here+'/build/capture/'+LIBRARY):
        if os.path.dirname(here)==here: sys.exit("the files of the car are not here: set SENSUS_CAPTURE to their folder")
        here=os.path.dirname(here)
    return here+'/build/capture'
R=(os.environ.get('SENSUS_CAPTURE') or capture())+'/'
class PE:
    def __init__(s,exe,dec):
        s.d=d=open(exe,'rb').read(); pe=struct.unpack_from('<I',d,0x3c)[0]; n=struct.unpack_from('<H',d,pe+6)[0]; o=struct.unpack_from('<H',d,pe+20)[0]
        s.base=struct.unpack_from('<I',d,pe+52)[0]; s.sec=[]
        for i in range(n):
            q=pe+24+o+40*i; vs,va,rs,ra=struct.unpack_from('<4I',d,q+8); s.sec.append((d[q:q+8].rstrip(b'\0').decode(),va,vs,ra,rs))
        s.f=[]; cur=None
        for l in open(dec,errors='replace'):
            m=re.match(r'// ===== FUNCTION (.*?)\s+@ ([0-9a-f]+) =====',l)
            if m: cur=[m[1],int(m[2],16),[]]; s.f.append(cur)
            elif cur: cur[2].append(l)
        s.f.sort(key=lambda x:x[1]); s.at={x[1]:x for x in s.f}
    def va(s,off):
        for n,v,vs,ra,rs in s.sec:
            if ra<=off<ra+rs: return s.base+v+off-ra
    def off(s,va):
        for n,v,vs,ra,rs in s.sec:
            if v<=va-s.base<v+rs: return ra+va-s.base-v
    def word(s,va):
        o=s.off(va); return struct.unpack_from('<I',s.d,o)[0] if o is not None else None
    def text(s,va):
        o=s.off(va)
        if o is None: return None
        m=re.match(rb'(?:[\x09\x0a\x0d\x20-\x7e]\x00){3,}',s.d[o:o+600]) 
        if m: return 'L"'+m[0].decode('utf-16le')[:110]+'"'
        m=re.match(rb'[\x09\x0a\x0d\x20-\x7e]{4,}',s.d[o:o+300]); return '"'+m[0].decode()[:110]+'"' if m else None
    def owner(s,va):
        import bisect
        i=bisect.bisect_right([x[1] for x in s.f],va)-1; return s.f[i] if i>=0 else None
    def users(s,text,exact=True):
        w=text.encode('utf-16le'); out=[]; p=-1
        while (p:=s.d.find(w,p+1))>=0:
            if exact and s.d[p+len(w):p+len(w)+2]!=b'\0\0': continue
            v=s.va(p)
            if v is None: continue
            k=struct.pack('<I',v); q=-1
            while (q:=s.d.find(k,q+1))>=0:
                a=s.va(q); o=s.owner(a) if a else None
                if o: out.append((o[0],hex(o[1]),hex(a)))
        return sorted(set(out))
    def show(s,at,most=400):
        f=s.at.get(at) or s.owner(at); t=''.join(f[2][:most])
        def sub(m):
            a=int(m[1],16); w=s.word(a); x=s.text(w) if w else None; g=s.at.get(w) or s.at.get((w or 0)&~1)
            return m[0]+('{%s}'%(x or (g and g[0]) or (hex(w) if w is not None else '?')))
        return '// %s @ %x\n'%(f[0],f[1])+re.sub(r'\b_?DAT_([0-9a-f]{8})\b',sub,t)
    def callers(s,name): return [(x[0],hex(x[1])) for x in s.f if re.search(r'\b'+re.escape(name)+r'\b',''.join(x[2])) and x[0]!=name]
def dipo(): return PE(R+'extracted/APL-C/DiPO.exe',R+'ghidra-out/DiPOC.txt')
def client(): return PE(R+LIBRARY,R+'ghidra-out/DipoClient_full.txt')
