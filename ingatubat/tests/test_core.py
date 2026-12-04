import os
import sys
import unittest
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import core  # noqa: E402


def at(h, m=0, day=2):
    return datetime(2026, 12, day, h, m)


class ParseTests(unittest.TestCase):
    def test_parse_hhmm(self):
        self.assertEqual(core.parse_hhmm("8:00"), "08:00")
        self.assertEqual(core.parse_hhmm("08.30"), "08:30")
        self.assertEqual(core.parse_hhmm("2000"), "20:00")
        self.assertIsNone(core.parse_hhmm("25:00"))
        self.assertIsNone(core.parse_hhmm("abc"))
        self.assertIsNone(core.parse_hhmm(""))

    def test_parse_date(self):
        self.assertEqual(core.parse_date("2026-12-09"), "2026-12-09")
        self.assertIsNone(core.parse_date("09/12/2026"))


class SlotTests(unittest.TestCase):
    def setUp(self):
        self.state = core.State()
        core.upsert_medicine(self.state, core.Medicine("a", "A", "1 biji", "", ["08:00", "20:00"]))
        core.upsert_medicine(self.state, core.Medicine("b", "B", "2 biji", "", ["08:00"]))

    def status(self, now):
        return {s.time: s.status for s in core.build_slots(self.state, now)}

    def test_statuses_through_the_day(self):
        self.assertEqual(self.status(at(6)), {"08:00": "upcoming", "20:00": "upcoming"})
        self.assertEqual(self.status(at(7, 45))["08:00"], "due")      # within 30 min early
        self.assertEqual(self.status(at(9))["08:00"], "due")          # 60 min late
        self.assertEqual(self.status(at(10))["08:00"], "overdue")     # 120 min late

    def test_mark_taken_groups_the_slot(self):
        now = at(8, 5)
        slot = core.current_slots(core.build_slots(self.state, now))[0]
        self.assertEqual({m.id for m in slot.pending}, {"a", "b"})
        core.mark_taken(self.state, slot, now)
        self.assertEqual(self.status(now)["08:00"], "done")
        self.assertEqual(self.status(now)["20:00"], "upcoming")
        self.assertEqual(core.summary_today(self.state, now), (2, 3))

    def test_log_is_per_day(self):
        now = at(8, 5)
        slot = core.current_slots(core.build_slots(self.state, now))[0]
        core.mark_taken(self.state, slot, now)
        self.assertEqual(self.status(at(8, 5, day=3))["08:00"], "due")

    def test_next_slot(self):
        slots = core.build_slots(self.state, at(9))
        self.assertEqual(core.next_slot(slots).time, "20:00")


class FormHelperTests(unittest.TestCase):
    def test_valid_qty(self):
        self.assertEqual(core.valid_qty("2"), "2")
        self.assertEqual(core.valid_qty(" 7,5 "), "7.5")
        self.assertEqual(core.valid_qty("½"), "½")
        for bad in ("", "0", "abc", "-1", "1.2.3", None):
            self.assertIsNone(core.valid_qty(bad))

    def test_split_and_make_per_dose(self):
        self.assertEqual(core.split_per_dose("2 biji"), ("2", "biji"))
        self.assertEqual(core.split_per_dose("7.5 ml"), ("7.5", "ml"))
        self.assertEqual(core.split_per_dose("5ml"), ("5", "ml"))
        self.assertEqual(core.split_per_dose("½ sudu teh"), ("½", "sudu teh"))
        self.assertEqual(core.split_per_dose("garbled"), ("1", "biji"))
        self.assertEqual(core.make_per_dose("2.5", "ml"), "2.5 ml")

    def test_qty_choices_depend_on_unit(self):
        self.assertIn("5", core.qty_choices("ml"))
        self.assertIn("2", core.qty_choices("biji"))
        self.assertNotEqual(core.qty_choices("ml"), core.qty_choices("biji"))

    def test_med_detail(self):
        m = core.Medicine("a", "A", "2 biji", "", ["08:00"], "sebelum")
        self.assertEqual(core.med_detail(m), "2 biji — sebelum makan")
        m.notes = "dengan air suam"
        self.assertEqual(core.med_detail(m), "2 biji — sebelum makan, dengan air suam")
        self.assertEqual(core.med_detail(core.Medicine("b", "B", "1 biji")), "1 biji")

    def test_checklist_toggle(self):
        a = core.Appointment("p", "2026-12-09", "09:00", "K", "", ["x", "y"], [])
        core.toggle_done(a, "x")
        self.assertEqual(a.done, ["x"])
        core.toggle_done(a, "x")
        self.assertEqual(a.done, [])
        core.toggle_done(a, "not on the list")
        self.assertEqual(a.done, [])


class ReminderTests(unittest.TestCase):
    def setUp(self):
        self.state = core.State()
        core.upsert_medicine(self.state, core.Medicine("a", "A", "1 biji", "", ["08:00", "20:00"]))
        core.upsert_medicine(self.state, core.Medicine("b", "B", "2 biji", "", ["08:00"]))

    def test_seven_days_grouped_by_time(self):
        plan = core.plan_reminders(self.state, at(6))
        self.assertEqual(len(plan), 14)                       # 2 times x 7 days
        self.assertEqual(len({r.id for r in plan}), 14)       # ids unique
        self.assertEqual(plan[0].id, 800)
        self.assertEqual(plan[0].body, "A (1 biji), B (2 biji)")
        self.assertEqual(plan[0].title, "Masa makan ubat · 08:00")
        self.assertTrue(all(r.when > at(6) for r in plan))
        self.assertIn(10800, {r.id for r in plan})            # day +1, 08:00

    def test_past_times_skipped(self):
        plan = core.plan_reminders(self.state, at(9))
        self.assertEqual(len(plan), 13)                       # today's 08:00 is gone
        self.assertEqual(plan[0].id, 2000)

    def test_taken_doses_skipped_today_only(self):
        slot = core.build_slots(self.state, at(7, 50))[0]
        core.mark_taken(self.state, slot, at(7, 50))
        plan = core.plan_reminders(self.state, at(7, 55))
        self.assertNotIn(800, {r.id for r in plan})           # today's 08:00 already taken
        self.assertIn(10800, {r.id for r in plan})            # tomorrow's still planned

    def test_no_medicines_no_reminders(self):
        self.assertEqual(core.plan_reminders(core.State(), at(6)), [])


class StateTests(unittest.TestCase):
    def test_no_medicine_limit(self):
        s = core.State()
        for i in range(25):
            core.upsert_medicine(s, core.Medicine(str(i), f"M{i}", times=["08:00"]))
        self.assertEqual(len(s.medicines), 25)
        core.upsert_medicine(s, core.Medicine("0", "Renamed", times=["09:00"]))   # edit
        self.assertEqual(len(s.medicines), 25)
        self.assertEqual(s.medicines[0].name, "Renamed")

    def test_old_saved_data_still_loads(self):
        old = ('{"medicines": [{"id": "a", "name": "A", "per_dose": "1 biji", "notes": "lepas makan", '
               '"times": ["08:00"]}], "appointments": [{"id": "p", "date": "2026-12-09", "time": "09:00", '
               '"clinic": "K", "notes": "bawa buku"}], "log": {}}')
        s = core.State.from_json(old)
        self.assertEqual(s.medicines[0].meal, "")
        self.assertEqual(s.appointments[0].checklist, [])
        self.assertEqual(core.med_detail(s.medicines[0]), "1 biji — lepas makan")

    def test_delete(self):
        s = core.demo_state(at(8))
        mid = s.medicines[0].id
        core.delete_medicine(s, mid)
        self.assertNotIn(mid, [m.id for m in s.medicines])

    def test_json_round_trip(self):
        s = core.demo_state(at(8))
        slot = core.current_slots(core.build_slots(s, at(8, 5)))[0]
        core.mark_taken(s, slot, at(8, 5))
        s2 = core.State.from_json(s.to_json())
        self.assertEqual(s2, s)

    def test_next_appointment(self):
        s = core.demo_state(at(8))
        appt, days = core.next_appointment(s, at(8))
        self.assertEqual(days, 3)
        self.assertEqual(appt.clinic, "Klinik Contoh")
        self.assertIsNone(core.next_appointment(s, at(8, day=20)))

    def test_malay_formatting(self):
        self.assertEqual(core.format_date_ms("2026-12-02"), "Rabu, 2 Disember")
        self.assertEqual(core.greeting_ms(at(9)), "Selamat pagi")
        self.assertEqual(core.greeting_ms(at(21)), "Selamat malam")


if __name__ == "__main__":
    unittest.main()
