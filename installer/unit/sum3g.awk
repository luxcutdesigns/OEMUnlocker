# OEMUnlocker - (c) Realslow.7 - 7.wolslaeR
# Checks the SUM line of oemunlocker/plan3g.txt (3G+ card3g/1) (PLAN_OPS.md section 1).
# Usage: awk -f sha256.awk plan.txt        -> "OK <hex>" or "BAD <hex>" (exit 0 / 1)
#        awk -v text=STRING -f sha256.awk  -> sha256 hex of STRING (tests only)
# Plain awk arithmetic only (no and/or/xor/shift builtins, no length(array),
# no gensub, no printf %x): numbers are exact doubles below 2^53, bitwise XOR
# comes from a 256x256 table, AND from (a + b - xor) / 2.

function bxor(x, y,   r, a, b) {
    a = x % 256; b = y % 256; r = XT[a * 256 + b]; x = (x - a) / 256; y = (y - b) / 256
    a = x % 256; b = y % 256; r += XT[a * 256 + b] * 256; x = (x - a) / 256; y = (y - b) / 256
    a = x % 256; b = y % 256; r += XT[a * 256 + b] * 65536; x = (x - a) / 256; y = (y - b) / 256
    return r + XT[x * 256 + y] * 16777216
}
function band(x, y) { return (x + y - bxor(x, y)) / 2 }
function rotr(x, n,   p, lo) { p = P2[n]; lo = x % p; return (x - lo) / p + lo * P2[32 - n] }
function shr(x, n,   p) { p = P2[n]; return (x - x % p) / p }
function hex8(x,   s, i, d) {
    s = ""
    for (i = 0; i < 8; i++) { d = x % 16; s = substr(HX, d + 1, 1) s; x = (x - d) / 16 }
    return s
}

function sha256(msg,   n, i, L, B, t, w, W, a, b, c, d, e, f, g, h, s0, s1, t1, t2, ch, mj, H, j, out) {
    n = length(msg); L = 0
    for (i = 1; i <= n; i++) {
        c = substr(msg, i, 1)
        if (!(c in ORD)) return "BADCHAR"
        B[L++] = ORD[c]
    }
    t = n * 8
    B[L++] = 128
    while (L % 64 != 56) B[L++] = 0
    for (i = 7; i >= 0; i--) { B[L + i] = t % 256; t = (t - t % 256) / 256 }
    L += 8
    H[0] = 1779033703; H[1] = 3144134277; H[2] = 1013904242; H[3] = 2773480762
    H[4] = 1359893119; H[5] = 2600822924; H[6] = 528734635;  H[7] = 1541459225
    for (j = 0; j < L; j += 64) {
        for (i = 0; i < 16; i++)
            W[i] = ((B[j + 4 * i] * 256 + B[j + 4 * i + 1]) * 256 + B[j + 4 * i + 2]) * 256 + B[j + 4 * i + 3]
        for (i = 16; i < 64; i++) {
            w = W[i - 15]; s0 = bxor(bxor(rotr(w, 7), rotr(w, 18)), shr(w, 3))
            w = W[i - 2];  s1 = bxor(bxor(rotr(w, 17), rotr(w, 19)), shr(w, 10))
            W[i] = (W[i - 16] + s0 + W[i - 7] + s1) % 4294967296
        }
        a = H[0]; b = H[1]; c = H[2]; d = H[3]; e = H[4]; f = H[5]; g = H[6]; h = H[7]
        for (i = 0; i < 64; i++) {
            s1 = bxor(bxor(rotr(e, 6), rotr(e, 11)), rotr(e, 25))
            ch = band(e, f) + band(4294967295 - e, g)
            t1 = (h + s1 + ch + K[i] + W[i]) % 4294967296
            s0 = bxor(bxor(rotr(a, 2), rotr(a, 13)), rotr(a, 22))
            mj = band(a, b) + band(c, bxor(a, b))
            t2 = (s0 + mj) % 4294967296
            h = g; g = f; f = e; e = (d + t1) % 4294967296
            d = c; c = b; b = a; a = (t1 + t2) % 4294967296
        }
        H[0] = (H[0] + a) % 4294967296; H[1] = (H[1] + b) % 4294967296
        H[2] = (H[2] + c) % 4294967296; H[3] = (H[3] + d) % 4294967296
        H[4] = (H[4] + e) % 4294967296; H[5] = (H[5] + f) % 4294967296
        H[6] = (H[6] + g) % 4294967296; H[7] = (H[7] + h) % 4294967296
    }
    out = ""
    for (i = 0; i < 8; i++) out = out hex8(H[i])
    return out
}

BEGIN {
    HX = "0123456789abcdef"
    P2[0] = 1
    for (i = 1; i <= 32; i++) P2[i] = P2[i - 1] * 2
    # 4-bit xor by bits, then the 8-bit table from it
    for (a = 0; a < 16; a++) for (b = 0; b < 16; b++) {
        r = 0; x = a; y = b
        for (k = 0; k < 4; k++) {
            if (x % 2 != y % 2) r += P2[k]
            x = (x - x % 2) / 2; y = (y - y % 2) / 2
        }
        X4[a * 16 + b] = r
    }
    for (a = 0; a < 256; a++) {
        ah = (a - a % 16) / 16; al = a % 16
        for (b = 0; b < 256; b++) XT[a * 256 + b] = X4[ah * 16 + (b - b % 16) / 16] * 16 + X4[al * 16 + b % 16]
    }
    # printable ASCII -> byte value
    PR = " !\"#$%&'()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_`abcdefghijklmnopqrstuvwxyz{|}~"
    for (i = 1; i <= 95; i++) ORD[substr(PR, i, 1)] = i + 31
    split("1116352408 1899447441 3049323471 3921009573 961987163 1508970993 2453635748 2870763221 " \
          "3624381080 310598401 607225278 1426881987 1925078388 2162078206 2614888103 3248222580 " \
          "3835390401 4022224774 264347078 604807628 770255983 1249150122 1555081692 1996064986 " \
          "2554220882 2821834349 2952996808 3210313671 3336571891 3584528711 113926993 338241895 " \
          "666307205 773529912 1294757372 1396182291 1695183700 1986661051 2177026350 2456956037 " \
          "2730485921 2820302411 3259730800 3345764771 3516065817 3600352804 4094571909 275423344 " \
          "430227734 506948616 659060556 883997877 958139571 1322822218 1537002063 1747873779 " \
          "1955562222 2024104815 2227730452 2361852424 2428436474 2756734187 3204031479 3329325298", KS, " ")
    for (i = 0; i < 64; i++) K[i] = KS[i + 1]
    if (text != "") { print sha256(text); exit 0 }
    FS = "\t"; nl = 0; sum = ""; extra = 0
}

{
    if (sum != "") { extra = 1; next }
    if ($1 == "SUM") { sum = $2; next }
    row = ""
    for (i = 1; i <= NF; i++) row = row (i > 1 ? "," : "") "\"" $i "\""
    body = body (nl > 0 ? "," : "") "[" row "]"
    nl++
}

END {
    if (text != "") exit 0
    got = sha256("7.wolslaeR{\"lines\":[" body "],\"schema\":\"oemu.card3g/1\"}")
    if (sum == got) {
        if (extra == 0) { print "OK " got; exit 0 }
    }
    print "BAD " got
    exit 1
}
