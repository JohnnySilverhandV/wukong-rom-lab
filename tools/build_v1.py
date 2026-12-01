#!/usr/bin/env python3
"""悟空外传 MD 简易版 v1 —— 参数化构建脚本。

从原版 ROM (wkwzxzb.md) 重建简易版成品：
  1) 三角色成长表 @0x21FEA / 0x2230A / 0x2262A，每角色 50 级 × 16 字节，
     字段 [HP+0, MP+2, ATK+4, DEF+6, SPD+8, X+10, EXP+12, flag+14]（u16be）：
       HP  ×2 +150   / MP ×2 +20  / ATK ×2 +50 / DEF ×2 +30
       SPD +20       / X  +20     / EXP ÷20（至少 1）
     值为 0 的占位段（未入队等级）原样保留。
  2) 魔法威力表 @0x21E92：idx0-39（有效 11-30）伤害法术 ×15（封顶 6000）；
     @0x21EE2 idx40-74 治疗/辅助 ×3（封顶 999）。
  3) 改动同步到 +0x100000 镜像半区（本 ROM 前后半 99.985% 相同）。

用法：
  python tools/build_v1.py <原版ROM路径> [输出路径]
  python tools/build_v1.py wkwzxzb.md

校验：原版 MD5/长度不匹配拒绝构建；构建后白名单外有任何字节变动拒绝出片；
      输出 MD5 必须为 571384465657925ebc2705deb78fb159，否则拒绝出片。
依赖：Python 3.8+（纯标准库）。仅供已合法持有原版卡带者自用学习研究。
"""
import hashlib
import sys

ORIG_MD5 = "571d26fda3a72ac07520e3d166110674"
ORIG_SIZE = 2097152
EXPECTED_MD5 = "571384465657925ebc2705deb78fb159"

GROWTH_BASES = (0x21FEA, 0x2230A, 0x2262A)
LV_COUNT = 16   # 每级 16 字节
SPELL_DMG = 0x21E92   # idx0-39 ×15
SPELL_HEAL = 0x21EE2  # idx40-74 ×3
MIRROR = 0x100000


def u16(b, off):
    return int.from_bytes(b[off:off + 2], "big")


def w16(b, off, v):
    b[off:off + 2] = (v & 0xFFFF).to_bytes(2, "big")


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def build(src):
    raw = open(src, "rb").read()
    if len(raw) != ORIG_SIZE:
        raise SystemExit(f"[!] 原版长度异常: {len(raw)} (应为 {ORIG_SIZE})")
    if hashlib.md5(raw).hexdigest() != ORIG_MD5:
        raise SystemExit("[!] 原版 MD5 不匹配，拒绝在不明 ROM 上构建")
    b = bytearray(raw)

    # 1) 三角色成长表
    for base in GROWTH_BASES:
        for lv in range(50):
            row = base + lv * LV_COUNT
            v = u16(b, row)                       # HP
            if v:
                w16(b, row, clamp(v * 2 + 150, 0, 9999))
            v = u16(b, row + 2)                   # MP
            if v:
                w16(b, row + 2, clamp(v * 2 + 20, 0, 9999))
            v = u16(b, row + 4)                   # ATK
            if v:
                w16(b, row + 4, clamp(v * 2 + 50, 0, 9999))
            v = u16(b, row + 6)                   # DEF
            if v:
                w16(b, row + 6, clamp(v * 2 + 30, 0, 9999))
            v = u16(b, row + 8)                   # SPD
            if v:
                w16(b, row + 8, clamp(v + 20, 0, 9999))
            v = u16(b, row + 10)                  # 属性X
            if v:
                w16(b, row + 10, clamp(v + 20, 0, 9999))
            v = u16(b, row + 12)                  # 升级经验 ÷20
            if v:
                w16(b, row + 12, clamp(max(1, round(v / 20)), 0, 9999))

    # 2) 魔法威力表
    for i in range(40):
        off = SPELL_DMG + i * 2
        v = u16(b, off)
        if v:
            w16(b, off, clamp(v * 15, 0, 6000))
    for i in range(35):
        off = SPELL_HEAL + i * 2
        v = u16(b, off)
        if v:
            w16(b, off, clamp(v * 3, 0, 999))

    # 3) 同步镜像半区：用前半的最终字节覆盖 +0x100000
    ranges = [(SPELL_DMG, SPELL_DMG + 40 * 2),
              (SPELL_HEAL, SPELL_HEAL + 35 * 2)]
    ranges += [(b0, b0 + 50 * LV_COUNT) for b0 in GROWTH_BASES]
    for a, z in ranges:
        b[a + MIRROR:z + MIRROR] = b[a:z]

    # 4) 白名单校验：前后半的 5 个数据区之外不许有任何字节变动
    allowed = []
    for a, z in ranges:
        allowed += [(a, z), (a + MIRROR, z + MIRROR)]

    def in_allowed(i):
        return any(a <= i < z for a, z in allowed)

    bad = [i for i in range(len(raw)) if raw[i] != b[i] and not in_allowed(i)]
    if bad:
        raise SystemExit(f"[!] 白名单外有 {len(bad)} 字节变动，首处 {bad[0]:06X}，拒绝出片")

    return bytes(b)


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    src = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else "悟空外传_简易版.bin"
    data = build(src)
    md5 = hashlib.md5(data).hexdigest()
    print(f"[+] 构建完成: {len(data)} 字节, MD5 {md5}")
    if md5 != EXPECTED_MD5:
        raise SystemExit(f"[!] MD5 与定版不符 (期望 {EXPECTED_MD5})，拒绝出片")
    open(out, "wb").write(data)
    print(f"[+] 已写出 {out} — MD5 校验通过")


if __name__ == "__main__":
    main()
