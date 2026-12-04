// Capa de la mano de cristal líquido (modo pantalla, calidad media y alta).
// Python (interfaz/cristal_gpu.py) coloca cada recuadro sobre su mano y le da los valores
// del shader; aquí solo se declaran. Hay sitio para dos manos.
import QtQuick

Item {
    id: raiz

    component ManoCristal: ShaderEffect {
        id: efecto
        visible: false
        property alias fuente: imagen.source
        property variant fondo: imagen
        property size tam: Qt.size(width, height)
        property vector4d tinte: Qt.vector4d(0.6, 0.8, 1.0, 0.18)
        property real saturacion: 1.0
        property real brillo: 1.0
        property real contraste: 1.0
        property real desenfoque: 3.0
        property real muestras: 6
        property real fuerza: 20.0
        property real dispersion: 0.0
        property real borde: 20.0
        property real especular: 0.7
        property real escarcha: 0.1
        property real sombra: 0.5
        property real luz_interior: 0.3
        property real luz_fondo: 0.5
        property real con_fondo: 0.0
        property real tiempo: 0.0
        property point p0; property point p1; property point p2; property point p3; property point p4
        property point p5; property point p6; property point p7; property point p8; property point p9
        property point p10; property point p11; property point p12; property point p13; property point p14
        property point p15; property point p16; property point p17; property point p18; property point p19
        property point p20
        vertexShader: "../shaders/rectangulo.vert.qsb"
        fragmentShader: "../shaders/mano_cristal.frag.qsb"
        Image {
            id: imagen
            visible: false
            cache: false
            asynchronous: false
            smooth: true
        }
    }

    ManoCristal { objectName: "mano0" }
    ManoCristal { objectName: "mano1" }
}
