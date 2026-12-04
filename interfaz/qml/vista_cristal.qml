// Vista previa del editor «Liquid Glass»: un fondo de muestra y una mano de cristal encima.
// El fondo es a la vez lo que se ve y la textura que el cristal refracta.
import QtQuick

Item {
    clip: true   // la muñeca no se sale por abajo
    Image {
        anchors.fill: parent
        cache: false
        source: "image://muestra/fondo"
    }
    ManoCristal {
        objectName: "mano"
        anchors.fill: parent
        visible: true
        fuente: "image://muestra/fondo"
    }
}
