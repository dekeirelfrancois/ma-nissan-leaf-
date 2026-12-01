"""Couche service Nissan : pilote le client Kamereon ou un simulateur (mode démo)."""
import datetime
import logging
import threading
import time

from kamereon.kamereon import (
    ChargingStatus,
    Feature,
    HVACAction,
    NCISession,
    NissanAuthError,
    PluggedStatus,
    RefreshInProgressError,
)

log = logging.getLogger("nissan")


def _iso(dt):
    return dt.isoformat(timespec="seconds") if dt else None


class NissanService:
    """Connexion réelle au compte NissanConnect Services (Europe)."""

    def __init__(self, email, password, region="EU", vin=None):
        self._email = email
        self._password = password
        self._region = region
        self._vin_filter = vin
        self._session = None
        self.vehicle = None
        self._lock = threading.Lock()
        self._watch_generation = 0

    def connect(self):
        session = NCISession(self._region, unique_id=self._email)
        session.login(self._email, self._password)
        vehicles = session.fetch_vehicles()
        if not vehicles:
            raise RuntimeError("Aucun véhicule trouvé sur ce compte Nissan")
        if self._vin_filter:
            matches = [v for v in vehicles if v.vin.upper() == self._vin_filter.upper()]
            if not matches:
                raise RuntimeError("VIN %s introuvable sur ce compte" % self._vin_filter)
            self.vehicle = matches[0]
        else:
            self.vehicle = vehicles[0]
        self._session = session
        log.info("Connecté au véhicule %s (%s)", self.vehicle.vin[-3:], self.vehicle.model_name)
        self.vehicle.fetch_all()

    @property
    def demo(self):
        return False

    def _guarded(self, fn, *args, **kwargs):
        with self._lock:
            return fn(*args, **kwargs)

    def get_status(self):
        v = self.vehicle
        return {
            "vin": v.vin,
            "model": v.nickname or v.model_name or "Nissan Leaf",
            "model_name": v.model_name,
            "demo": False,
            "battery_level": v.battery_level,
            "range_hvac_off": v.range_hvac_off,
            "range_hvac_on": v.range_hvac_on,
            "charging": v.charging == ChargingStatus.CHARGING,
            "plugged_in": v.plugged_in == PluggedStatus.PLUGGED,
            "internal_temperature": v.internal_temperature,
            "external_temperature": v.external_temperature,
            "hvac_status": v.hvac_status,
            "next_hvac_start": _iso(v.next_hvac_start_date),
            "next_target_temperature": v.next_target_temperature,
            "hvac_last_updated": _iso(v.hvac_status_last_updated),
            "last_updated": _iso(v.last_updated),
            "climate_supported": Feature.CLIMATE_ON_OFF in v.features,
            "temperature_adjustable": Feature.TEMPERATURE in v.features,
        }

    def start_climate(self, temperature):
        if not self.get_status()["climate_supported"]:
            raise RuntimeError("Ce véhicule ne prend pas en charge la climatisation à distance")
        self._guarded(self.vehicle.set_hvac_status, HVACAction.START, int(temperature))
        self._start_watch(True)

    def stop_climate(self):
        self._guarded(self.vehicle.set_hvac_status, HVACAction.STOP)
        self._start_watch(False)

    def fetch(self):
        self._guarded(self.vehicle.fetch_all)

    def refresh(self):
        """Réveille la voiture et attend des données fraîches (bloquant ~1 min)."""
        try:
            self._guarded(self.vehicle.refresh_fetch)
        except RefreshInProgressError:
            pass

    def refresh_hvac(self):
        with self._lock:
            self.vehicle.refresh_hvac_status()
            self.vehicle.fetch_hvac_status()

    def _start_watch(self, target_state):
        """Interroge la voiture après une commande pour afficher l'état réel vite."""
        self._watch_generation += 1
        generation = self._watch_generation

        def runner():
            time.sleep(5)
            for _ in range(6):
                if generation != self._watch_generation:
                    return
                try:
                    self.refresh_hvac()
                    if self.vehicle.hvac_status == target_state:
                        return
                except Exception as error:
                    log.debug("Surveillance HVAC: %s", error)
                time.sleep(10)

        threading.Thread(target=runner, daemon=True).start()


class MockNissanService:
    """Simulateur : permet d'essayer l'application sans compte Nissan."""

    def __init__(self):
        now = datetime.datetime.now(datetime.timezone.utc)
        self._state = {
            "vin": "SIMULATED0000000000",
            "model": "Nissan Leaf (démo)",
            "model_name": "LEAF",
            "demo": True,
            "battery_level": 62,
            "range_hvac_off": 148,
            "range_hvac_on": 131,
            "charging": False,
            "plugged_in": True,
            "internal_temperature": 9.5,
            "external_temperature": 4.0,
            "hvac_status": False,
            "next_hvac_start": None,
            "next_target_temperature": None,
            "hvac_last_updated": _iso(now),
            "last_updated": _iso(now),
            "climate_supported": True,
            "temperature_adjustable": True,
        }
        self._lock = threading.Lock()

    @property
    def demo(self):
        return True

    def connect(self):
        log.info("Mode démo : simulateur actif, aucune donnée réelle")

    def get_status(self):
        with self._lock:
            return dict(self._state)

    def start_climate(self, temperature):
        with self._lock:
            self._state["hvac_status"] = True
            self._state["next_target_temperature"] = temperature
            self._state["hvac_last_updated"] = _iso(datetime.datetime.now(datetime.timezone.utc))

    def stop_climate(self):
        with self._lock:
            self._state["hvac_status"] = False
            self._state["next_target_temperature"] = None
            self._state["hvac_last_updated"] = _iso(datetime.datetime.now(datetime.timezone.utc))

    def fetch(self):
        with self._lock:
            state = self._state
        if state["hvac_status"]:
            target = state["next_target_temperature"] or 21
            current = state["internal_temperature"] or 10
            if current < target:
                current = min(target, current + 1.5)
            elif current > target:
                current = max(target, current - 1.5)
            with self._lock:
                self._state["internal_temperature"] = round(current, 1)
                self._state["last_updated"] = _iso(
                    datetime.datetime.now(datetime.timezone.utc))

    def refresh(self):
        self.fetch()

    def refresh_hvac(self):
        pass


def create_service(email, password, region, vin):
    if email and password:
        return NissanService(email, password, region, vin)
    return MockNissanService()


__all__ = ["NissanService", "MockNissanService", "NissanAuthError", "create_service"]
