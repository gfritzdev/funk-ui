"""Bitmap fonts in the client's atlas layout.

A font TGA holds the glyphs for characters 33..255 in rows. Under each row is a
marker row: one opaque pixel at x=0, then one opaque run per glyph giving that
glyph's cell (left edge and advance). A row's cells span from the previous
marker row to this one. Empty texels are transparent white.
"""
import json
import os

from . import chrome
from .images import Image, read_tga

FIRST, LAST = 33, 255


def read_layout(path):
    """Return (image, cells) where cells[i] = (x, y, w, h) for character FIRST+i."""
    img = read_tga(path)
    opaque = lambda x, y: img.px[(y * img.w + x) * 4 + 3] > 128
    cells = []
    prev = -1
    for y in range(img.h):
        if not opaque(0, y):
            continue
        x = 1
        while x < img.w:
            if opaque(x, y):
                x0 = x
                while x < img.w and opaque(x, y):
                    x += 1
                cells.append((x0, prev + 1, x - x0, y - prev - 1))
            else:
                x += 1
        prev = y
    return img, cells


def ink_rows(img, cell):
    """First and last row (relative to the cell) holding light glyph pixels."""
    x0, y0, w, h = cell
    rows = [y for y in range(h) if any(
        img.px[((y0 + y) * img.w + x) * 4 + 3] > 96 and img.px[((y0 + y) * img.w + x) * 4] > 128
        for x in range(x0, x0 + w))]
    return (rows[0], rows[-1]) if rows else (None, None)


def metrics(path):
    img, cells = read_layout(path)
    cell = lambda ch: cells[ord(ch) - FIRST]
    cap = ink_rows(img, cell('H'))
    xh = ink_rows(img, cell('x'))
    desc = ink_rows(img, cell('g'))
    return {'size': (img.w, img.h), 'cells': len(cells), 'cell_h': cell('H')[3], 'cap_top': cap[0],
            'baseline': cap[1], 'x_top': xh[0], 'descent': desc[1],
            'w_H': cell('H')[2], 'w_n': cell('n')[2], 'w_0': cell('0')[2], 'w_i': cell('i')[2]}


PAGE = r'''<!doctype html><html><head><meta charset="utf-8"><style>
@font-face{font-family:F;src:url("%(font_url)s");font-weight:100 900}
html,body{margin:0;background:transparent}canvas{display:block}
</style></head><body><canvas id="c" width="%(size)d" height="%(size)d"></canvas><script>
const spec=%(spec)s;
document.fonts.load(spec.px+'px F').then(()=>{
 const c=document.getElementById('c'),g=c.getContext('2d');
 g.font=(spec.weight||'normal')+' '+spec.px+'px F';g.textBaseline='alphabetic';
 const dec=new TextDecoder('windows-1252');
 let x=1+spec.lead,y=0;const rows=[];let row=[];
 for(let code=33;code<=255;code++){
  let ch=dec.decode(new Uint8Array([code]));
  if(code==127||code==129||code==141||code==143||code==144||code==157||code==160||code==173)ch='';
  if(spec.upper&&ch&&ch.toUpperCase().length==1)ch=ch.toUpperCase();
  let adv=ch?g.measureText(ch).width:spec.px*0.3;
  let w=Math.max(1,Math.round(adv+spec.track))+spec.pad;
  if(spec.slab){ch='#';w=spec.slab.w}
  let dx=0;
  if(spec.digits&&code>=48&&code<=57){dx=spec.digits.lead+Math.floor((spec.digits.w-w)/2);w=spec.digits.lead+spec.digits.w}
  if(x+w+spec.gap>spec.size){rows.push(row);row=[];x=1+spec.lead;y+=spec.cell_h+1}
  row.push({ch,x,y,w,dx});x+=w+spec.gap;
 }
 rows.push(row);
 const draw=(dx,dy,style)=>{g.fillStyle=style;for(const r of rows)for(const k of r)if(k.ch){g.save();g.beginPath();g.rect(k.x,k.y,k.w,spec.cell_h);g.clip();g.fillText(k.ch,k.x+spec.ox+k.dx+dx,k.y+spec.baseline+1+dy);g.restore()}};
 if(spec.slab){g.fillStyle='#fff';const L=spec.slab.lean,S=spec.slab.h;for(const r of rows)for(const k of r){g.beginPath();g.moveTo(k.x+L,k.y);g.lineTo(k.x+k.w,k.y);g.lineTo(k.x+k.w-L,k.y+S);g.lineTo(k.x,k.y+S);g.closePath();g.fill()}}
 else{for(const s of spec.shadow)draw(s[0],s[1],s[2]);
 draw(0,0,'#fff');if(spec.bold2)draw(0,0,'#fff');}
 g.fillStyle='#fff';
 for(const r of rows){const my=r[0].y+spec.cell_h;g.fillRect(0,my,1,1);for(const k of r)g.fillRect(k.x,my,k.w,1)}
 document.title='done '+rows.length+' '+(y+spec.cell_h+1);
});
</script></body></html>'''


def build(spec, font_path, out_tga, work_dir, write_tga):
    """Render one bitmap font. spec keys: name, px, cell_h, baseline, size, and optional
    weight, track, pad, ox, gap, lead, shadow=[[dx,dy,css colour],...], bold2, and
    digits={'w': W, 'lead': L}: every figure gets a cell L + W wide and is centred in the W, so a number set
    flush right has each figure, and the L of air before it, in a known place."""
    full = {'weight': 'normal', 'track': 0, 'pad': 0, 'ox': 0, 'gap': 3, 'lead': 4, 'shadow': [], 'bold2': False, 'upper': False, 'slab': None, 'digits': None}
    full.update(spec)
    html = os.path.join(work_dir, f"font_{spec['name']}.html")
    open(html, 'w').write(PAGE % {'font_url': 'file://' + os.path.abspath(font_path), 'size': full['size'],
                                  'spec': json.dumps(full)})
    img = chrome.render(html, full['size'], full['size'])
    px = img.px
    for i in range(0, len(px), 4):
        if px[i + 3] == 0:
            px[i] = px[i + 1] = px[i + 2] = 255
    write_tga(out_tga, img)
    _, cells = read_layout(out_tga)
    if len(cells) != LAST - FIRST + 1:
        raise RuntimeError(f"{spec['name']}: {len(cells)} glyph cells, expected {LAST - FIRST + 1}; enlarge 'size'")
    return img
