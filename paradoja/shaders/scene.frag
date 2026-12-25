#version 330
// Convencion: px.y crece hacia ABAJO de la imagen (fila 0 de glReadPixels = borde superior del video).
//
// u_scene: 1 ilusion (8 nitidas) | 3 sincronizacion (pausa exacta) | 10 tarjeta de texto
//          11 vasos (donde esta la bola) | 12 Simon (memoria musical)
//
// Zona segura Reels: todo el contenido interactivo queda entre y=260 y y=1248 px (libre de la UI inferior de Facebook).

uniform vec2  u_res;
uniform float u_time, u_speed, u_mix, u_pop, u_reveal, u_revt, u_progress, u_delta, u_actph;
uniform float u_hue, u_spin, u_loopP, u_cell;
uniform int   u_scene, u_kind, u_shape, u_motion, u_bgstyle, u_hook, u_hooksides, u_loopkind, u_hex;
uniform vec2  u_target, u_actp, u_grid, u_sv;
uniform vec4  u_rnd;
uniform vec3  u_lint, u_bg1, u_bg2, u_tuna, u_tunb, u_accent;
uniform int   u_sym, u_actshape, u_n;
uniform float u_tau, u_hl;
uniform vec2  u_q;                                 // parametros del reto: tarjeta, vasos, Simon
uniform vec4  u_pa[40];                            // vasos / Simon (40 = SWARM_MAX)
uniform vec3  u_c1, u_c2;                          // degradado vivo elegido por la semilla (style.py)
uniform vec3  u_frame;                             // px: fin franja superior, inicio franja inferior, reservado (0)
out vec4 fragColor;

const float TAU = 6.2831853;
const float PI  = 3.14159265;
const vec2  ICENTER = vec2(0.0, -0.175);           // centro visual (px.y = 771), centrado entre y=460 y y=1110
const vec3  YELLOW = vec3(1.0, 0.839, 0.039);
const vec3  NAVY = vec3(0.075, 0.060, 0.165);

// ------------------------------------------------------------------ utilidades
vec3 hsv2rgb(vec3 c) {
    vec4 K = vec4(1.0, 2.0 / 3.0, 1.0 / 3.0, 3.0);
    vec3 p = abs(fract(c.xxx + K.xyz) * 6.0 - K.www);
    return c.z * mix(K.xxx, clamp(p - K.xxx, 0.0, 1.0), c.y);
}
float hash21(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}
float edge(float s) {
    float w = fwidth(s) + 1e-4;
    return clamp(0.5 + 0.5 * s / w, 0.0, 1.0);
}
vec2 rot(vec2 p, float a) {
    float c = cos(a), s = sin(a);
    return vec2(c * p.x - s * p.y, s * p.x + c * p.y);
}
float sdBox(vec2 p, vec2 h, float r) {
    vec2 d = abs(p) - h + r;
    return length(max(d, 0.0)) + min(max(d.x, d.y), 0.0) - r;
}
float cover(float d) { return 1.0 - smoothstep(-1.0, 1.0, d); }

// ------------------------------------------------------------------ SDF de figuras y digitos
float sdNgon(vec2 p, float r, float n) {
    float an = PI / n;
    float bn = mod(atan(p.x, p.y), 2.0 * an) - an;
    p = length(p) * vec2(cos(bn), abs(sin(bn)));
    p -= r * vec2(cos(an), sin(an));
    p.y += clamp(-p.y, 0.0, r * sin(an));
    return length(p) * sign(p.x);
}
float sdStar(vec2 p, float r, float n, float m) {
    float an = PI / n, en = PI / m;
    vec2 acs = vec2(cos(an), sin(an)), ecs = vec2(cos(en), sin(en));
    float bn = mod(atan(p.x, p.y), 2.0 * an) - an;
    p = length(p) * vec2(cos(bn), abs(sin(bn)));
    p -= r * acs;
    p += ecs * clamp(-dot(p, ecs), 0.0, r * acs.y / ecs.y);
    return length(p) * sign(p.x);
}
float shapeSDi(vec2 p, float s, int idx) {
    p.y = -p.y;                                        // y de la imagen hacia abajo
    if (idx == 0) return length(p) - 0.36 * s;
    if (idx == 1) return sdNgon(p, 0.43 * s, 3.0);
    if (idx == 2) return sdNgon(p, 0.40 * s, 4.0);
    if (idx == 3) return sdNgon(p, 0.40 * s, 6.0);
    if (idx == 4) return sdStar(p, 0.42 * s, 5.0, 2.6);
    if (idx == 5) return sdNgon(p, 0.40 * s, 5.0);
    vec2 d = abs(p) - vec2(0.30 * s);
    return length(max(d, 0.0)) + min(max(d.x, d.y), 0.0) - 0.06 * s;
}
float shapeSD(vec2 p, float s) { return shapeSDi(p, s, u_shape); }

const int SEG[10] = int[10](63, 6, 91, 79, 102, 109, 125, 7, 127, 111);
float sdSeg(vec2 p, vec2 a, vec2 b) {
    vec2 pa = p - a, ba = b - a;
    return length(pa - ba * clamp(dot(pa, ba) / dot(ba, ba), 0.0, 1.0));
}
float sdDigit(vec2 p, int d) {
    int m = SEG[d];
    float r = 1e5;
    if ((m & 1) != 0)  r = min(r, sdSeg(p, vec2(-0.20, 0.45),  vec2(0.20, 0.45)));
    if ((m & 2) != 0)  r = min(r, sdSeg(p, vec2(0.25, 0.40),   vec2(0.25, 0.05)));
    if ((m & 4) != 0)  r = min(r, sdSeg(p, vec2(0.25, -0.05),  vec2(0.25, -0.40)));
    if ((m & 8) != 0)  r = min(r, sdSeg(p, vec2(-0.20, -0.45), vec2(0.20, -0.45)));
    if ((m & 16) != 0) r = min(r, sdSeg(p, vec2(-0.25, -0.05), vec2(-0.25, -0.40)));
    if ((m & 32) != 0) r = min(r, sdSeg(p, vec2(-0.25, 0.40),  vec2(-0.25, 0.05)));
    if ((m & 64) != 0) r = min(r, sdSeg(p, vec2(-0.20, 0.0),   vec2(0.20, 0.0)));
    return r - 0.085;
}
float numSD(vec2 q, int n) {
    q.y = -q.y;                                        // sdDigit usa y hacia arriba; la imagen usa y hacia abajo
    if (n >= 10) {
        int d1 = n / 10, d2 = n - 10 * d1;
        return min(sdDigit(q - vec2(-0.40, 0.0), d1), sdDigit(q - vec2(0.40, 0.0), d2));
    }
    return sdDigit(q, n);
}

// ------------------------------------------------------------------ fondo y marco limpio
vec3 background(vec2 px) {
    vec2 uv = px / u_res;
    float T = u_time * u_speed * 0.12;
    float v;
    if (u_bgstyle == 0) {
        v = sin(uv.x * 3.0 + T + u_rnd.x * 6.0) + sin(uv.y * 4.0 - T * 1.3 + u_rnd.y * 6.0)
          + sin((uv.x + uv.y) * 5.0 + T * 0.7);
        v = v / 3.0 * 0.5 + 0.5;
    } else if (u_bgstyle == 1) {
        float r = length((uv - 0.5) * vec2(1.0, 1.78));
        v = 0.5 + 0.5 * sin(r * (6.0 + u_rnd.x * 8.0) - T * 8.0);
    } else if (u_bgstyle == 2) {
        v = 0.5 + 0.5 * sin((uv.x + uv.y) * (10.0 + u_rnd.y * 16.0) - T * 10.0);
    } else {
        vec2 q = uv * vec2(12.0, 21.0) + vec2(T * 3.0, -T * 2.0);
        v = 0.5 + 0.5 * sin(q.x) * sin(q.y);
    }
    return mix(u_bg1, u_bg2, v * 0.85);
}

vec3 vivid(vec2 px) {
    vec3 col = mix(u_c1, u_c2, clamp(dot(px / u_res.x, vec2(0.42, 0.91)) / 2.04, 0.0, 1.0));
    vec2 v = px - vec2(0.5 * u_res.x, 795.0);
    float a = atan(v.y, v.x) - TAU / 10.0 * u_time / max(u_loopP, 1.0);
    col = mix(col, vec3(1.0), 0.09 * edge(sin(a * 10.0)));
    return col * (1.0 - 0.22 * smoothstep(0.55, 1.15, length(v) / u_res.x));
}

// Marco superior e inferior limpio (sin flechas de cebo ni banner tapado por la interfaz de Reels).
vec3 chrome(vec3 col, vec2 px) {
    vec3 viv = vivid(px);
    if (u_frame.x > 0.0) {
        col = mix(col, viv, max(cover(px.y - u_frame.x), cover(u_frame.y - px.y)));
        col = mix(col, YELLOW, cover(min(abs(px.y - u_frame.x), abs(px.y - u_frame.y)) - 4.0));
    }
    vec2 b = px - vec2(0.5 * u_res.x, 200.0);
    col *= 1.0 - 0.28 * (1.0 - smoothstep(-4.0, 12.0, sdBox(b - vec2(4.0, 8.0), vec2(235.0, 34.0), 34.0)));
    col = mix(col, NAVY, 0.92 * cover(sdBox(b, vec2(235.0, 34.0), 34.0)));
    return col;
}

vec3 hookScene(vec2 px) {
    vec2 p = (px - 0.5 * u_res) / (0.5 * u_res.y);
    float T = u_time * u_speed;
    float r = length(p) + 1e-4;
    float c;
    if (u_hook == 0) {
        float a = atan(p.y, p.x), lr = log(r);
        float arms = floor(4.0 + u_rnd.x * 6.0);
        float k  = lr * 2.2 - T * 0.45;
        float tw = a * arms + lr * (2.0 + u_rnd.z * 3.0) - T * (u_rnd.y - 0.5) * 1.6;
        c = abs(edge(sin(k * TAU)) - edge(sin(tw)));
    } else if (u_hook == 1) {
        float n = float(u_hooksides), an = PI / n;
        vec2 q = rot(p, log(r) * (u_rnd.y - 0.5) * 3.0 + T * 0.25 * (u_rnd.z - 0.5));
        float bn = mod(atan(q.x, q.y), 2.0 * an) - an;
        float gauge = length(q) * cos(bn) + 1e-4;
        float k = log(gauge) * 2.4 - T * 0.5;
        c = abs(edge(sin(k * TAU)) - edge(sin(atan(q.x, q.y) * n)));
    } else {
        float n = float(u_hooksides), an = PI / n;
        float a = abs(mod(atan(p.y, p.x), 2.0 * an) - an);
        vec2 q = r * vec2(cos(a), sin(a)) + 0.35 * vec2(sin(T * 0.7), cos(T * 0.5));
        float v = sin(q.x * 9.0 + T) + sin(q.y * 11.0 - T * 1.2) + sin(length(q) * 14.0 - T * 2.0);
        c = edge(sin(v * 2.0));
    }
    vec3 col = mix(vivid(px), vec3(1.0), 0.07 * c);
    return col + vec3(1.0, 0.9, 0.5) * 0.10 * exp(-r * 3.0) * (0.85 + 0.15 * sin(T * 3.0));
}

vec3 timerBar(vec3 col, vec2 px) {
    col = chrome(col, px);
    vec2 bc = vec2(0.5 * u_res.x, 270.0);
    vec2 dq = abs(px - bc) - vec2(450.0, 10.0) + 10.0;
    float sd = length(max(dq, 0.0)) + min(max(dq.x, dq.y), 0.0) - 10.0;
    float track = 1.0 - smoothstep(-1.0, 1.0, sd);
    float fx = (px.x - (bc.x - 450.0)) / 900.0;
    col = mix(col, vec3(0.0), track * 0.45 * u_pop);
    return mix(col, mix(vec3(1.0, 0.25, 0.15), YELLOW, u_progress), track * step(fx, u_progress) * u_pop);
}

// ------------------------------------------------------------------ MODO 1: ilusiones opticas (8 nitidas para movil)
vec3 illCafe(vec2 p) {
    float h = 0.09 * (0.85 + 0.4 * u_actp.x);
    float row = floor(p.y / h);
    float odd = mod(row, 2.0);
    float shiftf = 0.5 * (0.9 + 0.2 * u_actp.y);
    float x = p.x + odd * h * shiftf + (odd * 2.0 - 1.0) * 0.03 * u_actph;
    float ck = edge(sin(x / h * PI));
    vec3 col = mix(u_tunb, u_tuna, ck);
    float fy = fract(p.y / h);
    float m = min(fy, 1.0 - fy) * h;
    float wl = 0.0028 * (1.0 + 2.0 * u_reveal);
    float line = 1.0 - smoothstep(wl - 0.0006, wl + 0.0006, m);
    return mix(col, mix(mix(u_tunb, u_tuna, 0.5), u_accent, u_reveal), line);
}

vec3 illEbbinghaus(vec2 p, vec3 bg) {
    float flip = u_actp.x > 0.5 ? 1.0 : -1.0;
    vec3 col = bg;
    vec3 surround = mix(u_tuna, u_tunb, 0.55);
    float ph = u_actph * 0.4;
    for (int s = 0; s < 2; s++) {
        float side = (s == 0) ? -1.0 : 1.0;
        vec2 c = vec2(0.255 * side, ICENTER.y);
        bool big = (side * flip) < 0.0;
        float n = big ? 6.0 : 9.0;
        float dist = big ? 0.17 : 0.105;
        float rad = big ? 0.072 : 0.024;
        vec2 v = p - c;
        float an = TAU / n;
        float aa = mod(atan(v.y, v.x) - ph * side + an * 0.5, an) - an * 0.5;
        vec2 q = length(v) * vec2(cos(aa), sin(aa)) - vec2(dist, 0.0);
        float d = shapeSD(q, rad / 0.36);
        col = mix(col, surround, 1.0 - smoothstep(-0.0015, 0.0015, d));
        float dc = length(v) - 0.05;
        col = mix(col, u_accent, 1.0 - smoothstep(-0.0015, 0.0015, dc));
        float ring = exp(-pow((length(v) - 0.064) / 0.003, 2.0));
        col = mix(col, vec3(1.0), ring * u_reveal);
    }
    return col;
}

vec3 illScintillating(vec2 p) {
    float s = 0.15 * (0.8 + 0.5 * u_actp.x);
    vec2 q = rot(p, u_actph * 0.06 * (u_actp.y > 0.5 ? 1.0 : -1.0));
    vec2 f = abs(fract(q / s + 0.5) - 0.5) * s;
    vec3 base = u_tunb * 0.5;
    float line = 1.0 - smoothstep(0.011, 0.013, min(f.x, f.y));
    float spot = 1.0 - smoothstep(0.022 * (1.0 + 0.4 * u_reveal), 0.025 * (1.0 + 0.4 * u_reveal), length(f));
    vec3 col = mix(base, mix(base, u_tuna, 0.35 * (1.0 - 0.6 * u_reveal)), line);
    return mix(col, mix(u_tuna, u_accent, u_reveal), spot);
}

vec3 illSpiral(vec2 p) {
    vec2 v = p - ICENTER;
    float r = length(v) + 1e-4;
    float arms = floor(2.0 + u_actp.x * 4.0);
    float dir = u_actp.y > 0.5 ? 1.0 : -1.0;
    float ph = atan(v.y, v.x) * arms + log(r) * (3.0 + u_actp.y * 3.0) * dir - u_actph * 2.6;
    vec3 col = mix(u_tunb, u_tuna, edge(sin(ph)));
    return mix(col, u_accent, 1.0 - smoothstep(0.012, 0.015, r));
}

vec3 illHermann(vec2 p) {
    float s = 0.115 + 0.03 * u_actp.x, w = 0.030;
    vec2 g = (p - ICENTER + vec2(0.0, u_actph * 0.012)) / s;
    vec2 f = abs(fract(g + 0.5) - 0.5);
    float wl = w / s;
    float lane = 1.0 - smoothstep(wl - 0.02, wl + 0.02, min(f.x, f.y));
    vec3 col = mix(u_tunb * 0.35, u_tuna, lane);
    float cross = 1.0 - smoothstep(wl * 0.55, wl * 0.75, length(f));
    col = mix(col, u_accent, cross * u_reveal);
    return col;
}

float mlLine(vec2 p, float y, float L, float fin) {
    float d = sdSeg(p, vec2(-L, y), vec2(L, y));
    float fx = 0.09 * cos(0.55), fy = 0.09 * sin(0.55);
    for (int i = 0; i < 2; i++) {
        float sx = (i == 0) ? -1.0 : 1.0;
        vec2 e = vec2(sx * L, y);
        float dx = (fin > 0.0) ? -sx * fx : sx * fx;
        d = min(d, sdSeg(p, e, e + vec2(dx, fy)));
        d = min(d, sdSeg(p, e, e + vec2(dx, -fy)));
    }
    return d - 0.007;
}
vec3 illMullerLyer(vec2 p) {
    float L = 0.26;
    float swap = (u_actp.x < 0.5) ? 1.0 : -1.0;
    float y1 = ICENTER.y - 0.12, y2 = ICENTER.y + 0.12;
    float d1 = mlLine(p, y1, L, swap), d2 = mlLine(p, y2, L, -swap);
    vec3 col = u_tunb;
    col = mix(col, u_tuna, 1.0 - smoothstep(-0.001, 0.002, min(d1, d2)));
    float guide = exp(-pow((abs(abs(p.x) - L)) / 0.003, 2.0)) * step(abs(p.y - ICENTER.y), 0.22);
    return mix(col, u_accent, guide * u_reveal);
}

vec3 illKanizsa(vec2 p) {
    vec2 v = p - ICENTER;
    float rot0 = u_actph * 0.12 * ((u_actp.y > 0.5) ? 1.0 : -1.0);
    vec3 col = u_tuna;
    float a = (1.0 - u_reveal) * 0.52;
    for (int i = 0; i < 3; i++) {
        float th = rot0 + 1.5708 + float(i) * 2.0944;
        vec2 c = 0.19 * vec2(cos(th), sin(th));
        vec2 q = v - c;
        float dirA = atan(-c.y, -c.x);
        float dq = atan(q.y, q.x) - dirA;
        float ang = abs(atan(sin(dq), cos(dq)));
        float m = (1.0 - smoothstep(-0.002, 0.002, length(q) - 0.072)) * (1.0 - step(ang, a));
        col = mix(col, u_tunb, m);
    }
    return col;
}

vec3 illZollner(vec2 p) {
    vec2 q = rot(p - ICENTER, 0.6);
    float s = 0.17;
    float row = floor(q.y / s + 0.5);
    float ly = q.y - row * s;
    vec3 col = u_tunb;
    float line = 1.0 - smoothstep(0.005, 0.008, abs(ly));
    float dx = (fract(q.x / 0.07 + 0.25 * mod(row, 2.0)) - 0.5) * 0.07;
    vec2 lr = rot(vec2(dx, ly), (mod(row, 2.0) < 0.5) ? 0.75 : -0.75);
    float hatch = (1.0 - smoothstep(0.004, 0.007, abs(lr.y))) * (1.0 - smoothstep(0.036, 0.040, abs(lr.x)));
    col = mix(col, u_tuna, max(line, hatch));
    float guide = exp(-pow(abs(ly) / 0.0035, 2.0));
    return mix(col, u_accent, guide * u_reveal);
}

vec3 illusionScene(vec2 px) {
    vec2 p = (px - 0.5 * u_res) / u_res.x;
    vec3 bg = background(px);
    vec3 c;
    if (u_kind == 0)      c = illCafe(p);
    else if (u_kind == 1) c = illEbbinghaus(p, bg);
    else if (u_kind == 2) c = illScintillating(p);
    else if (u_kind == 3) c = illSpiral(p);
    else if (u_kind == 4) c = illHermann(p);
    else if (u_kind == 5) c = illMullerLyer(p);
    else if (u_kind == 6) c = illKanizsa(p);
    else                  c = illZollner(p);
    return timerBar(mix(bg, c, u_pop), px);
}

// ------------------------------------------------------------------ MODO 3: sincronizacion (pause game)
vec3 syncScene(vec2 px) {
    vec2 p = (px - 0.5 * u_res) / u_res.x;
    vec3 col = background(px);
    float spd = 1.0 + (1.0 - u_delta);
    float a1 = (9.0 + 4.0 * u_actp.x) * spd;
    float a2 = a1 * 1.618 + 2.0;
    float a3 = (13.0 + 6.0 * u_actp.y) * spd;
    float a4 = a1 * 0.73;
    float s0 = 0.19 / 0.36;
    vec3 figc = hsv2rgb(vec3(u_hue, u_sv.x, 1.0));

    float dS = shapeSD(p - ICENTER, s0);
    col = mix(col, vec3(0.0), 0.6 * (1.0 - smoothstep(-0.002, 0.002, dS)) * u_pop);
    col = mix(col, vec3(1.0), exp(-pow(dS / 0.004, 2.0)) * 0.9 * u_pop);

    float err = 0.0;
    for (int k = 4; k >= 0; k--) {
        float tk = u_tau - float(k) * 0.011;
        vec2 off = vec2(0.28 * sin(a1 * tk), 0.22 * sin(a2 * tk));
        float ang = a3 * tk;
        float sc = (u_actp.x > 0.5) ? 1.0 + 0.65 * abs(sin(a4 * tk)) : 1.0;
        float d = shapeSD(rot(p - ICENTER - off, ang), s0 * sc * 0.96);
        float m = (1.0 - smoothstep(-0.0015, 0.0015, d)) * u_pop;
        float alpha = (k == 0) ? 1.0 : 0.16 * (1.0 - float(k) / 5.0);
        col = mix(col, figc, m * alpha);
        if (k == 0) err = length(off) + abs(ang) * 0.05 + abs(sc - 1.0) * 0.1;
    }
    float hit = 1.0 - smoothstep(0.004, 0.012, err);
    col = mix(col, u_accent, hit * 0.55 * (1.0 - smoothstep(-0.002, 0.002, dS)) * u_pop);
    col += u_accent * hit * exp(-pow(dS / 0.02, 2.0)) * 0.8;
    col += u_accent * u_reveal * exp(-pow(dS / 0.006, 2.0)) * 0.5;
    return timerBar(col, px);
}

// ------------------------------------------------------------------ MODO 10: retos de tarjeta (texto ASS)
// u_kind: 0 acertijo (?) | 1 stroop (puntos) | 2 calculo (+-x) | 3 secuencia (digitos) | 4 palabras/trivia/intruso/mitos/wordodd
float qmarkSD(vec2 q) {
    q.y = -q.y;
    float d = sdSeg(q, vec2(-0.17, 0.10), vec2(-0.12, 0.21));
    d = min(d, sdSeg(q, vec2(-0.12, 0.21), vec2(0.0, 0.27)));
    d = min(d, sdSeg(q, vec2(0.0, 0.27), vec2(0.12, 0.21)));
    d = min(d, sdSeg(q, vec2(0.12, 0.21), vec2(0.17, 0.10)));
    d = min(d, sdSeg(q, vec2(0.17, 0.10), vec2(0.12, 0.0)));
    d = min(d, sdSeg(q, vec2(0.12, 0.0), vec2(0.0, -0.07)));
    d = min(d, sdSeg(q, vec2(0.0, -0.07), vec2(0.0, -0.15)));
    return min(d - 0.045, length(q - vec2(0.0, -0.27)) - 0.055);
}
float opSD(vec2 q, int k) {
    if (k == 0) return min(sdSeg(q, vec2(-0.16, 0.0), vec2(0.16, 0.0)), sdSeg(q, vec2(0.0, -0.16), vec2(0.0, 0.16))) - 0.045;
    if (k == 1) return sdSeg(q, vec2(-0.17, 0.0), vec2(0.17, 0.0)) - 0.045;
    return min(sdSeg(q, vec2(-0.12, -0.12), vec2(0.12, 0.12)), sdSeg(q, vec2(-0.12, 0.12), vec2(0.12, -0.12))) - 0.045;
}
vec3 thinkFace(vec3 col, vec2 px, vec2 c, float R, float a) {
    vec2 q = (px - c) / R;
    float aa = 1.5 / R, d = length(q) - 1.0;
#define FILL(sd, rgb) f = mix(f, rgb, 1.0 - smoothstep(-aa, aa, sd))
    const vec3 BROWN = vec3(0.478, 0.275, 0.0), DARK = vec3(0.157, 0.078, 0.039);
    vec3 f = col * (1.0 - 0.35 * (1.0 - smoothstep(-aa, 6.0 * aa, length(q - vec2(0.05, 0.12)) - 1.0)));
    FILL(d, vec3(1.0, 0.804, 0.157));
    FILL(abs(d + 0.035) - 0.035, BROWN);
    FILL((length((q - vec2(-0.27, -0.65)) / vec2(0.25, 0.14)) - 1.0) * 0.14, vec3(1.0, 0.925, 0.47));
    for (int i = 0; i < 2; i++) {
        float sx = (i == 0) ? -1.0 : 1.0;
        vec2 e = q - vec2(sx * 0.36, -0.06);
        float de = (length(e / vec2(0.17, 0.21)) - 1.0) * 0.17;
        FILL(de, vec3(1.0));
        FILL(abs(de) - 0.025, BROWN);
        FILL(length(e - vec2(sx * 0.04, -0.09)) - 0.07, DARK);
    }
    FILL(sdSeg(q, vec2(-0.56, -0.36), vec2(-0.18, -0.40)) - 0.045, BROWN);
    FILL(sdSeg(q, vec2(0.16, -0.58), vec2(0.56, -0.42)) - 0.045, BROWN);
    FILL(sdSeg(q, vec2(-0.30, 0.46), vec2(0.30, 0.36)) - 0.055, BROWN);
#undef FILL
    return mix(col, f, a);
}

vec3 textScene(vec2 px) {
    vec2 p = (px - 0.5 * u_res) / u_res.x;
    vec3 col = vivid(px);
    float T = u_time * u_speed;
    vec2 cc = vec2(0.0, u_q.y);
    for (int i = 0; i < 18; i++) {
        float fi = float(i);
        float h1 = hash21(vec2(fi, 1.7)), h2 = hash21(vec2(fi, 9.1)), h3 = hash21(vec2(fi, 4.3));
        float sz = 0.05 + 0.08 * h3;
        float y = 0.95 - fract(h1 + T * (0.03 + 0.05 * h2)) * 1.9;
        vec2 q = rot((p - vec2((h2 - 0.5) * 1.0 + 0.03 * sin(T * 0.8 + fi), y)) / sz, (h1 - 0.5) * 0.9 + T * (h3 - 0.5) * 0.4);
        float d;
        vec3 c = vec3(1.0);
        if (u_kind == 0)      d = qmarkSD(q * 1.6) / 1.6;
        else if (u_kind == 1) { d = length(q) - 0.30; c = hsv2rgb(vec3(h1, 0.6, 1.0)); }
        else if (u_kind == 2) d = opSD(q * 1.6, int(h3 * 2.99)) / 1.6;
        else if (u_kind == 3) d = numSD(q * 1.3, int(h2 * 9.99)) / 1.3;
        else                  d = sdStar(q, 0.34, 4.0, 2.2);
        d *= sz;
        col = mix(col, c, (1.0 - smoothstep(-0.002, 0.002, d)) * (0.12 + 0.12 * h3));
    }
    float grow = 0.94 + 0.06 * u_pop;
    vec2 hs = vec2(0.465, u_q.x) * grow;
    float dc = sdBox(p - cc, hs, 0.045);
    col *= 1.0 - 0.40 * (1.0 - smoothstep(-0.01, 0.03, sdBox(p - cc - vec2(0.0, 0.018), hs, 0.045))) * u_pop;
    col = mix(col, NAVY, (1.0 - smoothstep(-0.001, 0.001, dc)) * 0.96 * u_pop);
    vec3 bcol = mix(YELLOW, vec3(1.0), (0.35 + 0.25 * sin(T * 6.0)) * u_reveal);
    col = mix(col, bcol, (1.0 - smoothstep(-0.001, 0.001, abs(dc + 0.004) - 0.004)) * u_pop);
    float rp = fract(u_revt * 0.9);
    col += YELLOW * exp(-pow((dc - rp * 0.30) / 0.012, 2.0)) * (1.0 - rp) * u_reveal * 0.6 * step(0.0, dc);
    // Carita pensativa solo en acertijos (u_kind == 0), dejando espacio limpio para palabras/opciones/tablas
    if (u_kind == 0) {
        vec2 fc = vec2(0.5 * u_res.x, 0.5 * u_res.y + (u_q.y - u_q.x) * u_res.x + 82.0 + 4.0 * sin(u_time * 2.2));
        col = thinkFace(col, px, fc, 58.0, u_pop * (1.0 - u_reveal));
    }
    return timerBar(col, px);
}

// ------------------------------------------------------------------ MODO 11: vasos (donde esta la bola)
float cupSD(vec2 q) {
    float hw = mix(0.048, 0.074, clamp((q.y + 0.085) / 0.17, 0.0, 1.0));
    vec2 d = vec2(abs(q.x) - hw + 0.008, abs(q.y) - 0.085 + 0.008);
    return length(max(d, 0.0)) + min(max(d.x, d.y), 0.0) - 0.008;
}
float cupSlotX(float k, float nc) { return (k - 0.5 * (nc - 1.0)) * (nc > 3.5 ? 0.25 : 0.30); }

vec3 cupsScene(vec2 px) {
    vec2 p = (px - 0.5 * u_res) / u_res.x;
    vec3 col = background(px);
    float nc = u_q.x, t = u_actph, CY = -0.14;
    const float KS = 1.24;
    int ball = int(u_q.y + 0.5);
    float finalSlot = 0.0;
    vec2 bpos = vec2(0.0);
    for (int c = 0; c < 5; c++) {
        if (float(c) >= nc) break;
        float sl = float(c);
        float x = cupSlotX(sl, nc), dy = 0.0;
        for (int i = 0; i < 40; i++) {
            if (i >= u_n) break;
            vec4 sw = u_pa[i];
            if (t < sw.x) break;
            float s = clamp((t - sw.x) / sw.y, 0.0, 1.0);
            bool isA = abs(sl - sw.z) < 0.1, isB = abs(sl - sw.w) < 0.1;
            if (!isA && !isB) continue;
            float to = isA ? sw.w : sw.z;
            if (s < 1.0) {
                float e = s * s * (3.0 - 2.0 * s);
                x = mix(cupSlotX(sl, nc), cupSlotX(to, nc), e);
                dy = (isA ? 1.0 : -1.0) * 0.048 * sin(PI * s);
                break;
            }
            sl = to;
            x = cupSlotX(sl, nc);
        }
        bool isBall = (c == ball);
        float lift = isBall ? max(1.0 - smoothstep(1.1, 1.6, t), u_reveal) : 0.0;
        if (isBall) { finalSlot = sl; bpos = vec2(x, CY); }
        vec2 sq = p - vec2(x, CY + 0.112 + dy * 0.4);
        col *= 1.0 - 0.40 * u_pop * exp(-(sq.x * sq.x / 0.0034 + sq.y * sq.y / 0.00018));
        if (isBall) {
            float db = length(p - vec2(x, CY + 0.066 + dy)) - 0.036 * u_pop;
            vec3 bc = mix(vec3(1.0, 0.95, 0.4), u_accent, 0.5);
            col += bc * 0.30 * exp(-max(db, 0.0) * 28.0) * lift;
            col = mix(col, bc, 1.0 - smoothstep(-0.0015, 0.0015, db));
        }
        vec2 q = p - vec2(x, CY + dy - 0.135 * lift);
        float d = cupSD(q / (KS * max(u_pop, 0.05))) * KS * u_pop;
        float m = 1.0 - smoothstep(-0.0015, 0.0015, d);
        vec3 base = hsv2rgb(vec3(u_hue, max(0.75, u_sv.x), 0.90));
        vec3 cc = base * (0.76 + 0.34 * (0.5 - q.y / (0.17 * KS)));
        cc += 0.25 * smoothstep(0.050, 0.076, q.y);
        cc += 0.24 * exp(-pow((q.x + 0.028) / 0.013, 2.0)) * step(q.y, 0.06);
        float dim = isBall ? 1.0 : mix(1.0, 0.40, u_reveal);
        col = mix(col, cc * dim, m);
    }
    col += u_accent * exp(-pow((length(p - bpos - vec2(0.0, 0.03)) - 0.145) / 0.004, 2.0)) * u_reveal;
    float show = max(smoothstep(u_actp.x, u_actp.x + 0.3, t), u_reveal);
    for (int k = 0; k < 5; k++) {
        if (float(k) >= nc) break;
        vec2 nq = p - vec2(cupSlotX(float(k), nc), -0.375);
        float dn = numSD(nq / 0.062, k + 1) * 0.062;
        float isFinal = (abs(float(k) - finalSlot) < 0.1) ? u_reveal : 0.0;
        vec3 nc3 = mix(vec3(1.0), u_accent, isFinal);
        col = mix(col, vec3(0.0), (1.0 - smoothstep(-0.002, 0.012, dn)) * 0.55 * show);
        col = mix(col, nc3, (1.0 - smoothstep(-0.0015, 0.0015, dn)) * show);
    }
    return timerBar(col, px);
}

// ------------------------------------------------------------------ MODO 12: Simon musical
vec3 simonScene(vec2 px) {
    vec2 p = (px - 0.5 * u_res) / u_res.x;
    vec3 col = background(px);
    bool mono = u_sv.x < 0.01;
    int lit = -1, stepNo = 0;
    float amt = 0.0;
    float ft = (u_reveal < 0.01) ? (u_actph - u_q.y) / u_q.x : (u_revt - 0.25) / 0.42;
    if (ft >= 0.0 && ft < float(u_n)) {
        float fr = fract(ft);
        lit = int(u_pa[int(ft)].x + 0.5);
        amt = smoothstep(0.0, 0.06, fr) * (1.0 - smoothstep(0.62, 0.74, fr));
        if (u_reveal > 0.01) stepNo = int(ft) + 1;
    }
    int asked = int(u_pa[int(u_actp.x + 0.5) - 1].x + 0.5);
    for (int i = 0; i < 4; i++) {
        vec2 c = vec2((float(i % 2) - 0.5) * 0.27, -0.175 + (float(i / 2) - 0.5) * 0.27);
        vec2 q = p - c;
        float sz = 0.115 * u_pop;
        vec2 dd = abs(q) - vec2(sz - 0.022);
        float d = length(max(dd, 0.0)) + min(max(dd.x, dd.y), 0.0) - 0.022;
        float m = 1.0 - smoothstep(-0.0015, 0.0015, d);
        float a = (lit == i) ? amt : 0.0;
        vec3 base = mono ? vec3(0.62) : hsv2rgb(vec3(fract(u_hue + 0.25 * float(i)), 0.88, 1.0));
        vec3 pc = base * (0.30 + 0.90 * a);
        col += base * a * 0.45 * exp(-max(d, 0.0) * 20.0);
        col = mix(col, pc, m);
        int shown = (lit == i && stepNo > 0) ? stepNo : i + 1;
        float dn = numSD(q / 0.062, shown) * 0.062;
        col = mix(col, vec3(1.0), (1.0 - smoothstep(-0.0015, 0.0015, dn)) * (0.58 + 0.42 * a) * u_pop);
        float ring = exp(-pow((d - 0.012) / 0.005, 2.0)) * ((asked == i) ? u_reveal : 0.0);
        col = mix(col, u_accent, ring);
    }
    return timerBar(col, px);
}

vec3 mainScene(vec2 px) {
    if (u_scene == 1)  return illusionScene(px);
    if (u_scene == 3)  return syncScene(px);
    if (u_scene == 10) return textScene(px);
    if (u_scene == 11) return cupsScene(px);
    if (u_scene == 12) return simonScene(px);
    return textScene(px);
}

void main() {
    vec2 px = gl_FragCoord.xy;
    vec3 col;
    if (u_mix < 0.001)      col = hookScene(px);
    else if (u_mix > 0.999) col = mainScene(px);
    else                    col = mix(hookScene(px), mainScene(px), u_mix);
    col += (hash21(px + fract(u_time) * 97.0) - 0.5) / 255.0;
    fragColor = vec4(col, 1.0);
}
