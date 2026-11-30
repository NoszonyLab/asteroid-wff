// SPDX-FileCopyrightText: 2026 Jakub Mendyka
// SPDX-License-Identifier: BSD-3-Clause
#version 440
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float radius;
    float halfWidth;
    float start;        // radians, clockwise from the top
    float sweep;
    float cap;          // 0 butt, 1 round, 2 square
    float dashOn;
    float dashOff;      // 0 for no dashes
    float dashPhase;
    float stops;        // of the sweep gradient, 0 for none
    float gradientStart;
    float gradientSweep;
    vec2 size;
    vec2 center;
    vec4 color;
    vec4 c0, c1, c2, c3, c4, c5, c6, c7;
    vec4 at0, at1;
};

const float PI = 3.14159265;

vec4 gradient(float u) {
    vec4 c = c0;
    c = mix(c, c1, clamp((u - at0.x) / max(at0.y - at0.x, 1e-5), 0.0, 1.0));
    if (stops > 2.5) c = mix(c, c2, clamp((u - at0.y) / max(at0.z - at0.y, 1e-5), 0.0, 1.0));
    if (stops > 3.5) c = mix(c, c3, clamp((u - at0.z) / max(at0.w - at0.z, 1e-5), 0.0, 1.0));
    if (stops > 4.5) c = mix(c, c4, clamp((u - at0.w) / max(at1.x - at0.w, 1e-5), 0.0, 1.0));
    if (stops > 5.5) c = mix(c, c5, clamp((u - at1.x) / max(at1.y - at1.x, 1e-5), 0.0, 1.0));
    if (stops > 6.5) c = mix(c, c6, clamp((u - at1.y) / max(at1.z - at1.y, 1e-5), 0.0, 1.0));
    if (stops > 7.5) c = mix(c, c7, clamp((u - at1.z) / max(at1.w - at1.z, 1e-5), 0.0, 1.0));
    return c;
}

void main() {
    vec2 p = qt_TexCoord0 * size - center;
    float pixel = length(vec2(dFdx(p.x), dFdy(p.x)));
    float r = length(p);
    float angle = atan(p.x, -p.y);
    // From the middle of the arc, and how far beyond its ends
    float t = mod(angle - start - sweep * 0.5 + PI, 2.0 * PI) - PI;
    float beyond = abs(t) - sweep * 0.5;
    float d = abs(r - radius) - halfWidth;

    if (sweep < 2.0 * PI - 1e-4) {
        if (cap > 0.5 && cap < 1.5) {
            if (beyond > 0.0) {
                // The nearer end in the frame of the pixel
                vec2 end = radius * vec2(cos(beyond), sin(beyond));
                d = length(vec2(r, 0.0) - end) - halfWidth;
            }
        } else {
            float past = beyond < PI * 0.5 ? r * sin(beyond) : r;
            d = max(d, past - (cap > 1.5 ? halfWidth : 0.0));
        }
    }
    if (dashOff > 0.0) {
        float period = dashOn + dashOff;
        float s = (t + sweep * 0.5) * radius + dashPhase - dashOn * 0.5 + period * 0.5;
        float dash = abs(mod(s, period) - period * 0.5) - dashOn * 0.5;
        if (cap > 0.5 && cap < 1.5)
            d = max(d, length(vec2(max(dash, 0.0), r - radius)) - halfWidth);
        else
            d = max(d, dash - (cap > 1.5 ? halfWidth : 0.0));
    }

    float covered = clamp(0.5 - d / pixel, 0.0, 1.0);
    vec4 c = color;
    if (stops > 1.5)
        c = gradient(clamp(mod(angle - gradientStart, 2.0 * PI) / gradientSweep, 0.0, 1.0));
    // Colours of QML come premultiplied
    fragColor = c * covered * qt_Opacity;
}
