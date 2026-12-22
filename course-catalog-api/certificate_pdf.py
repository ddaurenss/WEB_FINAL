"""Generate a printable certificate with an embedded Unicode TrueType font."""

import zlib
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from fontTools.ttLib import TTFont


@lru_cache(maxsize=1)
def _font_data():
    data = Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf').read_bytes()
    font = TTFont(BytesIO(data))
    scale = 1000 / font['head'].unitsPerEm
    cmap = {code: font.getGlyphID(name) for code, name in font.getBestCmap().items()}
    widths = {font.getGlyphID(name): round(width * scale)
              for name, (width, _) in font['hmtx'].metrics.items()}
    head, hhea = font['head'], font['hhea']
    bbox = tuple(round(value * scale) for value in (head.xMin, head.yMin, head.xMax, head.yMax))
    ascent, descent = round(hhea.ascent * scale), round(hhea.descent * scale)
    font.close()
    return zlib.compress(data), len(data), cmap, widths, bbox, ascent, descent


def _stream(data, extra=b''):
    return b'<< /Length %d %s >>\nstream\n' % (len(data), extra) + data + b'\nendstream'


def render_certificate(certificate):
    compressed, font_length, cmap, widths, bbox, ascent, descent = _font_data()
    width, height = 842, 595
    rows = [
        (28, 485, 'Certificate of Completion', False),
        (15, 425, 'This certifies that', False),
        (26, 375, certificate.student_name[:100], True),
        (15, 325, 'successfully completed the course', False),
        (20, 280, certificate.course_title[:120], False),
        (11, 85, f'Certificate code: {certificate.code} · Issued: {certificate.issued_at:%Y-%m-%d}', False),
    ]
    used = {}
    drawing = [b'0.75 0.02 0.08 RG 4 w 28 28 786 539 re S']
    for size, y, label, accent in rows:
        glyphs = []
        for char in label:
            gid = cmap.get(ord(char), cmap[ord('?')])
            used.setdefault(gid, char)
            glyphs.append(gid)
        length = sum(widths.get(gid, 1000) for gid in glyphs) * size / 1000
        actual_size = min(size, 750 * size / max(length, 1))
        x = (width - length * actual_size / size) / 2
        encoded = ''.join(f'{gid:04X}' for gid in glyphs)
        color = '0.75 0.02 0.08' if accent else '0.12 0.12 0.14'
        drawing.append(f'BT {color} rg /F1 {actual_size:.2f} Tf 1 0 0 1 {x:.2f} {y} Tm <{encoded}> Tj ET'.encode())
    mappings = [f'<{gid:04X}> <{char.encode("utf-16-be").hex().upper()}>' for gid, char in sorted(used.items())]
    cmap_lines = [b'/CIDInit /ProcSet findresource begin 12 dict begin begincmap',
                  b'/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def',
                  b'/CMapName /CertificateUnicode def /CMapType 2 def',
                  b'1 begincodespacerange <0000> <FFFF> endcodespacerange']
    for start in range(0, len(mappings), 100):
        group = mappings[start:start + 100]
        cmap_lines.append(f'{len(group)} beginbfchar\n' + '\n'.join(group) + '\nendbfchar')
    cmap_lines.append(b'endcmap CMapName currentdict /CMap defineresource pop end end')
    unicode_map = b'\n'.join(line.encode() if isinstance(line, str) else line for line in cmap_lines)
    width_entries = ' '.join(f'{gid} [{widths.get(gid, 1000)}]' for gid in sorted(used))
    bbox_text = ' '.join(map(str, bbox))
    objects = [
        b'<< /Type /Catalog /Pages 2 0 R >>',
        b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
        f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {width} {height}] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>'.encode(),
        _stream(b'\n'.join(drawing)),
        b'<< /Type /Font /Subtype /Type0 /BaseFont /DejaVuSans /Encoding /Identity-H /DescendantFonts [6 0 R] /ToUnicode 9 0 R >>',
        f'<< /Type /Font /Subtype /CIDFontType2 /BaseFont /DejaVuSans /CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> /FontDescriptor 7 0 R /CIDToGIDMap /Identity /W [{width_entries}] >>'.encode(),
        f'<< /Type /FontDescriptor /FontName /DejaVuSans /Flags 32 /FontBBox [{bbox_text}] /ItalicAngle 0 /Ascent {ascent} /Descent {descent} /CapHeight 730 /StemV 80 /FontFile2 8 0 R >>'.encode(),
        _stream(compressed, f'/Filter /FlateDecode /Length1 {font_length}'.encode()),
        _stream(unicode_map),
    ]
    result = bytearray(b'%PDF-1.7\n%\xe2\xe3\xcf\xd3\n')
    offsets = [0]
    for number, obj in enumerate(objects, 1):
        offsets.append(len(result))
        result.extend(f'{number} 0 obj\n'.encode() + obj + b'\nendobj\n')
    xref = len(result)
    result.extend(f'xref\n0 {len(offsets)}\n0000000000 65535 f \n'.encode())
    for offset in offsets[1:]:
        result.extend(f'{offset:010d} 00000 n \n'.encode())
    result.extend(f'trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode())
    return bytes(result)
