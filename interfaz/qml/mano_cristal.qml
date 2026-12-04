// Capa de la mano de cristal líquido (modo pantalla, calidad media y alta).
// Python (interfaz/cristal_gpu.py) coloca cada recuadro sobre su mano y le da los valores
// del shader; aquí solo se declaran. Hay sitio para dos manos.
import QtQuick

Item {
    id: raiz

    ManoCristal { objectName: "mano0" }
    ManoCristal { objectName: "mano1" }
}
