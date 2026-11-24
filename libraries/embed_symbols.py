"""
Copy the schematic symbols a diagram uses from `libraries/symbols.svg` into the diagram.

`symbols.svg` is the single, Inkscape-editable source for every symbol: one visible
sheet, grouped by component type, with each symbol as a group on the 10 px grid and
its name written above it.

- The group's id is the symbol id, e.g. `<g id="cap-unpol">` -> `#cap-unpol`.
- Inside the group, coordinates are relative to the symbol's top-left corner.
- `rect.bounds` (dashed grey frame at 0,0) gives the symbol's size w x h.
- `circle.pin` (red dots) mark the pin ends wires connect to.
- Everything else in the group is the artwork. Blue (#3465a4) strokes/fills become
  `currentColor`, so a diagram can recolour a symbol with `style="color:..."` on
  its <use>.

For every `<use href="#foo">` / `xlink:href="#foo"` in a diagram, the matching symbol
is written into the diagram's `<defs id="symbols">` block, replacing whatever was
there. Symbols no longer referenced are dropped. Each embedded symbol also gets an
invisible 'snapbox' rect padded by one grid step, so in Inkscape a <use> clone's
visual bounding box snaps cleanly to the grid. Diagrams stay self-contained for the
browser and for Inkscape; re-run this on a diagram after editing a symbol it uses.

Run with:  python libraries/embed_symbols.py path/to/diagram.svg [...]
List the library (id, size, pin ends):  python libraries/embed_symbols.py --list   (or -l)
"""
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

LIB = Path(__file__).parent / 'symbols.svg'

GRID = 10
NL = chr(10)
BLUE = '#3465a4'
SVG_NS = '{http://www.w3.org/2000/svg}'
STYLE = '''<style>
    .sw { stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
    .sw-thick { stroke-width: 2.6; stroke-linecap: round; stroke-linejoin: round; }
    text { font-family: Arial, Helvetica, sans-serif; }
  </style>'''
# Geometry/presentation attributes copied through to the diagram. Everything else
# (Inkscape ids, sodipodi:* bookkeeping, ...) is dropped.
KEEP = ('d', 'x', 'y', 'x1', 'y1', 'x2', 'y2', 'cx', 'cy', 'r', 'rx', 'ry', 'width', 'height',
        'points', 'transform', 'fill', 'stroke', 'class', 'font-size', 'text-anchor',
        'stroke-dasharray', 'stroke-width')
# Helper elements in the library sheet that are not part of the artwork.
HELPERS = ('bounds', 'pin')


def num(v):
    v = round(float(v), 2)
    return int(v) if v == int(v) else v


def colour(c):
    c = c.strip()
    return 'currentColor' if c.lower() in (BLUE, 'rgb(52,101,164)') else c


def attrs_of(el):
    """Normalise an element's attributes, folding an Inkscape `style="..."` into
    plain attributes and the shared stroke classes."""
    a = {k: v for k, v in el.attrib.items() if k in KEEP}
    for decl in el.attrib.get('style', '').split(';'):
        if ':' in decl:
            k, v = (s.strip() for s in decl.split(':', 1))
            if k in ('fill', 'stroke', 'stroke-width', 'stroke-dasharray', 'font-size', 'text-anchor'):
                a[k] = v
    for k in ('fill', 'stroke'):
        if k in a:
            a[k] = colour(a[k])
    if 'stroke-width' in a and 'class' not in a:
        sw = float(re.sub(r'[a-z]+$', '', a['stroke-width']))
        if abs(sw - 2) < 0.15:
            a['class'] = 'sw'
        elif abs(sw - 2.6) < 0.15:
            a['class'] = 'sw-thick'
    if a.get('class') in ('sw', 'sw-thick'):
        a.pop('stroke-width', None)
    order = {k: i for i, k in enumerate(KEEP)}
    return ''.join(f' {k}={quoteattr(a[k])}' for k in sorted(a, key=order.get))


def serialise(el, indent):
    tag = el.tag.replace(SVG_NS, '')
    if '}' in tag:      # sodipodi:/inkscape: elements
        return []
    pad = ' ' * indent
    kids = [line for child in el for line in serialise(child, indent + 2)]
    text = escape((el.text or '').strip())
    if tag in ('text', 'tspan'):
        inner = text + ''.join(k.strip() + escape((c.tail or '').strip()) for k, c in zip(kids, el))
        return [f'{pad}<{tag}{attrs_of(el)}>{inner}</{tag}>']
    if kids:
        return [f'{pad}<{tag}{attrs_of(el)}>', *kids, f'{pad}</{tag}>']
    return [f'{pad}<{tag}{attrs_of(el)}/>']


def load_library():
    """Read symbols.svg -> {id: (w, h, pins, '<symbol>...</symbol>')}."""
    lib = {}
    for g in ET.parse(LIB).getroot().iter(f'{SVG_NS}g'):
        bounds = next((c for c in g if c.attrib.get('class') == 'bounds'), None)
        if bounds is None or 'id' not in g.attrib:
            continue
        sid = g.attrib['id']
        w, h = num(bounds.attrib['width']), num(bounds.attrib['height'])
        pins = [(num(c.attrib['cx']), num(c.attrib['cy'])) for c in g if c.attrib.get('class') == 'pin']
        body = [f'    <rect class="snapbox" x="{-GRID}" y="{-GRID}" width="{num(w + 2 * GRID)}" height="{num(h + 2 * GRID)}" fill="none" stroke="none"/>']
        for child in g:
            if child.attrib.get('class') not in HELPERS:
                body += serialise(child, 4)
        lib[sid] = (w, h, pins, f'  <symbol id="{sid}" overflow="visible">' + NL + NL.join(body) + NL + '  </symbol>')
    return lib


def sync(path, lib):
    src = Path(path).read_text(encoding='utf-8')
    refs = sorted(set(re.findall(r'href="#([^"]+)"', src)))
    used = [r for r in refs if r in lib]
    block = ('<defs id="symbols"><!-- GENERATED from libraries/symbols.svg by embed_symbols.py; do not hand-edit -->' + NL
             + '  ' + STYLE + NL
             + NL.join(lib[r][3] for r in used) + NL + '</defs>')
    existing = re.compile(r'<defs\s+id="symbols">.*?</defs>', re.S)
    if existing.search(src):
        out = existing.sub(lambda _: block, src, count=1)
    else:
        out = re.sub(r'(<svg\b[^>]*>\s*)', lambda m: m.group(1) + block + NL, src, count=1)
    Path(path).write_text(out, encoding='utf-8', newline=NL)
    unknown = [r for r in refs if r not in used]
    print(f'{path}: embedded {len(used)} symbols'
          + (f'; refs not in library (markers etc.): {unknown}' if unknown else ''))


def list_library(lib):
    for sid in sorted(lib):
        w, h, pins, _ = lib[sid]
        print(f'{sid:36} {w:>4} x {h:<4} pins: ' + ' '.join(f'{x},{y}' for x, y in pins))


if __name__ == '__main__':
    library = load_library()
    if sys.argv[1:] in (['--list'], ['-l']):
        list_library(library)
    else:
        for p in sys.argv[1:]:
            sync(p, library)
