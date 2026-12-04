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
| `src/main.py` | Flet UI: elder screen, family screen, medicine + appointment forms (chips, clock, calendar, checklist) |
| `src/reminders.py` | optional phone reminders (needs the notifications plugin, currently off) |
| `tests/test_core.py` | unit tests for the logic |

## How a dose slot works

Doses at the same time are grouped into one card. A slot is **SEKARANG** from
30 minutes before its time, **TERLEWAT** (red) after 90 minutes late, and
disappears once "DAH MAKAN" is tapped. Any number of medicines, each with as many
dose times as needed.

## Notes / limits (v0.4)

- Data is stored on the device (single-phone setup). No sync between phones yet.
- Phone reminders are **off** in this version. `src/reminders.py` is ready, but
  the `flet-android-notifications` plugin makes the APK build fail until
  Android "core library desugaring" is enabled in the generated Gradle project.
  Without the plugin the app simply says reminders are not enabled.
- The screen refreshes every minute while the app is open.
- IngatUbat only reminds based on what the family enters. It gives no medical
  advice — always follow the doctor or pharmacist.
