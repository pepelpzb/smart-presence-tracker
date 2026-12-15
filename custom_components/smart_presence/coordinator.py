import asyncio
from collections import deque
from datetime import datetime
from homeassistant.const import (
    ATTR_GPS_ACCURACY,
    ATTR_LATITUDE,
    ATTR_LONGITUDE,
    STATE_HOME,
    STATE_NOT_HOME,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_call_later, async_track_state_change_event
from homeassistant.util import dt as dt_util
from homeassistant.util.location import distance
from .const import (
    ACTIVITY_CYCLING,
    ACTIVITY_DRIVING,
    ACTIVITY_RUNNING,
    ACTIVITY_STATIONARY,
    ACTIVITY_WALKING,
    CONF_BATTERY_SENSOR,
    CONF_GPS_TRACKER,
    CONF_GRACE_PERIOD,
    CONF_HOME_ADDRESS,
    CONF_HOME_SSIDS,
    CONF_IBEACON_TRACKER,
    CONF_NAME,
    CONF_WIFI_SENSOR,
    DEFAULT_GRACE_PERIOD,
    DIRECTION_ARRIVING,
    DIRECTION_AT_HOME,
    DIRECTION_LEAVING,
    DIRECTION_STATIONARY,
    DOMAIN,
)

MAX_VALID_ACCURACY_M = 120
MAX_VALID_SPEED_KMH = 220.0
TRAFFIC_STOP_HOLD_SEC = 120


class SmartPresenceCoordinator:
    def __init__(self, hass: HomeAssistant, entry):
        self.hass = hass
        self.entry = entry
        config = {**entry.data, **entry.options}

        self.name = entry.data[CONF_NAME]
        self.gps_entity = config.get(CONF_GPS_TRACKER)
        self.ibeacon_entity = config.get(CONF_IBEACON_TRACKER)
        self.wifi_entity = config.get(CONF_WIFI_SENSOR)
        self.battery_entity = config.get(CONF_BATTERY_SENSOR)

        # Estados calculados
        self.state = STATE_NOT_HOME
        self.latitude = None
        self.longitude = None
        self.accuracy = 0
        self.sources_at_home = []
        self.speed_kmh = 0.0
        self.activity = ACTIVITY_STATIONARY
        self.direction = DIRECTION_AT_HOME
        self.distance_home_km = 0.0
        self.eta_minutes: int | None = 0
        self.street_address: str = ""
        self.battery_level: int | None = None

        # Control interno y filtros
        self._listeners = []
        self._unsub_track = None
        self._grace_timer_cancel = None
        self._speed_history: deque[float] = deque(maxlen=3)
        self._last_gps_pos: tuple[float, float] | None = None
        self._last_gps_time: datetime | None = None
        self._last_dist_meters: float | None = None
        self._last_moving_time: datetime | None = None
        self._last_geocoded_pos: tuple[float, float] | None = None
        self._geocoding_in_progress = False

    @property
    def home_address(self) -> str:
        return self.hass.data.get(DOMAIN, {}).get("global", {}).get(CONF_HOME_ADDRESS, "") or "Casa"

    @property
    def home_ssids(self) -> list[str]:
        return self.hass.data.get(DOMAIN, {}).get("global", {}).get(CONF_HOME_SSIDS, [])

    @property
    def grace_period(self) -> int:
        return int(self.hass.data.get(DOMAIN, {}).get("global", {}).get(CONF_GRACE_PERIOD, DEFAULT_GRACE_PERIOD))

    def async_add_listener(self, update_callback):
        self._listeners.append(update_callback)
        return lambda: self._listeners.remove(update_callback)

    def _notify_listeners(self):
        for listener in self._listeners:
            listener()

    async def async_start(self):
        entities = [
            e for e in (self.gps_entity, self.ibeacon_entity, self.wifi_entity, self.battery_entity) if e
        ]
        if entities:
            self._unsub_track = async_track_state_change_event(
                self.hass, entities, self._async_on_source_change
            )
        self.evaluate_presence(initial=True)

    async def async_stop(self):
        if self._unsub_track:
            self._unsub_track()
        if self._grace_timer_cancel:
            self._grace_timer_cancel()

    def _get_home_coords(self) -> tuple[float, float, int]:
        zone_home = self.hass.states.get("zone.home")
        if zone_home:
            lat = zone_home.attributes.get(ATTR_LATITUDE, self.hass.config.latitude)
            lon = zone_home.attributes.get(ATTR_LONGITUDE, self.hass.config.longitude)
            radius = int(zone_home.attributes.get("radius", 10))
            return lat, lon, radius
        return self.hass.config.latitude, self.hass.config.longitude, 10

    def _resolve_zone_name(self, state_name: str) -> str | None:
        if state_name in (STATE_HOME, STATE_NOT_HOME, STATE_UNAVAILABLE, STATE_UNKNOWN):
            return None
        for zone in self.hass.states.async_all("zone"):
            if zone.name.lower() == state_name.lower() or zone.object_id.lower() == state_name.lower():
                return zone.name
        return state_name.capitalize()

    def _update_battery(self, gps_state):
        if self.battery_entity:
            bat_state = self.hass.states.get(self.battery_entity)
            if bat_state and bat_state.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                try:
                    self.battery_level = int(float(bat_state.state))
                    return
                except ValueError:
                    pass

        if gps_state and (gps_bat := gps_state.attributes.get("battery_level")) is not None:
            try:
                self.battery_level = int(float(gps_bat))
                return
            except ValueError:
                pass

    @callback
    def _async_on_source_change(self, event):
        self.evaluate_presence(initial=False)

    def evaluate_presence(self, initial: bool = False):
        sources_home = []

        if self.wifi_entity:
            wifi_state = self.hass.states.get(self.wifi_entity)
            if wifi_state and wifi_state.state in self.home_ssids:
                sources_home.append("wifi")

        if self.ibeacon_entity:
            beacon_state = self.hass.states.get(self.ibeacon_entity)
            if beacon_state and beacon_state.state == STATE_HOME:
                sources_home.append("ibeacon")

        gps_state = self.hass.states.get(self.gps_entity) if self.gps_entity else None
        self._update_battery(gps_state)

        if gps_state and gps_state.state == STATE_HOME:
            sources_home.append("gps")

        self.sources_at_home = sources_home

        # 1. Al menos una fuente detecta casa
        if sources_home:
            if self._grace_timer_cancel:
                self._grace_timer_cancel()
                self._grace_timer_cancel = None

            self._apply_home_state()
            self._notify_listeners()
            return

        # 2. Grace Period si veníamos de 'home'
        if not initial and self.state == STATE_HOME and self.grace_period > 0:
            if self._grace_timer_cancel is None:
                self._grace_timer_cancel = async_call_later(
                    self.hass, self.grace_period, self._async_grace_expired
                )
            self._notify_listeners()
            return

        # 3. Fuera de casa confirmado
        self._apply_away_state(gps_state)
        self._notify_listeners()

    @callback
    def _async_grace_expired(self, _now):
        self._grace_timer_cancel = None
        gps_state = self.hass.states.get(self.gps_entity) if self.gps_entity else None
        self._update_battery(gps_state)
        self._apply_away_state(gps_state)
        self._notify_listeners()

    def _apply_home_state(self):
        self.state = STATE_HOME
        self.latitude, self.longitude, self.accuracy = self._get_home_coords()
        self.distance_home_km = 0.0
        self.speed_kmh = 0.0
        self.activity = ACTIVITY_STATIONARY
        self.direction = DIRECTION_AT_HOME
        self.eta_minutes = 0
        self.street_address = self.home_address
        self._speed_history.clear()
        self._last_gps_pos = None
        self._last_gps_time = None
        self._last_dist_meters = 0.0
        self._last_moving_time = None
        self._last_geocoded_pos = None

    def _apply_away_state(self, gps_state):
        if not gps_state or gps_state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            self.state = STATE_NOT_HOME
            self.latitude = None
            self.longitude = None
            self.accuracy = 0
            self.speed_kmh = 0.0
            self.activity = ACTIVITY_STATIONARY
            self.direction = DIRECTION_STATIONARY
            self.eta_minutes = None
            return

        self.state = gps_state.state if gps_state.state != STATE_HOME else STATE_NOT_HOME
        new_lat = gps_state.attributes.get(ATTR_LATITUDE)
        new_lon = gps_state.attributes.get(ATTR_LONGITUDE)
        new_acc = gps_state.attributes.get(ATTR_GPS_ACCURACY, 0)

        if new_lat is None or new_lon is None:
            return

        if new_acc and new_acc > MAX_VALID_ACCURACY_M:
            return

        # 1. Coordenadas y distancia a casa
        self.latitude = new_lat
        self.longitude = new_lon
        self.accuracy = new_acc
        now = dt_util.utcnow()

        home_lat, home_lon, home_radius = self._get_home_coords()
        dist_meters = distance(home_lat, home_lon, new_lat, new_lon)
        if dist_meters is not None:
            effective_dist = max(0.0, dist_meters - home_radius)
            self.distance_home_km = round(effective_dist / 1000.0, 2)

        # 2. Velocidad instantánea y suavizado por media móvil
        raw_speed_ms = gps_state.attributes.get("speed")
        instant_speed_kmh: float | None = None

        if raw_speed_ms is not None and isinstance(raw_speed_ms, (int, float)) and raw_speed_ms >= 0:
            instant_speed_kmh = raw_speed_ms * 3.6
        elif self._last_gps_pos and self._last_gps_time:
            elapsed_sec = (now - self._last_gps_time).total_seconds()
            moved_meters = distance(self._last_gps_pos[0], self._last_gps_pos[1], new_lat, new_lon)
            if elapsed_sec >= 5 and moved_meters is not None and moved_meters > max(15, self.accuracy * 0.5):
                instant_speed_kmh = (moved_meters / elapsed_sec) * 3.6
            elif elapsed_sec >= 30:
                instant_speed_kmh = 0.0

        if instant_speed_kmh is not None and instant_speed_kmh <= MAX_VALID_SPEED_KMH:
            self._speed_history.append(instant_speed_kmh)
            self.speed_kmh = round(sum(self._speed_history) / len(self._speed_history), 1)

        # 3. Clasificar actividad
        self.activity = self._classify_activity(self.speed_kmh)

        # 4. Dirección respecto a casa
        is_moving = self.speed_kmh >= 1.5
        if is_moving:
            self._last_moving_time = now
            if dist_meters is not None and self._last_dist_meters is not None:
                delta_dist = dist_meters - self._last_dist_meters
                if delta_dist < -30:
                    self.direction = DIRECTION_ARRIVING
                elif delta_dist > 30:
                    self.direction = DIRECTION_LEAVING
        else:
            if not self._last_moving_time or (now - self._last_moving_time).total_seconds() > TRAFFIC_STOP_HOLD_SEC:
                self.direction = DIRECTION_STATIONARY

        # 5. ETA solo si se acerca
        if self.distance_home_km == 0:
            self.eta_minutes = 0
        elif self.direction == DIRECTION_ARRIVING:
            avg_moving_speed = max(self.speed_kmh, 15.0 if len(self._speed_history) > 0 else 0.0)
            if avg_moving_speed >= 1.5:
                self.eta_minutes = max(1, round((self.distance_home_km * 1.25 / avg_moving_speed) * 60))
            else:
                self.eta_minutes = None
        else:
            self.eta_minutes = None

        # 6. Calle / Zona conocida (Prioridad: Zona HA -> App Móvil Google/Apple -> Nominatim)
        known_zone = self._resolve_zone_name(self.state)
        if known_zone:
            self.street_address = known_zone
        else:
            # Intentar primero extraer dirección nativa del teléfono (incluye portal en Google/Apple)
            thoroughfare = gps_state.attributes.get("thoroughfare") or gps_state.attributes.get("street")
            sub_thoroughfare = gps_state.attributes.get("sub_thoroughfare") or gps_state.attributes.get("street_number")
            locality = gps_state.attributes.get("locality") or gps_state.attributes.get("city")
            geocoded_loc = gps_state.attributes.get("geocoded_location") or gps_state.attributes.get("address")

            if thoroughfare:
                street_num = f"{thoroughfare} {sub_thoroughfare}".strip() if sub_thoroughfare else thoroughfare
                self.street_address = f"{street_num}, {locality}".strip(", ") if locality else street_num
            elif geocoded_loc and isinstance(geocoded_loc, str) and len(geocoded_loc) > 3:
                # Limpiar código postal y país si viene en formato largo
                parts = [p.strip() for p in geocoded_loc.split(",") if p.strip()]
                self.street_address = ", ".join(parts[:2]) if len(parts) >= 2 else geocoded_loc
            else:
                self._schedule_reverse_geocode(new_lat, new_lon)


        self._last_gps_pos = (new_lat, new_lon)
        self._last_gps_time = now
        if dist_meters is not None:
            self._last_dist_meters = dist_meters

    def _schedule_reverse_geocode(self, lat: float, lon: float):
        if self._geocoding_in_progress:
            return
        if self._last_geocoded_pos:
            moved = distance(self._last_geocoded_pos[0], self._last_geocoded_pos[1], lat, lon)
            if moved is not None and moved < 40:
                return
        self.hass.async_create_task(self._async_reverse_geocode(lat, lon))

    async def _async_reverse_geocode(self, lat: float, lon: float):
        self._geocoding_in_progress = True
        try:
            session = async_get_clientsession(self.hass)
            # zoom=18 + addressdetails=1 + namedetails=1 para máxima precisión de portal/edificio
            url = (
                f"https://nominatim.openstreetmap.org/reverse?format=jsonv2"
                f"&lat={lat}&lon={lon}&zoom=18&addressdetails=1&accept-language=es"
            )
            headers = {"User-Agent": "HomeAssistant-SmartPresence/1.4"}
            async with asyncio.timeout(10):
                resp = await session.get(url, headers=headers)
                if resp.status == 200:
                    data = await resp.json()
                    addr = data.get("address", {})

                    road = (
                        addr.get("road")
                        or addr.get("pedestrian")
                        or addr.get("footway")
                        or addr.get("residential")
                        or addr.get("suburb")
                        or ""
                    )
                    number = addr.get("house_number", "")
                    poi = (
                        addr.get("amenity")
                        or addr.get("building")
                        or addr.get("shop")
                        or addr.get("tourism")
                        or ""
                    )
                    city = addr.get("city") or addr.get("town") or addr.get("village") or addr.get("municipality") or ""

                    if road and number:
                        street_part = f"{road} {number}"
                    elif road and poi:
                        street_part = f"{road} ({poi})"
                    elif road:
                        street_part = road
                    elif poi:
                        street_part = poi
                    else:
                        street_part = ""

                    full_street = f"{street_part}, {city}".strip(", ") if street_part else data.get("display_name", "")

                    if full_street and self.state != STATE_HOME:
                        self.street_address = full_street[:250]
                        self._last_geocoded_pos = (lat, lon)
                        self._notify_listeners()
        except Exception:
            pass
        finally:
            self._geocoding_in_progress = False


    @staticmethod
    def _classify_activity(speed_kmh: float) -> str:
        if speed_kmh < 1.5:
            return ACTIVITY_STATIONARY
        if speed_kmh < 7.5:
            return ACTIVITY_WALKING
        if speed_kmh < 16.0:
            return ACTIVITY_RUNNING
        if speed_kmh < 32.0:
            return ACTIVITY_CYCLING
        return ACTIVITY_DRIVING

