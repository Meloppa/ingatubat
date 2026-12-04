"""Phone reminders via the flet-android-notifications package.

Every call is wrapped so a missing package, a desktop/web run or a native
failure can never crash the app: the problem shows up as a status line on
the family screen instead.
"""
from __future__ import annotations

import inspect
from datetime import datetime, timedelta

import core

try:
    import flet_android_notifications as _fan
except Exception:  # not installed / not Android
    _fan = None

CHANNEL_ID = "ingatubat_doses"
CHANNEL_NAME = "Peringatan ubat"
TEST_ID = 99999


async def _maybe(result):
    """Await the result if the plugin method is async, else return it as is."""
    if inspect.isawaitable(result):
        return await result
    return result


class Reminders:
    def __init__(self, page):
        self.notifier = None
        self.status = "Peringatan telefon belum diaktifkan dalam versi ini."
        self._busy = False
        self._again = False
        self._asked = False
        if _fan is None:
            return
        try:
            notifier = _fan.FletAndroidNotifications()
            services = getattr(page, "services", None)
            if services is not None:
                services.append(notifier)
            else:
                page.overlay.append(notifier)
            page.update()
            self.notifier = notifier
            self.status = "Peringatan belum dijadualkan."
        except Exception as err:
            self.status = f"Peringatan tidak dapat dimulakan: {err}"

    def _schedule_kwargs(self):
        return dict(channel_id=CHANNEL_ID, channel_name=CHANNEL_NAME, importance="high")

    async def sync(self, state):
        """Replace all pending dose reminders with the plan for the next 7 days."""
        if self.notifier is None:
            return
        if self._busy:
            self._again = True  # run once more after the current pass
            return
        self._busy = True
        try:
            while True:
                self._again = False
                await self._sync_once(state)
                if not self._again:
                    break
        finally:
            self._busy = False

    async def _sync_once(self, state):
        n = self.notifier
        try:
            if not self._asked:
                self._asked = True
                await _maybe(n.request_permissions())
            enabled = await _maybe(n.are_notifications_enabled())
            if enabled is False:
                self.status = (
                    "Notifikasi dimatikan. Buka Tetapan Android > Apl > IngatUbat "
                    "> Notifikasi dan hidupkan."
                )
                return

            pending = await _maybe(n.get_pending_notifications()) or []
            for item in pending:
                nid = item.get("id") if isinstance(item, dict) else None
                if nid is not None and int(nid) != TEST_ID:
                    await _maybe(n.cancel(int(nid)))

            plan = core.plan_reminders(state, datetime.now())
            for r in plan:
                await _maybe(
                    n.schedule_notification(
                        r.id,
                        r.title,
                        r.body,
                        r.when.astimezone(),  # naive local time -> aware, device time zone
                        payload="dose",
                        **self._schedule_kwargs(),
                    )
                )
            self.status = f"Peringatan aktif: {len(plan)} dijadualkan (7 hari akan datang)."
        except Exception as err:
            self.status = f"Peringatan gagal: {err}"

    async def test(self):
        """Schedule a test notification 15 seconds from now."""
        if self.notifier is None:
            return
        try:
            if not self._asked:
                self._asked = True
                await _maybe(self.notifier.request_permissions())
            await _maybe(
                self.notifier.schedule_notification(
                    TEST_ID,
                    "Ujian IngatUbat",
                    "Jika anda nampak ini, peringatan berfungsi. 👍",
                    (datetime.now() + timedelta(seconds=15)).astimezone(),
                    **self._schedule_kwargs(),
                )
            )
            self.status = "Ujian dijadualkan. Tutup skrin dan tunggu 15 saat."
        except Exception as err:
            self.status = f"Ujian gagal: {err}"
