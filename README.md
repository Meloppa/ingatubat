# IngatUbat — "Dah makan ubat?"

Large-text medication and clinic-appointment reminder for atuk/nenek.
Family sets up the schedule once (**Mod Keluarga**); the grandparent only sees
what to take **now**, what is **next**, the next clinic visit, and one big
**DAH MAKAN** button (**Mod Atuk/Nenek**).

Built for ILMUcode: Jom Bina. Python + [Flet](https://flet.dev).

## Run it

```bash
pip install flet
cd ingatubat
flet run src/main.py          # desktop window, hot reload
flet run --web src/main.py    # in the browser
```

## Tests (pure logic, no Flet needed)

```bash
python -m unittest discover -s tests -v
```

## Build

```bash
flet build apk                # Android APK  -> build/apk
flet build web                # static web   -> build/web
```

`flet build apk` needs the Flutter + Android SDK on your machine (Flet will
offer to install Flutter the first time). Do a build of the untouched project
**first**, before adding more features, so you know the toolchain works.

### Deploy the web build on Vercel

```bash
npm i -g vercel
cd build/web
vercel --prod
```

(Deploy the `build/web` folder as a static site; no build command needed.)

## Layout

| File | What |
|---|---|
| `src/core.py` | data model, dose-slot logic (upcoming / due / overdue / done), JSON, Malay date text |
| `src/main.py` | Flet UI: elder screen, family screen, medicine + appointment forms |
| `tests/test_core.py` | unit tests for the logic |

## How a dose slot works

Doses at the same time are grouped into one card. A slot is **SEKARANG** from
30 minutes before its time, **TERLEWAT** (red) after 90 minutes late, and
disappears once "DAH MAKAN" is tapped. Up to 6 medicines, each with as many
dose times as needed.

## Notes / limits (v0.1)

- Data is stored on the device (single-phone setup). No sync between phones yet.
- Phone reminders use `flet-android-notifications` (Android APK only). The app
  schedules one notification per dose time for the next 7 days each time it
  opens or the schedule changes. It uses the default *inexact* alarm mode, so
  Android may deliver a reminder a few minutes late when the phone is idle.
  Use "Uji peringatan" on the family screen to test on a real phone. Open the
  app once after a reboot so reminders are rescheduled.
- If the web build fails because of the Android-only notifications package,
  remove it from `pyproject.toml` for that build (reminders are Android-only).
- IngatUbat only reminds based on what the family enters. It gives no medical
  advice — always follow the doctor or pharmacist.
