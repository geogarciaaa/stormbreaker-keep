"""make_font.py - how qml/font was made from DM Sans (SIL Open Font License 1.1): python tests/make_font.py DMSans[opsz,wght].ttf qml/font. Needs fonttools."""
import sys
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools import subset
src,out=sys.argv[1:3]
for file,name,w in(("text.ttf","SBK Text",500),("strong.ttf","SBK Strong",700)):
    f=instantiateVariableFont(TTFont(src),{"wght":w,"opsz":24 if w==500 else 32})
    o=subset.Options(); o.hinting=False; o.layout_features=["kern"]; o.name_IDs=[0,1,2,3,4,5,6,13,14]; o.notdef_outline=True; o.legacy_kern=True
    s=subset.Subsetter(o); s.populate(unicodes=list(range(0x20,0x7f))+[0xa0,0xb7,0x2013,0x2018,0x2019,0x201c,0x201d,0x2026]); s.subset(f)
    n=f["name"]
    for r in list(n.names):
        v={1:name,2:"Regular",3:name+" (DM Sans)",4:name,6:name.replace(" ","")}.get(r.nameID)
        if v: n.setName(v,r.nameID,r.platformID,r.platEncID,r.langID)
    f["OS/2"].usWeightClass=400; f["OS/2"].fsSelection=(f["OS/2"].fsSelection&~0x21)|0x40; f["head"].macStyle=0
    f.save(out+"/"+file)
