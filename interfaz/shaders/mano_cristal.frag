#version 440
// Mano de cristal líquido (modo pantalla, calidad media y alta).
//
// Forma: unión suave (smooth-min) de cápsulas entre los 21 puntos de la mano, con dedos que
// se estrechan hacia la punta: parece una sola pieza de cristal, sin picos.
// Material: el escritorio de detrás (textura «fondo») se ve desenfocado y doblado en el bisel
// del borde (refracción), con algo de separación de colores (dispersión), brillo especular,
// fresnel (borde más claro), luz interior, grano y una sombra suave.
// Compilar: python -m herramientas.compilar_shaders
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    vec2 tam;            // tamaño del recuadro en píxeles
    vec4 tinte;          // rgb del tinte y, en a, su intensidad
    float saturacion;
    float brillo;
    float contraste;
    float desenfoque;    // radio en píxeles
    float muestras;      // 6 (media) o 12 (alta)
    float fuerza;        // refracción en píxeles (0 = sin captura)
    float dispersion;
    float borde;         // ancho del bisel en píxeles
    float especular;
    float escarcha;
    float sombra;
    float luz_interior;
    float luz_fondo;     // 0 fondo oscuro, 1 fondo claro
    float con_fondo;     // 1 si hay captura del escritorio
    float tiempo;
    vec2 p0; vec2 p1; vec2 p2; vec2 p3; vec2 p4; vec2 p5; vec2 p6; vec2 p7; vec2 p8; vec2 p9; vec2 p10;
    vec2 p11; vec2 p12; vec2 p13; vec2 p14; vec2 p15; vec2 p16; vec2 p17; vec2 p18; vec2 p19; vec2 p20;
};
layout(binding = 1) uniform sampler2D fondo;

float capsula(vec2 q, vec2 a, vec2 b, float ra, float rb) {
    vec2 pa = q - a, ba = b - a;
    float h = clamp(dot(pa, ba) / max(dot(ba, ba), 1e-4), 0.0, 1.0);
    return length(pa - ba * h) - mix(ra, rb, h);
}

float smin(float a, float b, float k) {
    float h = clamp(0.5 + 0.5 * (b - a) / k, 0.0, 1.0);
    return mix(b, a, h) - k * h * (1.0 - h);
}

float dedo(vec2 q, vec2 a, vec2 b, vec2 c, vec2 d, float r, float k) {
    float f = capsula(q, a, b, r, r * 0.92);
    f = smin(f, capsula(q, b, c, r * 0.92, r * 0.82), k);
    return smin(f, capsula(q, c, d, r * 0.82, r * 0.70), k);
}

// Distancia con signo a la mano (negativa dentro)
float mano(vec2 q) {
    float palma = max(length(p5 - p17), 8.0);
    float r = palma * 0.15;
    float k = palma * 0.10;
    // Palma: muñeca unida a la base de cada dedo y una barra de nudillos
    float d = capsula(q, p0, p9, palma * 0.30, palma * 0.26);
    d = smin(d, capsula(q, p0, p5, palma * 0.22, r * 1.15), k * 1.6);
    d = smin(d, capsula(q, p0, p17, palma * 0.22, r * 1.05), k * 1.6);
    d = smin(d, capsula(q, p0, p13, palma * 0.24, r * 1.1), k * 1.6);
    d = smin(d, capsula(q, p5, p17, r * 1.15, r * 1.05), k * 1.6);
    d = smin(d, capsula(q, p0, p1, palma * 0.24, r * 1.25), k * 1.6);
    // Dedos, más finos hacia la punta
    float k2 = k * 0.7;
    d = smin(d, dedo(q, p1, p2, p3, p4, r * 1.15, k2 * 0.6), k2);
    d = smin(d, dedo(q, p5, p6, p7, p8, r, k2 * 0.6), k2);
    d = smin(d, dedo(q, p9, p10, p11, p12, r * 1.02, k2 * 0.6), k2);
    d = smin(d, dedo(q, p13, p14, p15, p16, r * 0.96, k2 * 0.6), k2);
    d = smin(d, dedo(q, p17, p18, p19, p20, r * 0.82, k2 * 0.6), k2);
    return d;
}

float azar(vec2 q) {
    return fract(sin(dot(q, vec2(12.9898, 78.233)) + tiempo * 0.0) * 43758.5453);
}

vec3 ajustar(vec3 c) {
    float gris = dot(c, vec3(0.2126, 0.7152, 0.0722));
    c = mix(vec3(gris), c, saturacion);
    c = (c - 0.5) * contraste + 0.5;
    return clamp(c * brillo, 0.0, 1.0);
}

void main() {
    vec2 q = qt_TexCoord0 * tam;
    float d = mano(q);
    float palma = max(length(p5 - p17), 8.0);

    // Fuera: solo la sombra (suave, un poco abajo)
    if (d > 0.75) {
        float s = mano(q - vec2(0.0, palma * 0.10));
        float a = (1.0 - smoothstep(-palma * 0.05, palma * 0.30, s)) * 0.24 * sombra;
        fragColor = vec4(0.0, 0.0, 0.0, a) * qt_Opacity;
        return;
    }
    float alfa = clamp(0.5 - d / 1.2, 0.0, 1.0);

    // Bisel: 0 en el borde, 1 hacia dentro. La normal sale del gradiente de la distancia
    // (el bisel nunca más ancho que un dedo: si no, la punta haría de lupa)
    float bisel = min(borde, palma * 0.085);
    float h = smoothstep(0.0, 1.0, clamp(-d / bisel, 0.0, 1.0));
    // Gradiente con derivadas de pantalla (gratis: no vuelve a calcular la forma). Se pasa de
    // píxeles de pantalla a píxeles del recuadro y se suaviza la longitud
    vec2 g = vec2(dFdx(d), dFdy(d)) / max(vec2(dFdx(q.x), dFdy(q.y)), vec2(1e-4));
    g = g / max(length(g), 1.0);
    float curva = 1.0 - h;
    vec2 n2 = g * curva;
    vec3 n = normalize(vec3(-n2 * 1.6, 1.0));

    // Lo de detrás: desenfocado y doblado hacia dentro en el borde, con dispersión
    vec3 c;
    vec2 px = 1.0 / tam;
    if (con_fondo > 0.5) {
        vec2 desplaza = n2 * fuerza * curva;
        float largo = length(desplaza);
        desplaza *= min(1.0, palma * 0.06 / max(largo, 1e-4));   // sin saltos exagerados
        c = vec3(0.0);
        float total = 0.0;
        for (int i = 0; i < 12; i++) {
            if (float(i) >= muestras) break;
            float ang = float(i) * 2.39996;                    // espiral de oro
            float rad = desenfoque * sqrt((float(i) + 0.5) / muestras);
            vec2 base = qt_TexCoord0 + (vec2(cos(ang), sin(ang)) * rad - desplaza) * px;
            vec2 sep = desplaza * dispersion * px;
            c += vec3(texture(fondo, base - sep).r, texture(fondo, base).g, texture(fondo, base + sep).b);
            total += 1.0;
        }
        c = ajustar(c / total);
    } else {
        // Sin captura: cristal esmerilado claro u oscuro según el fondo que se supone
        c = mix(vec3(0.93, 0.95, 0.98), vec3(0.16, 0.18, 0.22), 1.0 - luz_fondo) * brillo;
    }

    // Tinte (más presente en el grosor del cristal) y luz interior
    c = mix(c, tinte.rgb, clamp(tinte.a * (0.45 + 0.55 * h), 0.0, 1.0));
    vec2 centro = (p0 + p9) * 0.5;
    float interior = (1.0 - smoothstep(0.0, palma * 1.1, length(q - centro))) * h;
    c += tinte.rgb * interior * luz_interior * 0.18;

    // Luz: especular (luz arriba a la izquierda, sigue la curva de cada dedo) y fresnel
    vec3 luz = normalize(vec3(-0.45, -0.65, 0.62));
    float espec = pow(max(dot(reflect(vec3(0.0, 0.0, -1.0), n), luz), 0.0), 28.0) * especular * 1.1;
    float fresnel = pow(curva, 4.0) * 0.22;   // solo un filo claro en el borde
    c += vec3(espec) + vec3(fresnel) * mix(vec3(1.0), tinte.rgb, 0.3);

    // Grano (escarcha)
    c += (azar(floor(q)) - 0.5) * escarcha * 0.12;

    // Borde fino oscuro y claro para que se lea sobre fondos blancos
    float linea = 1.0 - smoothstep(0.0, 1.6, abs(d + 0.8));
    c = mix(c, c * 0.72, linea * 0.55 * luz_fondo);

    float opacidad = con_fondo > 0.5 ? 1.0 : 0.78;
    fragColor = vec4(clamp(c, 0.0, 1.0) * alfa * opacidad, alfa * opacidad) * qt_Opacity;
}
