"""IngatUbat core logic: data model, schedule maths, JSON storage.

No UI code lives here, so it can be unit-tested without Flet.
"""
from __future__ import annotations

import json
import re
import uuid
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta

DUE_EARLY_MIN = 30   # a dose slot counts as "sekarang" this many minutes early
OVERDUE_MIN = 90     # ...and as "terlewat" after this many minutes late

MONTHS_MS = ["Januari", "Februari", "Mac", "April", "Mei", "Jun", "Julai",
             "Ogos", "September", "Oktober", "November", "Disember"]
DAYS_MS = ["Isnin", "Selasa", "Rabu", "Khamis", "Jumaat", "Sabtu", "Ahad"]

# ---- choices used by the medicine / appointment forms
UNITS = ["biji", "kapsul", "ml", "sudu teh", "sudu besar", "titis"]
_QTY_BY_UNIT = {
    "ml": ["2.5", "5", "10", "15"],
    "titis": ["1", "2", "3", "5"],
    "sudu teh": ["½", "1", "2"],
    "sudu besar": ["½", "1", "2"],
}
_QTY_DEFAULT = ["½", "1", "2", "3", "4"]
MEALS = [
    ("sebelum", "Sebelum makan"),
    ("selepas", "Selepas makan"),
    ("semasa", "Semasa makan"),
    ("", "Tidak kira"),
]
MEAL_TEXT = {"sebelum": "sebelum makan", "selepas": "selepas makan", "semasa": "semasa makan", "": ""}
CHECKLIST_PRESETS = [
    "Buku rekod / temu janji",
    "Semua ubat yang sedang dimakan",
    "Kad pengenalan",
    "Surat rujukan / kad klinik",
    "Keputusan ujian / laporan lama",
    "Puasa (jangan makan & minum)",
]


def qty_choices(unit: str) -> list[str]:
    return list(_QTY_BY_UNIT.get(unit, _QTY_DEFAULT))


def valid_qty(text: str) -> str | None:
    """'½', '2', '7,5' -> '½', '2', '7.5'. None if not a positive number."""
    s = (text or "").strip().replace(",", ".")
    if s == "½":
        return s
    if re.fullmatch(r"\d+(\.\d+)?", s) and float(s) > 0:
        return s
    return None


def make_per_dose(qty: str, unit: str) -> str:
    return f"{qty} {unit}"


def split_per_dose(text: str) -> tuple[str, str]:
    """'2 biji' -> ('2', 'biji'). Unknown shapes fall back to ('1', 'biji')."""
    m = re.fullmatch(r"\s*(½|\d+(?:[.,]\d+)?)\s*(.*?)\s*", text or "")
    if not m:
        return "1", "biji"
    unit = m.group(2).lower()
    return m.group(1).replace(",", "."), (unit if unit in UNITS else "biji")


def new_id() -> str:
    return uuid.uuid4().hex[:8]


def parse_hhmm(text: str) -> str | None:
    """'8:00', '08.00', '0800' -> '08:00'. Returns None if invalid."""
    s = (text or "").strip().replace(".", ":")
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", s) or re.fullmatch(r"(\d{2})(\d{2})", s)
    if not m:
        return None
    h, mi = int(m.group(1)), int(m.group(2))
    if not (0 <= h <= 23 and 0 <= mi <= 59):
        return None
    return f"{h:02d}:{mi:02d}"


def parse_date(text: str) -> str | None:
    """'2026-12-09' -> '2026-12-09'. Returns None if invalid."""
    try:
        return datetime.strptime((text or "").strip(), "%Y-%m-%d").date().isoformat()
    except ValueError:
        return None


@dataclass
class Medicine:
    id: str
    name: str
    per_dose: str = "1 biji"
    notes: str = ""
    times: list[str] = field(default_factory=list)  # ["08:00", "20:00"]
    meal: str = ""     # "sebelum" | "selepas" | "semasa" | "" (not specified)


def med_detail(med: Medicine) -> str:
    """'1 biji — selepas makan, nota' for the big-text screens."""
    extras = ", ".join(x for x in (MEAL_TEXT.get(med.meal, ""), med.notes) if x)
    return med.per_dose + (f" — {extras}" if extras else "")


@dataclass
class Appointment:
    id: str
    date: str          # YYYY-MM-DD
    time: str          # HH:MM
    clinic: str
    notes: str = ""
    checklist: list[str] = field(default_factory=list)  # things to bring
    done: list[str] = field(default_factory=list)       # checklist items ticked


@dataclass
class State:
    medicines: list[Medicine] = field(default_factory=list)
    appointments: list[Appointment] = field(default_factory=list)
    log: dict[str, str] = field(default_factory=dict)  # "date|med_id|HH:MM" -> taken-at
    elder_name: str = ""                               # shown in the greeting, e.g. "Nenek Aisyah"

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False)

    @staticmethod
    def from_json(raw: str) -> "State":
        d = json.loads(raw)
        return State(
            medicines=[Medicine(**m) for m in d.get("medicines", [])],
            appointments=[Appointment(**a) for a in d.get("appointments", [])],
            log=dict(d.get("log", {})),
            elder_name=d.get("elder_name", ""),
        )


# ---------------------------------------------------------------- medicines

def upsert_medicine(state: State, med: Medicine) -> None:
    for i, existing in enumerate(state.medicines):
        if existing.id == med.id:
            state.medicines[i] = med
            return
    state.medicines.append(med)


def delete_medicine(state: State, med_id: str) -> None:
    state.medicines = [m for m in state.medicines if m.id != med_id]


def upsert_appointment(state: State, appt: Appointment) -> None:
    for i, existing in enumerate(state.appointments):
        if existing.id == appt.id:
            state.appointments[i] = appt
            return
    state.appointments.append(appt)


def delete_appointment(state: State, appt_id: str) -> None:
    state.appointments = [a for a in state.appointments if a.id != appt_id]


def toggle_done(appt: Appointment, item: str) -> None:
    """Tick / untick one 'things to bring' item."""
    if item not in appt.checklist:
        return
    if item in appt.done:
        appt.done.remove(item)
    else:
        appt.done.append(item)


# -------------------------------------------------------------------- slots

@dataclass
class Slot:
    time: str                                   # "08:00"
    meds: list[Medicine]                        # everything scheduled at this time
    pending: list[Medicine]                     # not yet marked as taken today
    status: str                                 # done | upcoming | due | overdue


def log_key(day: date, med_id: str, time: str) -> str:
    return f"{day.isoformat()}|{med_id}|{time}"


def build_slots(state: State, now: datetime) -> list[Slot]:
    by_time: dict[str, list[Medicine]] = {}
    for med in state.medicines:
        for t in med.times:
            by_time.setdefault(t, []).append(med)

    slots: list[Slot] = []
    for t in sorted(by_time):
        meds = by_time[t]
        pending = [m for m in meds if log_key(now.date(), m.id, t) not in state.log]
        if not pending:
            status = "done"
        else:
            h, mi = (int(x) for x in t.split(":"))
            slot_dt = now.replace(hour=h, minute=mi, second=0, microsecond=0)
            late_min = (now - slot_dt).total_seconds() / 60
            if late_min < -DUE_EARLY_MIN:
                status = "upcoming"
            elif late_min <= OVERDUE_MIN:
                status = "due"
            else:
                status = "overdue"
        slots.append(Slot(time=t, meds=meds, pending=pending, status=status))
    return slots


def current_slots(slots: list[Slot]) -> list[Slot]:
    return [s for s in slots if s.status in ("due", "overdue")]


def next_slot(slots: list[Slot]) -> Slot | None:
    for s in slots:
        if s.status == "upcoming":
            return s
    return None


def mark_taken(state: State, slot: Slot, now: datetime) -> None:
    stamp = now.isoformat(timespec="minutes")
    for med in slot.pending:
        state.log[log_key(now.date(), med.id, slot.time)] = stamp


def summary_today(state: State, now: datetime) -> tuple[int, int]:
    """(doses taken today, doses scheduled today)"""
    total = sum(len(m.times) for m in state.medicines)
    taken = sum(
        1
        for m in state.medicines
        for t in m.times
        if log_key(now.date(), m.id, t) in state.log
    )
    return taken, total


# ---------------------------------------------------------------- reminders

@dataclass
class Reminder:
    id: int            # stable per (day offset, time) so rescheduling overwrites
    when: datetime     # naive local time
    title: str
    body: str


def plan_reminders(state: State, now: datetime, days: int = 7) -> list[Reminder]:
    """One reminder per dose time per day for the next `days` days.

    Past times are skipped, and so are doses already ticked off today.
    ID = day_offset * 10000 + HHMM, which is unique and fits in 32 bits.
    """
    by_time: dict[str, list[Medicine]] = {}
    for med in state.medicines:
        for t in med.times:
            by_time.setdefault(t, []).append(med)

    plan: list[Reminder] = []
    for offset in range(days):
        day = now.date() + timedelta(days=offset)
        for t in sorted(by_time):
            h, mi = (int(x) for x in t.split(":"))
            when = datetime(day.year, day.month, day.day, h, mi)
            if when <= now:
                continue
            meds = by_time[t]
            if offset == 0:
                meds = [m for m in meds if log_key(day, m.id, t) not in state.log]
            if not meds:
                continue
            body = ", ".join(f"{m.name} ({med_detail(m)})" for m in meds)
            plan.append(Reminder(offset * 10000 + h * 100 + mi, when, f"Masa makan ubat · {t}", body))
    return plan


# ------------------------------------------------------------- appointments

def next_appointment(state: State, now: datetime) -> tuple[Appointment, int] | None:
    """Earliest appointment today or later, with whole days left."""
    upcoming = [a for a in state.appointments if a.date >= now.date().isoformat()]
    if not upcoming:
        return None
    appt = min(upcoming, key=lambda a: (a.date, a.time))
    days_left = (date.fromisoformat(appt.date) - now.date()).days
    return appt, days_left


def format_date_ms(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{DAYS_MS[d.weekday()]}, {d.day} {MONTHS_MS[d.month - 1]}"


def greeting_ms(now: datetime) -> str:
    h = now.hour
    if h < 12:
        return "Selamat pagi"
    if h < 14:
        return "Selamat tengah hari"
    if h < 19:
        return "Selamat petang"
    return "Selamat malam"


# --------------------------------------------------------------------- demo

def demo_state(now: datetime) -> State:
    """Sample data for judges / first-run. Names are placeholders, not advice."""
    meds = [
        Medicine(new_id(), "Ubat Contoh A", "1 biji", "", ["08:00", "20:00"], "selepas"),
        Medicine(new_id(), "Ubat Contoh B", "2 biji", "", ["08:00"], "sebelum"),
        Medicine(new_id(), "Sirap Contoh", "5 ml", "", ["13:00"], ""),
    ]
    appt = Appointment(
        new_id(),
        (now.date() + timedelta(days=3)).isoformat(),
        "09:30",
        "Klinik Contoh",
        "",
        ["Buku rekod / temu janji", "Semua ubat yang sedang dimakan", "Kad pengenalan"],
        [],
    )
    return State(medicines=meds, appointments=[appt])