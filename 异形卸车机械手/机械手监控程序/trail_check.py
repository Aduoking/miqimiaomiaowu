"""trail_check.py — 离线分析轨迹 CSV, 量化「直线走曲线」
用法:
  python trail_check.py                       # 分析 logs 下最新的 CSV
  python trail_check.py logs\\trail_20261118_153000.csv
输出: 每个运动段(静止分隔)的 起止/行程/时长/速度 + 最大弦偏差(mm) + 偏差最大点位置
判定: 弦偏差 = 点到「段首->段尾连线」的垂直距离; 纯转姿态段(X/Z 几乎不动)自动跳过
"""
import csv
import math
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def load(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def segs(rows):
    """按 moving=0 (间隔>0.5s 的静止) 切段"""
    out, cur = [], []
    for r in rows:
        if r["moving"] == "1":
            cur.append(r)
        else:
            if cur:
                out.append(cur)
                cur = []
    if cur:
        out.append(cur)
    return out


def seg_metrics(cur):
    x0, z0 = float(cur[0]["endX"]), float(cur[0]["endZ"])
    x1, z1 = float(cur[-1]["endX"]), float(cur[-1]["endZ"])
    chord = math.hypot(x1 - x0, z1 - z0)
    t0, t1 = float(cur[0]["ts"]), float(cur[-1]["ts"])
    dt = t1 - t0
    # 实际路径长
    plen = 0.0
    px, pz = x0, z0
    maxdev, maxpos = 0.0, 0.0
    for r in cur:
        x, z = float(r["endX"]), float(r["endZ"])
        plen += math.hypot(x - px, z - pz)
        if chord > 1.0:  # 弦长>1mm 才算偏差(纯转姿态段跳过)
            # 点到直线距离
            d = abs((x1 - x0) * (z - z0) - (z1 - z0) * (x - x0)) / chord
            if d > maxdev:
                maxdev = d
                maxpos = math.hypot(x - x0, z - z0)
        px, pz = x, z
    return dict(chord=chord, plen=plen, dt=dt, maxdev=maxdev, maxpos=maxpos,
                t0=t0, x0=x0, z0=z0, x1=x1, z1=z1)


def main():
    d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
    if len(sys.argv) > 1:
        path = sys.argv[1]
    else:
        cands = sorted(f for f in os.listdir(d) if f.endswith(".csv"))
        if not cands:
            print("logs 下没有 CSV")
            return
        path = os.path.join(d, cands[-1])
    rows = load(path)
    print("文件:", path, " 共", len(rows), "行")
    ss = segs(rows)
    print("运动段:", len(ss))
    bad = 0
    for i, cur in enumerate(ss):
        m = seg_metrics(cur)
        if m["dt"] < 0.3:
            continue
        v = m["plen"] / m["dt"] if m["dt"] > 0 else 0
        flag = ""
        if m["chord"] > 20 and m["maxdev"] > 2.0:
            flag = "  <<< 偏差大"
            bad += 1
        print("段%02d %s (%.0f,%.0f)->(%.0f,%.0f) 弦%.0fmm 路径%.0fmm %.1fs 均速%.0fmm/s "
              "最大弦偏差 %.2fmm @距起点%.0fmm%s"
              % (i + 1, m["t0"], m["x0"], m["z0"], m["x1"], m["z1"],
                 m["chord"], m["plen"], m["dt"], v, m["maxdev"], m["maxpos"], flag))
    print()
    print("弦偏差>2mm 的段:", bad)


if __name__ == "__main__":
    main()
