"""Laufzeitschicht – Gastmodus.

Teil von :class:`~.runtime.HauswachtRuntime` (aufgeteilt in Optimierung Punkt 5).
"""

from __future__ import annotations

from datetime import datetime

from homeassistant.core import callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.event import (
    async_track_point_in_utc_time,
)
from homeassistant.util import dt as dt_util

from .const import (
    DOMAIN,
)
from .core.away_proof import SIM_REAL
from .core.notify_events import NotifyEvent
from .core.state_machine import (
    AlarmState,
    SetTestMode,
)
from .core.texts import tr
from .runtime_common import GUEST_UNTIL_OFF


class GuestMixin:
    """Gastmodus."""

    # --- Gastmodus ---------------------------------------------------------------

    @property
    def guest_active(self) -> bool:
        """Gastmodus an: Hauswacht schaltet diesen Bereich nicht automatisch scharf."""
        if self.guest_until is None:
            return False
        return self.guest_until == GUEST_UNTIL_OFF or self.guest_until > (
            dt_util.utcnow().timestamp()
        )

    @property
    def guest_ends_at(self) -> datetime | None:
        if not self.guest_active or self.guest_until in (None, GUEST_UNTIL_OFF):
            return None
        return dt_util.utc_from_timestamp(self.guest_until)

    @callback
    def set_guest_mode(
        self, enabled: bool, *, until: datetime | None = None, by: str | None = None
    ) -> None:
        """Gastmodus ein (bis ``until`` bzw. bis zum Ausschalten) oder aus."""
        if enabled and until is not None and until <= dt_util.utcnow():
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="guest_until_past"
            )
        was = self.guest_active
        self.guest_until = (
            (until.timestamp() if until is not None else GUEST_UNTIL_OFF) if enabled else None
        )
        self._schedule_guest_end()
        self._guest_changed(was, by=by)

    def _schedule_guest_end(self) -> None:
        if self._unsub_guest is not None:
            self._unsub_guest()
            self._unsub_guest = None
        ends = self.guest_ends_at
        if ends is None:
            return

        @callback
        def _end(_now: datetime) -> None:
            self._unsub_guest = None
            self.guest_until = None
            self._guest_changed(True, by=None)

        self._unsub_guest = async_track_point_in_utc_time(self.hass, _end, ends)

    def _guest_changed(self, was: bool, *, by: str | None) -> None:
        now = self.guest_active
        self._save_soon()
        self._notify()
        if self.main is not self:
            self.main._notify()
        if was == now and not now:
            return
        ends = self.guest_ends_at
        self.fire_event(
            {
                "type": "GuestMode",
                "area": self.area_id,
                "on": now,
                "until": ends.isoformat() if ends else None,
                "by": by,
            },
        )
        until = (
            dt_util.as_local(ends).strftime("%d.%m. %H:%M")
            if ends
            else tr(self.lang, "guest_until_off")
        )
        if now:
            text = tr(self.lang, "guest_on", area=self.area_name, until=until)
        else:
            text = tr(self.lang, "guest_off", area=self.area_name)
        if by:
            text += f" ({by})"
        self.notifier.notify(
            NotifyEvent.AUTOMATION, tr(self.lang, "guest_title"), text, test_mode=self.ctx.test_mode
        )

    @callback
    def set_test_mode(self, enabled: bool) -> None:
        """Testmodus gilt für alle Bereiche; umschalten nur, wenn alle unscharf sind."""
        if self.main is not self:
            self.main.set_test_mode(enabled)
            return
        for area in self.areas.values():
            if area.ctx.state is not AlarmState.DISARMED:
                area._raise_for_rejection(area._dispatch(SetTestMode(enabled=enabled)))
        for area in self.areas.values():
            area._raise_for_rejection(area._dispatch(SetTestMode(enabled=enabled)))
        if not self.ctx.test_mode and self._simulated:
            self._simulated.clear()  # ohne Testmodus gelten wieder nur echte Zustände
            for area in self.areas.values():
                area._notify()
        if not self.ctx.test_mode and self._presence_sim:
            people = list(self._presence_sim)
            self._presence_sim.clear()  # Anwesenheit wieder echt
            for area in self.areas.values():
                for person in people:
                    area.automation.presence_simulated_changed(person, SIM_REAL)
                area._notify()
