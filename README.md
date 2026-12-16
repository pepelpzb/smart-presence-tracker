#📍Smart Presence Tracker para Home Assistant

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)
[![GitHub Release](https://img.shields.io/github/v/release/pepelpzb/smart-presence-tracker)](https://github.com/pepelpzb/smart-presence-tracker/releases)


Integración personalizada (Custom Component) que unifica **GPS**, **iBeacon** y **conexión Wi-Fi** en un único `device_tracker` de alta precisión por persona, añadiendo métricas de movilidad, dirección y batería en tiempo real.

---

## ✨ Características principales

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

---

## 📋 Requisitos previos

Antes de instalar y configurar **Smart Presence Tracker**, asegúrate de cumplir con los siguientes requisitos:

### Sistema
- **Home Assistant Core:** Versión `2024.6.0` o superior.
- **Zona `zone.home`:** Debe tener configuradas correctamente sus coordenadas y radio, ya que se utilizan como referencia para calcular la distancia, el rumbo y el tiempo estimado de llegada.
- **Conexión a internet *(opcional)*:** Necesaria solo si deseas resolver nombres de calles mediante geocodificación inversa (OpenStreetMap) cuando el tracker GPS no proporcione la dirección.

### Entidades por usuario
Cada persona que añadas debe contar con la app oficial **Home Assistant Companion** (Android o iOS) con los siguientes sensores activos:

- **Tracker GPS *(obligatorio)*:** Entidad `device_tracker.<dispositivo>` con permisos de ubicación en segundo plano habilitados.
- **Sensor de conexión Wi-Fi *(opcional)*:** Entidad `sensor.<dispositivo>_wifi_connection` con el sensor de red Wi-Fi habilitado en los ajustes de la app móvil.
- **Tracker iBeacon *(opcional)*:** Entidad `device_tracker` gestionada por la integración nativa **iBeacon Tracker** de Home Assistant.
- **Sensor de batería *(opcional)*:** Entidad `sensor.<dispositivo>_battery_level` *(si no se selecciona, la integración intentará leer el nivel de batería desde los atributos del tracker GPS)*.

### Para la tarjeta del Dashboard *(opcional)*
- **Mushroom Cards:** Necesario instalar [`lovelace-mushroom`](https://github.com/piitaya/lovelace-mushroom) desde HACS si vas a utilizar el ejemplo de tarjeta familiar incluido.

---

## 🚀 Instalación

### Opción A: A través de HACS (Recomendado)
1. Abre **HACS** en tu Home Assistant.
2. Pulsa en los **tres puntos (⋮)** arriba a la derecha y selecciona **Repositorios personalizados**.
3. Añade la URL de este repositorio: `https://github.com/pepelpzb/smart-presence-tracker`
4. En categoría selecciona **Integración** y pulsa **Añadir**.
5. Busca **Car Tracker**, pulsa **Descargar** y reinicia Home Assistant.

### Opción B: Instalación manual
1. Descarga la última versión desde la sección [Releases](https://github.com/pepelpzb/smart-presence-tracker).
2. Copia la carpeta `custom_components/smart-presence-tracker` dentro de la carpeta `/config/custom_components/` de tu Home Assistant.
3. Reinicia Home Assistant.

---

## ⚙️ Configuración

1. Ve a **Ajustes → Dispositivos y servicios → Añadir integración** y busca **Smart Presence Tracker**.
2. **Paso 1 (Ajustes Globales):** Introduce la dirección de tu vivienda, los nombres (SSID) de tus redes Wi-Fi domésticas y los segundos de retardo antes de marcar una salida.
3. **Paso 2 (Añadir Usuarios):** Pulsa nuevamente en **Añadir integración → Smart Presence Tracker** para cada miembro del hogar y selecciona su tracker GPS, tracker iBeacon, sensor de red Wi-Fi y sensor de batería.
4. Asigna el nuevo `device_tracker.<nombre>` a cada usuario en **Ajustes → Personas**.

---

## 📱 Ejemplo de tarjeta para el Panel (Lovelace)

Puedes añadir esta tarjeta a tu panel para visualizar el estado de cada miembro, su nivel de batería, velocidad, mapa en tiempo real y botones rápidos para hacer sonar el móvil o enviar un aviso urgente:

```yaml
type: vertical-stack
cards:
  - type: grid
    columns: 2
    square: false
    cards:
      # ================= USUARIO 1 =================
      - type: vertical-stack
        cards:
          - type: custom:mushroom-template-card
            primary: Juan
            secondary: >-
              {% if is_state('device_tracker.juan', 'home') %}
                En casa • {{ states('sensor.juan_calle') }}
              {% else %}
                {{ states('sensor.juan_calle') }} ({{ states('sensor.juan_distancia_a_casa') }} km)
                {% if is_state('sensor.juan_direccion', 'arriving') and states('sensor.juan_tiempo_estimado_a_casa') not in ['unknown', 'unavailable', 'None'] %}
                  • Llega en {{ states('sensor.juan_tiempo_estimado_a_casa') }} min
                {% endif %}
              {% endif %}
            entity: device_tracker.juan
            picture: "{{ state_attr('person.juan', 'entity_picture') }}"
            multiline_secondary: true
            badge_icon: >-
              {% set act = states('sensor.juan_actividad') %}
              {% if is_state('device_tracker.juan', 'home') %}
                mdi:home
              {% elif act == 'driving' %}
                mdi:car
              {% elif act == 'cycling' %}
                mdi:bike
              {% elif act == 'running' %}
                mdi:run
              {% elif act == 'walking' %}
                mdi:walk
              {% else %}
                mdi:map-marker
              {% endif %}
            badge_color: >-
              {% if is_state('device_tracker.juan', 'home') %}
                green
              {% elif is_state('sensor.juan_direccion', 'arriving') %}
                amber
              {% else %}
                blue
              {% endif %}
            tap_action:
              action: more-info

          - type: custom:mushroom-chips-card
            alignment: center
            chips:
              - type: template
                icon: mdi:bell-ring
                icon_color: red
                content: Sonar
                tap_action:
                  action: call-service
                  service: notify.mobile_app_telefono_juan
                  data:
                    title: "📍 Buscando teléfono"
                    message: "¡Aquí está tu móvil!"
                    data:
                      ttl: 0
                      priority: high
                      channel: alarm_stream
                      push:
                        sound:
                          name: "default"
                          critical: 1
                          volume: 1.0

              - type: template
                icon: mdi:message-alert
                icon_color: amber
                content: Avisar
                tap_action:
                  action: call-service
                  service: notify.mobile_app_telefono_juan
                  data:
                    title: "🏠 Aviso desde casa"
                    message: "¿Cuando puedas me llamas o avisas?"
                    data:
                      priority: high

              - type: entity
                entity: sensor.juan_bateria
                icon_color: >-
                  {% set bat = states('sensor.juan_bateria') | int(100) %}
                  {% if bat -
              {% if is_state('device_tracker.maria', 'home') %}
                En casa • {{ states('sensor.maria_calle') }}
              {% else %}
                {{ states('sensor.maria_calle') }} ({{ states('sensor.maria_distancia_a_casa') }} km)
                {% if is_state('sensor.maria_direccion', 'arriving') and states('sensor.maria_tiempo_estimado_a_casa') not in ['unknown', 'unavailable', 'None'] %}
                  • Llega en {{ states('sensor.maria_tiempo_estimado_a_casa') }} min
                {% endif %}
              {% endif %}
            entity: device_tracker.maria
            picture: "{{ state_attr('person.maria', 'entity_picture') }}"
            multiline_secondary: true
            badge_icon: >-
              {% set act = states('sensor.maria_actividad') %}
              {% if is_state('device_tracker.maria', 'home') %}
                mdi:home
              {% elif act == 'driving' %}
                mdi:car
              {% elif act == 'cycling' %}
                mdi:bike
              {% elif act == 'running' %}
                mdi:run
              {% elif act == 'walking' %}
                mdi:walk
              {% else %}
                mdi:map-marker
              {% endif %}
            badge_color: >-
              {% if is_state('device_tracker.maria', 'home') %}
                green
              {% elif is_state('sensor.maria_direccion', 'arriving') %}
                amber
              {% else %}
                blue
              {% endif %}
            tap_action:
              action: more-info

          - type: custom:mushroom-chips-card
            alignment: center
            chips:
              - type: template
                icon: mdi:bell-ring
                icon_color: red
                content: Sonar
                tap_action:
                  action: call-service
                  service: notify.mobile_app_telefono_maria
                  data:
                    title: "📍 Buscando teléfono"
                    message: "¡Aquí está tu móvil!"
                    data:
                      ttl: 0
                      priority: high
                      channel: alarm_stream
                      push:
                        sound:
                          name: "default"
                          critical: 1
                          volume: 1.0

              - type: template
                icon: mdi:message-alert
                icon_color: amber
                content: Avisar
                tap_action:
                  action: call-service
                  service: notify.mobile_app_telefono_maria
                  data:
                    title: "🏠 Aviso desde casa"
                    message: "¿Cuando puedas me llamas o avisas?"
                    data:
                      priority: high

              - type: entity
                entity: sensor.maria_bateria
                icon_color: >-
                  {% set bat = states('sensor.maria_bateria') | int(100) %}
                  {% if bat <= 20 %}
                    red
                  {% elif bat <= 40 %}
                    amber
                  {% else %}
                    green
                  {% endif %}

              - type: entity
                entity: sensor.maria_velocidad
                icon_color: blue

  - type: map
    entities:
      - entity: person.juan
      - entity: person.maria
      - entity: zone.home
    hours_to_show: 2
    default_zoom: 14
    aspect_ratio: "16:9"
```

---

## 📄 Licencia

Este proyecto se distribuye bajo la licencia **MIT**. Consulta el archivo [LICENSE](LICENSE) para más detalles.
