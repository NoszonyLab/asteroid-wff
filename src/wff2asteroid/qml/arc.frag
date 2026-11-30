// SPDX-FileCopyrightText: 2026 Jakub Mendyka
// SPDX-License-Identifier: BSD-3-Clause
// Compiled twice by tools/shaders.sh, with and without GRADIENT.
#version 440
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
// Few and whole vectors: every member of it is a uniform of its own in GLSL ES 1.00
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float pixel;        // how large one is in the units of the item; no derivatives for that
    vec4 ring;          // radius, half width, start, sweep (radians, clockwise from the top)
    vec4 pattern;       // cap (0 butt, 1 round, 2 square), dash on, dash off (0 for none), dash phase
    vec4 place;         // size, center
#ifdef GRADIENT
    vec4 turn;          // number of stops, start, sweep
    vec4 c0, c1, c2, c3, c4, c5, c6, c7;
    vec4 at0, at1;
#else
    vec4 color;
#endif
};

const float PI = 3.14159265;

#ifdef GRADIENT
float between(float from, float to, float u) {
    return clamp((u - from) / max(to - from, 0.00001), 0.0, 1.0);
}

vec4 paint(float angle) {
    float u = clamp(mod(angle - turn.y, 2.0 * PI) / turn.z, 0.0, 1.0);
    vec4 c = mix(c0, c1, between(at0.x, at0.y, u));
    if (turn.x > 2.5) c = mix(c, c2, between(at0.y, at0.z, u));
    if (turn.x > 3.5) c = mix(c, c3, between(at0.z, at0.w, u));
    if (turn.x > 4.5) c = mix(c, c4, between(at0.w, at1.x, u));
    if (turn.x > 5.5) c = mix(c, c5, between(at1.x, at1.y, u));
    if (turn.x > 6.5) c = mix(c, c6, between(at1.y, at1.z, u));
    if (turn.x > 7.5) c = mix(c, c7, between(at1.z, at1.w, u));
    return c;
}
#else
vec4 paint(float angle) {
    return color;
}
#endif

void main() {
    vec2 p = qt_TexCoord0 * place.xy - place.zw;
    float radius = ring.x, halfWidth = ring.y, sweep = ring.w;
    bool isRound = pattern.x > 0.5 && pattern.x < 1.5;
    float past = pattern.x > 1.5 ? halfWidth : 0.0;
    float r = length(p);
    float angle = atan(p.x, -p.y);
    // From the middle of the arc, and how far beyond its ends
    float t = mod(angle - ring.z - sweep * 0.5 + PI, 2.0 * PI) - PI;
    float beyond = abs(t) - sweep * 0.5;
    float d = abs(r - radius) - halfWidth;

    if (sweep < 2.0 * PI - 0.0001) {
        if (isRound) {
            // The nearer end in the frame of the pixel
            if (beyond > 0.0)
                d = length(vec2(r, 0.0) - radius * vec2(cos(beyond), sin(beyond))) - halfWidth;
        } else {
            d = max(d, (beyond < PI * 0.5 ? r * sin(beyond) : r) - past);
        }
    }
    if (pattern.z > 0.0) {
        float period = pattern.y + pattern.z;
        float s = (t + sweep * 0.5) * radius + pattern.w - pattern.y * 0.5 + period * 0.5;
        float dash = abs(mod(s, period) - period * 0.5) - pattern.y * 0.5;
        d = max(d, isRound ? length(vec2(max(dash, 0.0), r - radius)) - halfWidth : dash - past);
    }

    // Colours of QML come premultiplied
    fragColor = paint(angle) * clamp(0.5 - d / pixel, 0.0, 1.0) * qt_Opacity;
}
