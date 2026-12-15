# Smart Presence Tracker para Home Assistant

Integración personalizada (Custom Component) que unifica **GPS**, **iBeacon** y **conexión Wi-Fi** en un único `device_tracker` de alta precisión por persona, añadiendo métricas de movilidad, dirección y batería en tiempo real.

## Características
- **Fusión inteligente de presencia (Lógica OR):** Si cualquiera de los tres orígenes (Wi-Fi de casa, iBeacon o GPS) detecta presencia en casa, el tracker fija el estado `home` y asigna las coordenadas exactas de `zone.home`.
- **Seguimiento exterior continuo:** Cuando los tres sensores marcan fuera de casa, delega estado, zonas y coordenadas al tracker GPS del móvil.
- **Configuración Global + Multiusuario:** Define una sola vez las redes Wi-Fi de casa, la dirección del hogar y el retardo de salida (*Grace Period*), y añade tantos usuarios como necesites.
- **Sensores adicionales por persona:**
  - `sensor.<nombre>_velocidad`: Velocidad suavizada en `km/h`.
  - `sensor.<nombre>_actividad`: Modo de desplazamiento (`Parado`, `Caminando`, `Corriendo`, `En bicicleta`, `Conduciendo`).
  - `sensor.<nombre>_direccion`: Dirección respecto a casa (`En casa`, `Acercándose`, `Alejándose`, `Sin desplazamiento`).
  - `sensor.<nombre>_calle`: Dirección de casa, zona conocida o calle actual obtenida por GPS / geocodificación inversa.
  - `sensor.<nombre>_distancia_a_casa`: Distancia a `zone.home` en `km`.
  - `sensor.<nombre>_tiempo_estimado_a_casa`: Tiempo estimado de llegada (ETA) en minutos (solo activo cuando te acercas a casa).
  - `sensor.<nombre>_bateria`: Porcentaje de batería del dispositivo móvil.

## Instalación vía HACS
1. Abre **HACS** en tu Home Assistant.
2. Haz clic en el menú superior derecho (tres puntos) → **Repositorios personalizados**.
3. Añade la URL de este repositorio y selecciona la categoría **Integración**.
4. Busca **Smart Presence Tracker**, descárgalo y reinicia Home Assistant.

## Configuración
1. Ve a **Ajustes → Dispositivos y servicios → Añadir integración** y busca **Smart Presence Tracker**.
2. **Paso 1 (Ajustes Globales):** Introduce la dirección de tu vivienda, los nombres (SSID) de tus redes Wi-Fi domésticas y los segundos de retardo antes de marcar una salida.
3. **Paso 2 (Añadir Usuarios):** Pulsa nuevamente en **Añadir integración → Smart Presence Tracker** para cada miembro del hogar y selecciona su tracker GPS, tracker iBeacon, sensor de red Wi-Fi y sensor de batería.
4. Asigna el nuevo `device_tracker.<nombre>` a cada usuario en **Ajustes → Personas**.
