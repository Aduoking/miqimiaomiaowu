# -*- coding: utf-8 -*-
"""纯标准库 PDF 文本提取器 v2（飞书导出 PDF：逐字符定位 → 按坐标重排成行）"""
import re, zlib, sys, unicodedata

def get_objects(data):
    objs = {}
    for m in re.finditer(rb"(\d+)\s+\d+\s+obj\b", data):
        num = int(m.group(1)); start = m.end()
        sm = re.compile(rb"stream(\r\n|\n| )").search(data, start)
        em = data.find(b"endobj", start)
        if sm and (em < 0 or sm.start() < em):
            dictb = data[start:sm.start()]
            s = sm.end(); e = data.find(b"endstream", s)
            objs[num] = (dictb, data[s:e].rstrip(b"\r\n \t"))
        else:
            objs[num] = (data[start:em if em > 0 else start+4096], None)
    return objs

def inflate(raw):
    try: return zlib.decompress(raw)
    except Exception:
        try: return zlib.decompress(raw, -15)
        except Exception: return None

def parse_objstm(dictb, dec):
    mN = re.search(rb"/N\s+(\d+)", dictb); mF = re.search(rb"/First\s+(\d+)", dictb)
    if not mN or not mF: return {}
    n, first = int(mN.group(1)), int(mF.group(1))
    header = dec[:first].split()
    pairs = [(int(header[i]), int(header[i+1])) for i in range(0, 2*n, 2)]
    out = {}
    for i, (onum, off) in enumerate(pairs):
        end = pairs[i+1][1] if i+1 < len(pairs) else len(dec)
        out[onum] = (dec[first+off:first+end], None)
    return out

def parse_cmap(b):
    cmap = {}; width = 2
    w = re.search(rb"begincodespacerange\s*<([0-9A-Fa-f]+)>", b)
    if w: width = max(1, len(w.group(1))//2)
    for blk in re.finditer(rb"beginbfchar(.*?)endbfchar", b, re.S):
        for pm in re.finditer(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", blk.group(1)):
            src = int(pm.group(1), 16); dsthex = pm.group(2).decode()
            cmap[src] = "".join(chr(int(dsthex[i:i+4], 16)) for i in range(0, len(dsthex), 4))
    for blk in re.finditer(rb"beginbfrange(.*?)endbfrange", b, re.S):
        for pm in re.finditer(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", blk.group(1)):
            lo, hi, dst = int(pm.group(1),16), int(pm.group(2),16), int(pm.group(3),16)
            for c in range(lo, hi+1):
                if c - lo > 0xFFFF: break
                cmap[c] = chr(dst + (c - lo))
    return cmap, width

def pdf_literal_unescape(b):
    out = bytearray(); i = 0
    while i < len(b):
        c = b[i]
        if c == 0x5c:
            i += 1
            if i >= len(b): break
            n = b[i]
            mp = {0x6e:10,0x72:13,0x74:9,0x62:8,0x66:12,0x28:40,0x29:41,0x5c:92}
            if n in mp: out.append(mp[n]); i += 1
            elif 0x30 <= n <= 0x37:
                j = 0
                while j < 3 and i+j < len(b) and 0x30 <= b[i+j] <= 0x37: j += 1
                out.append(int(b[i:i+j], 8)); i += j
            else: out.append(n); i += 1
        else: out.append(c); i += 1
    return bytes(out)

def decode_show(s, cmap, width):
    if s.startswith(b"<") and s.endswith(b">"):
        try: raw = bytes.fromhex(re.sub(rb"\s", b"", s[1:-1]).decode())
        except Exception: return ""
    else:
        raw = pdf_literal_unescape(s[1:-1])
    out = []
    if width == 1:
        for c in raw: out.append(cmap.get(c, ""))
    else:
        for i in range(0, len(raw) - len(raw)%2, 2):
            out.append(cmap.get((raw[i]<<8)|raw[i+1], ""))
    return "".join(out)

TOKEN = re.compile(rb"""
    (?P<font>/\w+\s+(?P<fsize>[\d.]+)\s+Tf)
  | (?P<tm>(?P<tmn>[-\d.]+)\s+[-\d.]+\s+[-\d.]+\s+[-\d.]+\s+(?P<tmx>[-\d.]+)\s+(?P<tmy>[-\d.]+)\s+Tm)
  | (?P<td>(?P<tdx>[-\d.]+)\s+(?P<tdy>[-\d.]+)\s+T[dD]\b)
  | (?P<tstar>T\*)
  | (?P<tjarr>\[(?:<[0-9A-Fa-f\s]*>|\([^)]*\)|[-\d.]+\s*)+\]\s*TJ)
  | (?P<show><[0-9A-Fa-f\s]*>|\([^)]*\))\s*(?:Tj|')
  | (?P<et>\bET\b)
""", re.X)

def reconstruct(pieces, ytol=3.0):
    # pieces: (y, x, text, size)
    if not pieces: return ""
    rows = {}
    for y, x, t, sz in pieces:
        key = round(y / ytol) * ytol
        rows.setdefault(key, []).append((x, t, sz))
    lines = []
    for key in sorted(rows):
        row = sorted(rows[key])
        line = ""; prev_end = None; prev_sz = row[0][2]
        for x, t, sz in row:
            w_est = len(t) * sz * 0.55
            if prev_end is not None:
                gap = x - prev_end
                if gap > prev_sz * 5.5: line += "\t"
                elif gap > prev_sz * 1.1 and not line.endswith(" "): line += " "
            line += t
            prev_end = x + w_est; prev_sz = sz
        lines.append(line.rstrip())
    return "\n".join(l for l in lines if l.strip())

def main(pdf, outpath):
    data = open(pdf, "rb").read()
    objs = get_objects(data)
    for num, (dictb, raw) in list(objs.items()):
        if raw is not None and b"/ObjStm" in dictb:
            dec = inflate(raw)
            if dec:
                for on, (db, _) in parse_objstm(dictb, dec).items():
                    objs.setdefault(on, (db, None))
    font_tounicode = {}
    for num, (dictb, raw) in objs.items():
        if b"/ToUnicode" in dictb:
            mt = re.search(rb"/ToUnicode\s+(\d+)\s+\d+\s+R", dictb)
            if mt:
                tuobj = objs.get(int(mt.group(1)))
                if tuobj and tuobj[1] is not None:
                    dec = inflate(tuobj[1])
                    if dec: font_tounicode[num] = parse_cmap(dec)
    pages = [(n, d) for n, (d, r) in objs.items() if re.search(rb"/Type\s*/Page\b", d)]
    out_lines = []
    for pnum, pdict in pages:
        fres = {}
        mfr = re.search(rb"/Font\s*<<(.+?)>>", pdict, re.S)
        if mfr:
            for fm in re.finditer(rb"/(\w+)\s+(\d+)\s+\d+\s+R", mfr.group(1)):
                ent = font_tounicode.get(int(fm.group(2)))
                if ent: fres[fm.group(1)] = ent
        content = b""
        mc = re.search(rb"/Contents\s*(\[([^\]]*)\]|(\d+)\s+\d+\s*R)", pdict)
        if mc:
            if mc.group(2):
                for cm2 in re.finditer(rb"(\d+)\s+\d+\s*R", mc.group(2)):
                    o = objs.get(int(cm2.group(1)))
                    if o and o[1] is not None:
                        d = inflate(o[1])
                        if d: content += d + b"\n"
            elif mc.group(3):
                o = objs.get(int(mc.group(3)))
                if o and o[1] is not None:
                    d = inflate(o[1])
                    if d: content = d
        if not content: continue
        cur = None; cur_w = 2; size = 12.0; x = y = 0.0
        pieces = []
        for tok in TOKEN.finditer(content):
            g = tok.groupdict()
            if g["font"]:
                fname = re.match(rb"/(\w+)", g["font"]).group(1)
                ent = fres.get(fname)
                if ent: cur, cur_w = ent
                if g["fsize"]: size = float(g["fsize"])
            elif g["tm"]:
                x = float(g["tmx"]); y = float(g["tmy"])
            elif g["td"]:
                x += float(g["tdx"]); y += float(g["tdy"])
            elif g["tstar"]:
                y += size * 1.25
            elif g["tjarr"] or g["show"]:
                texts = []
                if g["tjarr"]:
                    body = g["tjarr"][1:g["tjarr"].rfind(b"]")]
                    for sm in re.finditer(rb"(<[0-9A-Fa-f\s]*>|\([^)]*\))|(-?[\d.]+)", body):
                        if sm.group(1) and cur:
                            texts.append(decode_show(sm.group(1), cur, cur_w))
                        elif sm.group(2):
                            x += float(sm.group(2)) * size * 0.01
                else:
                    if cur: texts.append(decode_show(g["show"], cur, cur_w))
                t = "".join(texts)
                if t:
                    pieces.append((y, x, t, size))
                    x += len(t) * size * 0.55
        page_text = reconstruct(pieces)
        page_text = unicodedata.normalize("NFKC", page_text).replace("\x01", "")
        out_lines.append(f"\n===== 第 {len(out_lines)+1} 页 =====\n{page_text}")
    txt = "\n".join(out_lines)
    open(outpath, "w", encoding="utf-8").write(txt)
    print(f"OK pages={len(pages)} chars={len(txt)} -> {outpath}")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
