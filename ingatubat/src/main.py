"""IngatUbat - "Dah makan ubat?"

Large-text medication & clinic-appointment reminder for grandparents.
Family sets up the schedule (Mod Keluarga); atuk/nenek just sees what to
take now and taps one big button (Mod Atuk/Nenek).
"""
import os
import threading
import time
from datetime import date, datetime, timedelta
from datetime import time as dtime

import flet as ft

import core
import reminders

# ---- colours (hex strings so they work across Flet versions) -------------
GREEN = "#2E7D32"
GREEN_BG = "#E8F5E9"
RED = "#C62828"
RED_BG = "#FFEBEE"
BLUE = "#1565C0"
BLUE_BG = "#E3F2FD"
GREY = "#616161"
GREY_BG = "#F5F5F5"
CHIP_BG = "#E0E0E0"
WHITE = "#FFFFFF"
BLACK = "#111111"

STORAGE_KEY = "ingatubat_state"


# ---- storage --------------------------------------------------------------
def _data_file():
    """Persistent file on Android/desktop builds; None on web/dev."""
    folder = os.environ.get("FLET_APP_STORAGE_DATA")
    if not folder:
        return None
    try:
        os.makedirs(folder, exist_ok=True)
    except OSError:
        return None
    return os.path.join(folder, "ingatubat.json")


def load_state(page) -> core.State:
    try:
        path = _data_file()
        if path and os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                return core.State.from_json(f.read())
        storage = getattr(page, "client_storage", None)
        if storage is not None:
            raw = storage.get(STORAGE_KEY)
            if isinstance(raw, str) and raw:
                return core.State.from_json(raw)
    except Exception:
        pass
    return core.State()


def save_state(page, state: core.State) -> None:
    raw = state.to_json()
    try:
        path = _data_file()
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(raw)
    except Exception:
        pass
    try:
        storage = getattr(page, "client_storage", None)
        if storage is not None:
            storage.set(STORAGE_KEY, raw)
    except Exception:
        pass


# ---- small UI helpers -----------------------------------------------------
def txt(value, size=18, bold=False, color=BLACK, center=False):
    return ft.Text(
        value,
        size=size,
        weight=ft.FontWeight.BOLD if bold else ft.FontWeight.NORMAL,
        color=color,
        text_align=ft.TextAlign.CENTER if center else ft.TextAlign.LEFT,
    )


def tile(label, on_click, bg=GREEN, fg=WHITE, size=22, expand=False):
    """A big tappable button built from a Container (stable across versions)."""
    return ft.Container(
        content=txt(label, size=size, bold=True, color=fg, center=True),
        bgcolor=bg,
        border_radius=16,
        padding=18,
        on_click=on_click,
        ink=True,
        expand=expand,
    )


def chip(label, selected, on_click, size=17):
    """A pill you can tap to select (one-of or many-of)."""
    return ft.Container(
        content=txt(label, size=size, bold=selected, color=WHITE if selected else BLACK, center=True),
        bgcolor=BLUE if selected else CHIP_BG,
        border_radius=22,
        padding=12,
        on_click=on_click,
        ink=True,
    )


def chip_row(chips):
    return ft.Row(chips, wrap=True, spacing=8, run_spacing=8)


def card(controls, bg=GREY_BG):
    return ft.Container(
        content=ft.Column(controls, spacing=8),
        bgcolor=bg,
        border_radius=16,
        padding=16,
    )


def label_text(value):
    return txt(value, size=18, bold=True)


def number_field_kwargs():
    kb = getattr(ft, "KeyboardType", None)
    return {"keyboard_type": kb.NUMBER} if kb is not None and hasattr(kb, "NUMBER") else {}


def main(page: ft.Page):
    page.title = "IngatUbat"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.padding = 16
    page.scroll = ft.ScrollMode.AUTO

    state = load_state(page)
    ui = {"screen": "elder", "form": None, "confirm": None, "last_min": None}
    rem = reminders.Reminders(page)

    def persist():
        save_state(page, state)

    async def rem_sync():
        await rem.sync(state)
        if ui["screen"] == "family":
            render_family()

    async def rem_test():
        await rem.test()
        if ui["screen"] == "family":
            render_family()

    def refresh_reminders():
        try:
            page.run_task(rem_sync)
        except Exception:
            pass

    def run_reminder_test():
        try:
            page.run_task(rem_test)
        except Exception:
            pass

    def show(controls):
        page.controls.clear()
        page.add(
            ft.Column(
                controls,
                spacing=14,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            )
        )
        page.update()

    # ---- clock & calendar pickers ------------------------------------
    def open_dialog(dlg):
        show_dialog = getattr(page, "show_dialog", None)  # Flet 1.x
        if show_dialog:
            show_dialog(dlg)
            return
        opener = getattr(page, "open", None)  # Flet 0.2x
        if opener:
            opener(dlg)
            return
        page.overlay.append(dlg)
        dlg.open = True
        page.update()

    def form_error(message):
        ui["form"]["error"] = message
        if ui["screen"] == "med_form":
            render_med_form()
        else:
            render_appt_form()

    def open_time_picker(initial_hhmm, on_pick):
        h, m = (int(x) for x in initial_hhmm.split(":"))

        def handler(e):
            value = getattr(e.control, "value", None)
            if value is not None:
                on_pick(f"{value.hour:02d}:{value.minute:02d}")

        try:
            open_dialog(ft.TimePicker(value=dtime(h, m), on_change=handler))
        except Exception as err:
            form_error(f"Jam tidak dapat dibuka: {err}")

    def open_date_picker(initial_iso, on_pick):
        d = date.fromisoformat(initial_iso)
        today = datetime.now()

        def handler(e):
            value = getattr(e.control, "value", None)
            if value is None:
                return
            if isinstance(value, datetime):
                value = value.date()
            on_pick(value.isoformat())

        try:
            open_dialog(
                ft.DatePicker(
                    value=datetime(d.year, d.month, d.day),
                    first_date=datetime(today.year - 1, 1, 1),
                    last_date=datetime(today.year + 3, 12, 31),
                    on_change=handler,
                )
            )
        except Exception as err:
            form_error(f"Kalendar tidak dapat dibuka: {err}")

    # =====================================================================
    # MOD ATUK / NENEK
    # =====================================================================
    def render_elder():
        ui["screen"] = "elder"
        now = datetime.now()
        ui["last_min"] = now.strftime("%H:%M")

        slots = core.build_slots(state, now)
        due = core.current_slots(slots)
        upcoming = core.next_slot(slots)
        taken, total = core.summary_today(state, now)

        controls = [
            txt(core.greeting_ms(now), size=30, bold=True),
            txt(now.strftime("%H:%M"), size=64, bold=True),
            txt(core.format_date_ms(now.date().isoformat()), size=22, color=GREY),
        ]

        if not state.medicines:
            controls.append(
                card(
                    [
                        txt("Belum ada ubat didaftarkan.", size=24, bold=True),
                        txt("Minta ahli keluarga tambah ubat di Mod Keluarga.", size=20),
                    ]
                )
            )

        for slot in due:
            overdue = slot.status == "overdue"
            rows = [
                txt(
                    ("TERLEWAT · " if overdue else "SEKARANG · ") + slot.time,
                    size=22,
                    bold=True,
                    color=RED if overdue else GREEN,
                )
            ]
            for med in slot.pending:
                rows.append(txt(f"💊 {med.name}", size=28, bold=True))
                rows.append(txt(core.med_detail(med), size=22))
            rows.append(
                tile(
                    "✅ DAH MAKAN",
                    lambda e, s=slot: on_taken(s),
                    bg=RED if overdue else GREEN,
                    size=30,
                )
            )
            controls.append(card(rows, bg=RED_BG if overdue else GREEN_BG))

        if state.medicines and not due:
            controls.append(
                card([txt("👍 Tiada ubat perlu dimakan sekarang.", size=24, bold=True)], bg=GREEN_BG)
            )

        if upcoming:
            names = ", ".join(m.name for m in upcoming.pending)
            controls.append(
                card(
                    [
                        txt(f"SETERUSNYA · {upcoming.time}", size=20, bold=True, color=BLUE),
                        txt(names, size=22),
                    ],
                    bg=BLUE_BG,
                )
            )

        appt = core.next_appointment(state, now)
        if appt:
            a, days_left = appt
            when = (
                "HARI INI" if days_left == 0
                else "ESOK" if days_left == 1
                else f"{days_left} hari lagi"
            )
            rows = [
                txt(f"🏥 Temu janji klinik — {when}", size=20, bold=True),
                txt(f"{core.format_date_ms(a.date)}, {a.time}", size=22),
                txt(a.clinic, size=22),
            ]
            if a.checklist:
                ready = sum(1 for item in a.checklist if item in a.done)
                rows.append(txt(f"Bawa bersama ({ready}/{len(a.checklist)} siap):", size=18, bold=True))
                for item in a.checklist:
                    ok = item in a.done
                    rows.append(
                        tile(
                            ("☑ " if ok else "☐ ") + item,
                            lambda e, ap=a, it=item: on_toggle_item(ap, it),
                            bg=GREEN_BG if ok else WHITE,
                            fg=GREEN if ok else BLACK,
                            size=18,
                        )
                    )
            if a.notes:
                rows.append(txt(a.notes, size=18, color=GREY))
            controls.append(card(rows))

        if total:
            controls.append(txt(f"Hari ini: {taken} daripada {total} dos sudah dimakan", size=18, color=GREY))

        controls.append(
            tile("👨‍👩‍👧 Mod Keluarga", lambda e: render_family(), bg=GREY_BG, fg=GREY, size=16)
        )
        show(controls)

    def on_taken(slot):
        core.mark_taken(state, slot, datetime.now())
        persist()
        refresh_reminders()
        render_elder()

    def on_toggle_item(appt, item):
        core.toggle_done(appt, item)
        persist()
        render_elder()

    # =====================================================================
    # MOD KELUARGA
    # =====================================================================
    def render_family():
        ui["screen"] = "family"
        now = datetime.now()
        taken, total = core.summary_today(state, now)

        controls = [
            txt("Mod Keluarga", size=28, bold=True),
            tile("⬅ Kembali ke skrin Atuk/Nenek", lambda e: render_elder(), bg=GREEN, size=18),
        ]
        if total:
            controls.append(card([txt(f"Hari ini: {taken} / {total} dos sudah ditanda dimakan", size=20, bold=True)], bg=GREEN_BG))

        # ---- medicines
        controls.append(txt(f"Ubat ({len(state.medicines)})", size=22, bold=True))
        for med in state.medicines:
            rows = [
                txt(med.name, size=20, bold=True),
                txt(core.med_detail(med), size=16),
                txt("🕗 " + ", ".join(med.times), size=16, color=GREY),
            ]
            if ui["confirm"] == med.id:
                rows.append(txt("Pasti nak padam?", size=16, bold=True, color=RED))
                rows.append(
                    ft.Row(
                        [
                            tile("Ya, padam", lambda e, i=med.id: do_delete_med(i), bg=RED, size=16, expand=True),
                            tile("Batal", lambda e: cancel_confirm(), bg=GREY, size=16, expand=True),
                        ]
                    )
                )
            else:
                rows.append(
                    ft.Row(
                        [
                            tile("Ubah", lambda e, m=med: open_med_form(m), bg=BLUE, size=16, expand=True),
                            tile("Padam", lambda e, i=med.id: ask_confirm(i), bg=RED, size=16, expand=True),
                        ]
                    )
                )
            controls.append(card(rows))

        controls.append(tile("➕ Tambah ubat & dos", lambda e: open_med_form(None), size=20))

        # ---- appointments
        controls.append(txt("Temu janji klinik", size=22, bold=True))
        for appt in sorted(state.appointments, key=lambda a: (a.date, a.time)):
            rows = [
                txt(f"{core.format_date_ms(appt.date)}, {appt.time}", size=18, bold=True),
                txt(appt.clinic, size=16),
            ]
            if appt.checklist:
                ready = sum(1 for item in appt.checklist if item in appt.done)
                rows.append(txt(f"Senarai bawa ({ready}/{len(appt.checklist)} siap): " + ", ".join(appt.checklist), size=14, color=GREY))
            if appt.notes:
                rows.append(txt(appt.notes, size=16, color=GREY))
            if ui["confirm"] == appt.id:
                rows.append(txt("Pasti nak padam?", size=16, bold=True, color=RED))
                rows.append(
                    ft.Row(
                        [
                            tile("Ya, padam", lambda e, i=appt.id: do_delete_appt(i), bg=RED, size=16, expand=True),
                            tile("Batal", lambda e: cancel_confirm(), bg=GREY, size=16, expand=True),
                        ]
                    )
                )
            else:
                rows.append(
                    ft.Row(
                        [
                            tile("Ubah", lambda e, ap=appt: open_appt_form(ap), bg=BLUE, size=16, expand=True),
                            tile("Padam", lambda e, i=appt.id: ask_confirm(i), bg=RED, size=16, expand=True),
                        ]
                    )
                )
            controls.append(card(rows))
        controls.append(tile("➕ Tambah temu janji", lambda e: open_appt_form(None), size=20))

        # ---- demo data
        if not state.medicines and not state.appointments:
            controls.append(tile("Muat data contoh (demo)", lambda e: load_demo(), bg=GREY, size=16))

        # ---- phone reminders status
        reminder_rows = [txt("🔔 Peringatan telefon", size=18, bold=True), txt(rem.status, size=14, color=GREY)]
        if rem.notifier is not None:
            reminder_rows.append(tile("Uji peringatan (15 saat)", lambda e: run_reminder_test(), bg=GREY, size=14))
        controls.append(card(reminder_rows))

        controls.append(
            txt(
                "IngatUbat hanya peringatan berdasarkan maklumat yang dimasukkan keluarga. "
                "Sentiasa ikut arahan doktor atau ahli farmasi.",
                size=13,
                color=GREY,
            )
        )
        show(controls)

    def ask_confirm(item_id):
        ui["confirm"] = item_id
        render_family()

    def cancel_confirm():
        ui["confirm"] = None
        render_family()

    def do_delete_med(med_id):
        core.delete_medicine(state, med_id)
        ui["confirm"] = None
        persist()
        refresh_reminders()
        render_family()

    def do_delete_appt(appt_id):
        core.delete_appointment(state, appt_id)
        ui["confirm"] = None
        persist()
        render_family()

    def load_demo():
        demo = core.demo_state(datetime.now())
        state.medicines = demo.medicines
        state.appointments = demo.appointments
        persist()
        refresh_reminders()
        render_family()

    # ---- medicine form ----------------------------------------------------
    def open_med_form(med):
        qty, unit = core.split_per_dose(med.per_dose) if med else ("1", "biji")
        ui["form"] = {
            "id": med.id if med else None,
            "name": med.name if med else "",
            "qty": qty,
            "unit": unit,
            "custom_qty": qty not in core.qty_choices(unit),
            "meal": med.meal if med else "",
            "notes": med.notes if med else "",
            "times": list(med.times) if med else ["08:00"],
            "error": "",
        }
        render_med_form()

    def render_med_form():
        ui["screen"] = "med_form"
        form = ui["form"]

        def setter(key):
            return lambda e: form.__setitem__(key, e.control.value)

        def set_unit(unit):
            form["unit"] = unit
            choices = core.qty_choices(unit)
            if not form["custom_qty"] and form["qty"] not in choices:
                form["qty"] = choices[min(1, len(choices) - 1)]
            render_med_form()

        def set_qty(value):
            form["qty"] = value
            form["custom_qty"] = False
            render_med_form()

        def use_custom_qty():
            form["custom_qty"] = True
            render_med_form()

        def set_meal(key):
            form["meal"] = key
            render_med_form()

        controls = [
            txt("Tambah / ubah ubat", size=26, bold=True),
            ft.TextField(label="Nama ubat", value=form["name"], on_change=setter("name")),
            label_text("Ukuran"),
            chip_row(
                [chip(u, form["unit"] == u, lambda e, v=u: set_unit(v)) for u in core.UNITS]
            ),
            label_text(f"Berapa banyak setiap kali? ({form['unit']})"),
        ]
        qty_chips = [
            chip(q, (not form["custom_qty"]) and form["qty"] == q, lambda e, v=q: set_qty(v), size=20)
            for q in core.qty_choices(form["unit"])
        ]
        qty_chips.append(chip("✏ Lain-lain", form["custom_qty"], lambda e: use_custom_qty(), size=20))
        controls.append(chip_row(qty_chips))
        if form["custom_qty"]:
            controls.append(
                ft.TextField(
                    label=f"Taip nombor (cth 7.5) — {form['unit']}",
                    value=form["qty"],
                    on_change=setter("qty"),
                    **number_field_kwargs(),
                )
            )

        controls.append(label_text("Waktu makan"))
        controls.append(
            chip_row([chip(label, form["meal"] == key, lambda e, k=key: set_meal(k)) for key, label in core.MEALS])
        )
        controls.append(ft.TextField(label="Nota tambahan (pilihan)", value=form["notes"], on_change=setter("notes")))

        controls.append(label_text("Masa makan (tekan jam untuk ubah)"))
        for i, t in enumerate(form["times"]):
            row = [tile(f"🕗 {t}", lambda e, idx=i: pick_med_time(idx), bg=BLUE, size=24, expand=True)]
            if len(form["times"]) > 1:
                row.append(tile("✖", lambda e, idx=i: remove_time(idx), bg=RED, size=20))
            controls.append(ft.Row(row))

        controls.append(tile("➕ Tambah dos (pilih jam)", lambda e: pick_med_time(None), bg=GREY, size=18))
        controls.append(
            ft.Row(
                [
                    tile("Pagi", lambda e: add_time("08:00"), bg=GREY_BG, fg=GREY, size=14, expand=True),
                    tile("Tengah hari", lambda e: add_time("13:00"), bg=GREY_BG, fg=GREY, size=14, expand=True),
                    tile("Malam", lambda e: add_time("20:00"), bg=GREY_BG, fg=GREY, size=14, expand=True),
                ]
            )
        )

        if form["error"]:
            controls.append(txt(form["error"], size=16, bold=True, color=RED))
        controls.append(tile("💾 Simpan", lambda e: save_med(), size=22))
        controls.append(tile("Batal", lambda e: render_family(), bg=GREY, size=18))
        show(controls)

    def pick_med_time(idx):
        form = ui["form"]
        initial = form["times"][idx] if idx is not None else "12:00"

        def on_pick(hhmm):
            if idx is None:
                form["times"].append(hhmm)
            else:
                form["times"][idx] = hhmm
            form["times"] = sorted(set(form["times"]))
            form["error"] = ""
            render_med_form()

        open_time_picker(initial, on_pick)

    def add_time(value):
        form = ui["form"]
        if value not in form["times"]:
            form["times"].append(value)
            form["times"].sort()
        render_med_form()

    def remove_time(idx):
        form = ui["form"]
        if len(form["times"]) > 1:
            form["times"].pop(idx)
        render_med_form()

    def save_med():
        form = ui["form"]
        name = form["name"].strip()
        if not name:
            form["error"] = "Sila isi nama ubat."
            return render_med_form()
        qty = core.valid_qty(form["qty"])
        if qty is None:
            form["error"] = "Jumlah tidak sah. Pilih satu atau taip nombor, cth 7.5."
            return render_med_form()
        if not form["times"]:
            form["error"] = "Sila pilih sekurang-kurangnya satu masa dos."
            return render_med_form()

        med = core.Medicine(
            id=form["id"] or core.new_id(),
            name=name,
            per_dose=core.make_per_dose(qty, form["unit"]),
            notes=form["notes"].strip(),
            times=sorted(set(form["times"])),
            meal=form["meal"],
        )
        core.upsert_medicine(state, med)
        persist()
        refresh_reminders()
        render_family()

    # ---- appointment form -------------------------------------------------
    def open_appt_form(appt):
        ui["form"] = {
            "id": appt.id if appt else None,
            "date": appt.date if appt else (datetime.now() + timedelta(days=7)).date().isoformat(),
            "time": appt.time if appt else "09:00",
            "clinic": appt.clinic if appt else "",
            "notes": appt.notes if appt else "",
            "checklist": list(appt.checklist) if appt else list(core.CHECKLIST_PRESETS[:2]),
            "done": list(appt.done) if appt else [],
            "custom": "",
            "error": "",
        }
        render_appt_form()

    def render_appt_form():
        ui["screen"] = "appt_form"
        form = ui["form"]

        def setter(key):
            return lambda e: form.__setitem__(key, e.control.value)

        def pick_date():
            def on_pick(iso):
                form["date"] = iso
                form["error"] = ""
                render_appt_form()

            open_date_picker(form["date"], on_pick)

        def pick_time():
            def on_pick(hhmm):
                form["time"] = hhmm
                form["error"] = ""
                render_appt_form()

            open_time_picker(form["time"], on_pick)

        def toggle_item(item):
            if item in form["checklist"]:
                form["checklist"].remove(item)
            else:
                form["checklist"].append(item)
            render_appt_form()

        def add_custom():
            item = form["custom"].strip()
            if item and item not in form["checklist"]:
                form["checklist"].append(item)
            form["custom"] = ""
            render_appt_form()

        options = list(core.CHECKLIST_PRESETS) + [i for i in form["checklist"] if i not in core.CHECKLIST_PRESETS]

        controls = [
            txt("Temu janji klinik", size=26, bold=True),
            label_text("Tarikh (tekan untuk buka kalendar)"),
            tile(
                f"📅 {core.format_date_ms(form['date'])} {form['date'][:4]}",
                lambda e: pick_date(),
                bg=BLUE,
                size=22,
            ),
            label_text("Masa (tekan untuk buka jam)"),
            tile(f"🕘 {form['time']}", lambda e: pick_time(), bg=BLUE, size=24),
            ft.TextField(label="Klinik / hospital", value=form["clinic"], on_change=setter("clinic")),
            label_text("Senarai untuk dibawa (pilih)"),
            chip_row([chip(item, item in form["checklist"], lambda e, it=item: toggle_item(it), size=16) for item in options]),
            ft.TextField(label="Tambah benda lain", value=form["custom"], on_change=setter("custom")),
            tile("➕ Tambah ke senarai", lambda e: add_custom(), bg=GREY, size=16),
        ]
        if form["error"]:
            controls.append(txt(form["error"], size=16, bold=True, color=RED))
        controls.append(tile("💾 Simpan", lambda e: save_appt(), size=22))
        controls.append(tile("Batal", lambda e: render_family(), bg=GREY, size=18))
        show(controls)

    def save_appt():
        form = ui["form"]
        clinic = form["clinic"].strip()
        if not clinic:
            form["error"] = "Sila isi nama klinik."
            return render_appt_form()
        # keep the order of the preset list first, then custom items
        chosen = [i for i in core.CHECKLIST_PRESETS if i in form["checklist"]]
        chosen += [i for i in form["checklist"] if i not in core.CHECKLIST_PRESETS]
        core.upsert_appointment(
            state,
            core.Appointment(
                id=form["id"] or core.new_id(),
                date=form["date"],
                time=form["time"],
                clinic=clinic,
                notes=form["notes"].strip(),
                checklist=chosen,
                done=[i for i in form["done"] if i in chosen],
            ),
        )
        persist()
        render_family()

    # =====================================================================
    # auto-refresh the elder screen when the minute changes
    # =====================================================================
    def ticker():
        while True:
            time.sleep(20)
            try:
                if ui["screen"] == "elder" and ui["last_min"] != datetime.now().strftime("%H:%M"):
                    render_elder()
            except Exception:
                pass

    try:
        threading.Thread(target=ticker, daemon=True).start()
    except Exception:
        pass  # e.g. browsers without thread support: screen refreshes on tap

    # First run (nothing saved) -> go straight to family setup.
    if state.medicines or state.appointments:
        render_elder()
    else:
        render_family()
    refresh_reminders()


if __name__ == "__main__":
    runner = getattr(ft, "run", None)
    if runner:
        runner(main)
    else:
        ft.app(target=main)
