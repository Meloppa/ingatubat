"""IngatUbat - "Dah makan ubat?"

Large-text medication & clinic-appointment reminder for grandparents.
Tabs: Hari ini (today) | Ubat (medicines) | Temu janji (appointments) | Keluarga (setup).
The family sets everything up once in "Keluarga"; atuk/nenek mostly lives on
"Hari ini" and taps one big button.
"""
import base64
import os
import threading
import time
from datetime import date, datetime, timedelta
from datetime import time as dtime

import flet as ft

import art
import core
import reminders

# ---- palette: soft lavender / mint, white cards, near-black pill buttons ---
INK = "#16161A"
BLACK = INK
GREY = "#6B6B76"
WHITE = "#FFFFFF"
BG = "#F7F5FF"
ACCENT = "#6C4DFF"      # purple
TEAL = "#0F8F6F"        # green accent for the date
BLUE = ACCENT
BLUE_BG = "#EEE9FF"
GREEN = "#1F8F5F"
GREEN_BG = "#DDF1E4"
RED = "#D14343"
RED_BG = "#FFE9E9"
GREY_BG = "#EFECF8"
CHIP_BG = "#ECE8F8"
PASTELS = ["#FADADD", "#DDF1E4", "#E5DDFB", "#D7EAFB", "#FDE8D0"]

STORAGE_KEY = "ingatubat_state"


def _soft_shadow():
    try:
        return [ft.BoxShadow(spread_radius=0, blur_radius=18, color="#1F6C4DFF", offset=ft.Offset(0, 6))]
    except Exception:
        return None


def _soft_gradient():
    try:
        return ft.LinearGradient(
            begin=ft.Alignment(0, -1),
            end=ft.Alignment(0, 1),
            colors=["#DDD3FF", "#E8F6EF", "#F7F5FF"],
        )
    except Exception:
        return None


SHADOW = _soft_shadow()
GRADIENT = _soft_gradient()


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
def txt(value, size=18, bold=False, color=INK, center=False):
    return ft.Text(
        value,
        size=size,
        weight=ft.FontWeight.BOLD if bold else ft.FontWeight.NORMAL,
        color=color,
        text_align=ft.TextAlign.CENTER if center else ft.TextAlign.LEFT,
    )


_ICONS = getattr(ft, "Icons", None) or getattr(ft, "icons", None)


def ico(name, size=22, color=INK):
    """A Material icon by name; falls back to a dot if this Flet lacks it."""
    code = getattr(_ICONS, name, None) if _ICONS is not None else None
    if code is None:
        return txt("•", size=size, color=color)
    return ft.Icon(code, size=size, color=color)


def label_row(icon_name, text, size=18, bold=False, color=INK, icon_color=None):
    """Icon + text on one line; the text wraps instead of overflowing."""
    return ft.Row(
        [ico(icon_name, size + 4, icon_color or color), ft.Container(content=txt(text, size=size, bold=bold, color=color), expand=True)],
        spacing=8,
    )


def tile(label, on_click, bg=INK, fg=WHITE, size=22, expand=False, icon=None):
    """A big pill-shaped button (a Container, stable across Flet versions)."""
    if icon and label:
        content = ft.Row(
            [ico(icon, size + 4, fg), txt(label, size=size, bold=True, color=fg)],
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=8,
        )
    elif icon:
        content = ft.Row([ico(icon, size + 4, fg)], alignment=ft.MainAxisAlignment.CENTER)
    else:
        content = txt(label, size=size, bold=True, color=fg, center=True)
    return ft.Container(
        content=content,
        bgcolor=bg,
        border_radius=30,
        padding=18,
        on_click=on_click,
        ink=True,
        expand=expand,
    )


def chip(label, selected, on_click, size=17):
    """A pill you can tap to select (one-of or many-of)."""
    return ft.Container(
        content=txt(label, size=size, bold=selected, color=WHITE if selected else INK, center=True),
        bgcolor=ACCENT if selected else CHIP_BG,
        border_radius=22,
        padding=12,
        on_click=on_click,
        ink=True,
    )


def chip_row(chips):
    return ft.Row(chips, wrap=True, spacing=8, run_spacing=8)


def card(controls, bg=WHITE):
    return ft.Container(
        content=ft.Column(controls, spacing=8),
        bgcolor=bg,
        border_radius=28,
        padding=18,
        shadow=SHADOW,
    )


def label_text(value):
    return txt(value, size=18, bold=True)


def heading(first, second):
    """Two-tone page title, e.g. 'Ubat' + 'anda'."""
    return ft.Row(
        [txt(first, size=36, bold=True), txt(second, size=36, bold=True, color=ACCENT)],
        spacing=8,
        wrap=True,
    )


def top_spacer():
    return ft.Container(height=18)


TINTS = ["#FDEFF2", "#EAF7F0", "#F1ECFD", "#EAF4FD", "#FEF3E6"]   # soft backgrounds, same order as the art colours
SHAPE_BY_UNIT = {"biji": "tablet", "kapsul": "capsule", "ml": "bottle", "sudu teh": "bottle", "sudu besar": "bottle", "titis": "dropper"}


def _image_takes_src_base64():
    """Flet 0.x has Image(src_base64=...); Flet 1.x takes the image bytes in `src`."""
    try:
        fields = getattr(ft.Image, "__dataclass_fields__", None)
        if isinstance(fields, dict):
            return "src_base64" in fields
        return hasattr(ft.Image, "src_base64")
    except Exception:
        return False


_OLD_IMAGE_API = _image_takes_src_base64()


def art_image(b64, size):
    source = {"src_base64": b64} if _OLD_IMAGE_API else {"src": base64.b64decode(b64)}
    return ft.Image(width=size, height=size, **source)


def pill_icon(index, shape, size=56):
    """Round soft-tinted badge with the medicine picture inside."""
    pictures = art.ART.get(shape) or art.ART["tablet"]
    return ft.Container(
        content=art_image(pictures[index % len(pictures)], int(size * 0.82)),
        width=size,
        height=size,
        border_radius=size // 2,
        bgcolor=TINTS[index % len(TINTS)],
        alignment=ft.Alignment(0, 0),
    )


def time_pill(text):
    return ft.Container(
        content=txt(text, size=20, bold=True),
        bgcolor=WHITE,
        border_radius=22,
        padding=10,
        shadow=SHADOW,
    )


def circle_button(icon_name, on_click):
    return ft.Container(
        content=ico(icon_name, 24),
        width=52,
        height=52,
        border_radius=26,
        bgcolor=WHITE,
        alignment=ft.Alignment(0, 0),
        on_click=on_click,
        ink=True,
        shadow=SHADOW,
    )


def number_field_kwargs():
    kb = getattr(ft, "KeyboardType", None)
    return {"keyboard_type": kb.NUMBER} if kb is not None and hasattr(kb, "NUMBER") else {}


def main(page: ft.Page):
    page.title = "IngatUbat"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.padding = 0
    page.bgcolor = BG

    state = load_state(page)
    ui = {"screen": "home", "form": None, "confirm": None, "last_min": None}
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

    def med_art(med, size):
        """Picture for a medicine: shape follows its unit, colour follows its position in the list."""
        index = next((i for i, m in enumerate(state.medicines) if m.id == med.id), 0)
        unit = core.split_per_dose(med.per_dose)[1]
        return pill_icon(index, SHAPE_BY_UNIT.get(unit, "tablet"), size)

    # ---- page shell: gradient background + scrolling body + bottom bar ----
    def nav_bar(active):
        items = [
            ("home", "HOME_ROUNDED", "Hari ini", lambda: render_home()),
            ("meds", "MEDICATION_ROUNDED", "Ubat", lambda: render_meds()),
            ("appts", "LOCAL_HOSPITAL_ROUNDED", "Temu janji", lambda: render_appts()),
            ("family", "FAMILY_RESTROOM_ROUNDED", "Keluarga", lambda: render_family()),
        ]
        cells = []
        for key, icon, label, go in items:
            selected = key == active
            cells.append(
                ft.Container(
                    content=ft.Column(
                        [
                            ico(icon, 26, WHITE if selected else GREY),
                            txt(label, size=13, bold=selected, color=WHITE if selected else GREY, center=True),
                        ],
                        spacing=2,
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    bgcolor=INK if selected else None,
                    border_radius=26,
                    padding=10,
                    expand=True,
                    on_click=lambda e, f=go: f(),
                    ink=True,
                )
            )
        return ft.Container(
            content=ft.Row(cells, spacing=6),
            bgcolor=WHITE,
            border_radius=34,
            padding=8,
            margin=12,
            shadow=SHADOW,
        )

    def show(controls, tab=None):
        body = ft.Container(
            content=ft.Column(
                controls,
                spacing=14,
                scroll=ft.ScrollMode.AUTO,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                expand=True,
            ),
            padding=16,
            expand=True,
            bgcolor=BG,
            gradient=GRADIENT,
        )
        parts = [body]
        if tab:
            parts.append(nav_bar(tab))
        page.controls.clear()
        page.add(ft.Column(parts, spacing=0, expand=True))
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
            if hasattr(value, "hour"):  # a datetime -> keep only the date part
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
    # TAB 1: HARI INI
    # =====================================================================
    def mini_card(icon_name, title, big, sub, on_click):
        return ft.Container(
            content=ft.Column(
                [label_row(icon_name, title, size=16, bold=True, color=GREY, icon_color=ACCENT), txt(big, size=30, bold=True), txt(sub, size=16, color=GREY)],
                spacing=6,
            ),
            bgcolor=WHITE,
            border_radius=28,
            padding=16,
            shadow=SHADOW,
            expand=True,
            height=190,
            on_click=on_click,
            ink=True,
        )

    def render_home():
        ui["screen"] = "home"
        now = datetime.now()
        ui["last_min"] = now.strftime("%H:%M")

        slots = core.build_slots(state, now)
        due = core.current_slots(slots)
        upcoming = core.next_slot(slots)
        taken, total = core.summary_today(state, now)

        day_name, day_rest = core.format_date_ms(now.date().isoformat()).split(", ", 1)
        name = state.elder_name.strip()
        hello = core.greeting_ms(now) + (f", {name}" if name else "") + "!"

        controls = [
            top_spacer(),
            ft.Row(
                [
                    ft.Container(
                        content=ico("ELDERLY_ROUNDED", 32, ACCENT),
                        width=56,
                        height=56,
                        border_radius=28,
                        bgcolor="#E5DDFB",
                        alignment=ft.Alignment(0, 0),
                    ),
                    time_pill(now.strftime("%H:%M")),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            txt(hello, size=22, color=GREY),
            ft.Row(
                [txt(day_name + ",", size=34, bold=True), txt(day_rest, size=34, bold=True, color=TEAL)],
                spacing=8,
                wrap=True,
            ),
        ]

        if not state.medicines:
            controls.append(
                card(
                    [
                        txt("Belum ada ubat didaftarkan.", size=24, bold=True),
                        txt("Minta ahli keluarga tambah ubat di tab Keluarga.", size=20, color=GREY),
                        tile("Pergi ke Keluarga", lambda e: render_family(), size=20),
                    ]
                )
            )

        for slot in due:
            overdue = slot.status == "overdue"
            rows = [
                ft.Row(
                    [
                        txt("TERLEWAT" if overdue else "Masa makan ubat", size=20, bold=True, color=RED if overdue else ACCENT),
                        time_pill(slot.time),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                )
            ]
            for med in slot.pending:
                rows.append(
                    ft.Row(
                        [
                            med_art(med, 60),
                            ft.Column(
                                [txt(med.name, size=26, bold=True), txt(core.med_detail(med), size=19, color=GREY)],
                                spacing=2,
                                expand=True,
                            ),
                        ],
                        spacing=12,
                    )
                )
            rows.append(tile("Dah makan", lambda e, s=slot: on_taken(s), bg=RED if overdue else INK, size=26, icon="CHECK_CIRCLE_ROUNDED"))
            controls.append(card(rows, bg=RED_BG if overdue else WHITE))

        if state.medicines:
            controls.append(txt("Hari ini", size=24, bold=True))
            if upcoming:
                names = ", ".join(m.name for m in upcoming.pending)
                left = mini_card("ALARM_ROUNDED", "Ubat seterusnya", upcoming.time, names, lambda e: render_meds())
            elif due:
                left = mini_card("ALARM_ROUNDED", "Ubat seterusnya", "—", "Tiada lagi selepas ini", lambda e: render_meds())
            else:
                left = mini_card("ALARM_ROUNDED", "Ubat seterusnya", "Siap", "Semua ubat hari ini sudah dimakan", lambda e: render_meds())

            appt = core.next_appointment(state, now)
            if appt:
                a, days_left = appt
                big = "Hari ini" if days_left == 0 else "Esok" if days_left == 1 else f"{days_left} hari"
                sub = f"{a.clinic}\n{core.format_date_ms(a.date)}, {a.time}"
                right = mini_card("LOCAL_HOSPITAL_ROUNDED", "Temu janji", big, sub, lambda e: render_appts())
            else:
                right = mini_card("LOCAL_HOSPITAL_ROUNDED", "Temu janji", "—", "Tiada temu janji", lambda e: render_appts())
            controls.append(ft.Row([left, right], spacing=12))

        if total:
            controls.append(txt(f"{taken} daripada {total} dos sudah dimakan hari ini", size=18, color=GREY, center=True))

        show(controls, "home")

    def on_taken(slot):
        core.mark_taken(state, slot, datetime.now())
        persist()
        refresh_reminders()
        render_home()

    # =====================================================================
    # TAB 2: UBAT
    # =====================================================================
    def med_card(med):
        return ft.Container(
            content=ft.Column(
                [
                    med_art(med, 84),
                    txt(med.name, size=21, bold=True, center=True),
                    txt(f"{len(med.times)} kali sehari", size=15, color=GREY, center=True),
                ],
                spacing=6,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            bgcolor=WHITE,
            border_radius=28,
            padding=16,
            shadow=SHADOW,
            expand=True,
            on_click=lambda e, i=med.id: render_med_detail(i),
            ink=True,
        )

    def render_meds():
        ui["screen"] = "meds"
        controls = [top_spacer(), heading("Ubat", "anda")]
        if not state.medicines:
            controls.append(
                card(
                    [
                        txt("Belum ada ubat.", size=22, bold=True),
                        txt("Ahli keluarga boleh tambah di tab Keluarga.", size=18, color=GREY),
                    ]
                )
            )
        meds = state.medicines
        for i in range(0, len(meds), 2):
            cells = [med_card(m) for m in meds[i:i + 2]]
            if len(cells) == 1:
                cells.append(ft.Container(expand=True))
            controls.append(ft.Row(cells, spacing=12))
        show(controls, "meds")

    def render_med_detail(med_id):
        med = next((m for m in state.medicines if m.id == med_id), None)
        if med is None:
            return render_meds()
        ui["screen"] = "med_detail"
        rows = [
            txt("Anda perlu ambil", size=20, color=GREY, center=True),
            txt(med.per_dose, size=34, bold=True, center=True),
            txt(f"{len(med.times)} kali sehari", size=26, bold=True, center=True),
        ]
        meal = core.MEAL_TEXT.get(med.meal, "")
        if meal:
            rows.append(txt(meal.capitalize(), size=22, color=ACCENT, bold=True, center=True))
        if med.notes:
            rows.append(txt(med.notes, size=18, color=GREY, center=True))
        rows.append(ft.Row([ico("SCHEDULE_ROUNDED", 26, ACCENT), txt("   ".join(med.times), size=22)], alignment=ft.MainAxisAlignment.CENTER, spacing=8))
        controls = [
            top_spacer(),
            ft.Row([circle_button("ARROW_BACK_IOS_NEW_ROUNDED", lambda e: render_meds())]),
            ft.Row([med_art(med, 130)], alignment=ft.MainAxisAlignment.CENTER),
            txt(med.name, size=34, bold=True, center=True),
            card(rows),
            tile("Tutup", lambda e: render_meds(), size=24),
        ]
        show(controls, "meds")

    # =====================================================================
    # TAB 3: TEMU JANJI
    # =====================================================================
    def render_appts():
        ui["screen"] = "appts"
        now = datetime.now()
        today = now.date().isoformat()
        controls = [top_spacer(), heading("Temu", "janji")]
        upcoming = sorted((a for a in state.appointments if a.date >= today), key=lambda a: (a.date, a.time))
        if not upcoming:
            controls.append(card([txt("Tiada temu janji akan datang.", size=22, bold=True)]))
        for a in upcoming:
            days_left = (date.fromisoformat(a.date) - now.date()).days
            when = "HARI INI" if days_left == 0 else "ESOK" if days_left == 1 else f"{days_left} hari lagi"
            rows = [
                ft.Row(
                    [txt(when, size=18, bold=True, color=ACCENT), time_pill(a.time)],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
                label_row("LOCAL_HOSPITAL_ROUNDED", a.clinic, size=26, bold=True, icon_color=ACCENT),
                txt(core.format_date_ms(a.date), size=20, color=GREY),
            ]
            if a.checklist:
                ready = sum(1 for item in a.checklist if item in a.done)
                rows.append(txt(f"Bawa bersama ({ready}/{len(a.checklist)} siap)", size=19, bold=True))
                for item in a.checklist:
                    ok = item in a.done
                    rows.append(
                        tile(
                            item,
                            lambda e, ap=a, it=item: on_toggle_item(ap, it),
                            bg=GREEN_BG if ok else BLUE_BG,
                            fg=INK,
                            size=19,
                            icon="CHECK_BOX_ROUNDED" if ok else "CHECK_BOX_OUTLINE_BLANK_ROUNDED",
                        )
                    )
            if a.notes:
                rows.append(txt(a.notes, size=18, color=GREY))
            controls.append(card(rows))
        show(controls, "appts")

    def on_toggle_item(appt, item):
        core.toggle_done(appt, item)
        persist()
        render_appts()

    # =====================================================================
    # TAB 4: KELUARGA (setup)
    # =====================================================================
    def render_family():
        ui["screen"] = "family"
        now = datetime.now()
        taken, total = core.summary_today(state, now)

        def set_name(e):
            state.elder_name = e.control.value or ""
            persist()

        controls = [
            top_spacer(),
            heading("Mod", "Keluarga"),
            ft.TextField(label="Nama Atuk/Nenek (cth Nenek Aisyah)", value=state.elder_name, on_change=set_name),
        ]
        if total:
            controls.append(card([txt(f"Hari ini: {taken} / {total} dos sudah ditanda dimakan", size=20, bold=True)], bg=GREEN_BG))

        # ---- medicines
        controls.append(txt(f"Ubat ({len(state.medicines)})", size=24, bold=True))
        for med in state.medicines:
            rows = [
                ft.Row(
                    [
                        med_art(med, 48),
                        ft.Column(
                            [txt(med.name, size=20, bold=True), txt(core.med_detail(med), size=16)],
                            spacing=2,
                            expand=True,
                        ),
                    ],
                    spacing=12,
                ),
                label_row("SCHEDULE_ROUNDED", ", ".join(med.times), size=16, color=GREY),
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
                            tile("Ubah", lambda e, m=med: open_med_form(m), bg=ACCENT, size=16, expand=True),
                            tile("Padam", lambda e, i=med.id: ask_confirm(i), bg=RED, size=16, expand=True),
                        ]
                    )
                )
            controls.append(card(rows))

        controls.append(tile("Tambah ubat & dos", lambda e: open_med_form(None), size=20, icon="ADD_ROUNDED"))

        # ---- appointments
        controls.append(txt("Temu janji klinik", size=24, bold=True))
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
                            tile("Ubah", lambda e, ap=appt: open_appt_form(ap), bg=ACCENT, size=16, expand=True),
                            tile("Padam", lambda e, i=appt.id: ask_confirm(i), bg=RED, size=16, expand=True),
                        ]
                    )
                )
            controls.append(card(rows))
        controls.append(tile("Tambah temu janji", lambda e: open_appt_form(None), size=20, icon="ADD_ROUNDED"))

        # ---- demo data
        if not state.medicines and not state.appointments:
            controls.append(tile("Muat data contoh (demo)", lambda e: load_demo(), bg=GREY, size=16))

        # ---- phone reminders status
        reminder_rows = [label_row("NOTIFICATIONS_ROUNDED", "Peringatan telefon", size=18, bold=True, icon_color=ACCENT), txt(rem.status, size=14, color=GREY)]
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
        show(controls, "family")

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
            top_spacer(),
            txt("Tambah / ubah ubat", size=28, bold=True),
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
        qty_chips.append(chip("Lain-lain", form["custom_qty"], lambda e: use_custom_qty(), size=20))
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
            row = [tile(t, lambda e, idx=i: pick_med_time(idx), bg=ACCENT, size=24, expand=True, icon="SCHEDULE_ROUNDED")]
            if len(form["times"]) > 1:
                row.append(tile(None, lambda e, idx=i: remove_time(idx), bg=RED, size=20, icon="CLOSE_ROUNDED"))
            controls.append(ft.Row(row))

        controls.append(tile("Tambah dos (pilih jam)", lambda e: pick_med_time(None), bg=GREY, size=18, icon="ADD_ROUNDED"))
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
        controls.append(tile("Simpan", lambda e: save_med(), size=22, icon="SAVE_ROUNDED"))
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
            top_spacer(),
            txt("Temu janji klinik", size=28, bold=True),
            label_text("Tarikh (tekan untuk buka kalendar)"),
            tile(
                f"{core.format_date_ms(form['date'])} {form['date'][:4]}",
                lambda e: pick_date(),
                bg=ACCENT,
                size=22,
                icon="CALENDAR_MONTH_ROUNDED",
            ),
            label_text("Masa (tekan untuk buka jam)"),
            tile(form["time"], lambda e: pick_time(), bg=ACCENT, size=24, icon="SCHEDULE_ROUNDED"),
            ft.TextField(label="Klinik / hospital", value=form["clinic"], on_change=setter("clinic")),
            label_text("Senarai untuk dibawa (pilih)"),
            chip_row([chip(item, item in form["checklist"], lambda e, it=item: toggle_item(it), size=16) for item in options]),
            ft.TextField(label="Tambah benda lain", value=form["custom"], on_change=setter("custom")),
            tile("Tambah ke senarai", lambda e: add_custom(), bg=GREY, size=16, icon="ADD_ROUNDED"),
        ]
        if form["error"]:
            controls.append(txt(form["error"], size=16, bold=True, color=RED))
        controls.append(tile("Simpan", lambda e: save_appt(), size=22, icon="SAVE_ROUNDED"))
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
    # auto-refresh the "Hari ini" tab when the minute changes
    # =====================================================================
    def ticker():
        while True:
            time.sleep(20)
            try:
                if ui["screen"] == "home" and ui["last_min"] != datetime.now().strftime("%H:%M"):
                    render_home()
            except Exception:
                pass

    try:
        threading.Thread(target=ticker, daemon=True).start()
    except Exception:
        pass  # e.g. browsers without thread support: screen refreshes on tap

    # First run (nothing saved) -> go straight to family setup.
    if state.medicines or state.appointments:
        render_home()
    else:
        render_family()
    refresh_reminders()


if __name__ == "__main__":
    runner = getattr(ft, "run", None)
    if runner:
        runner(main)
    else:
        ft.app(target=main)