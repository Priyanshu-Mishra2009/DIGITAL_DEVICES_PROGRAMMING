# Household Digital Devices Programming

Coursework and project work for the *Digital Devices Programming* module:
controlling and simulating household devices in Python and C.

## Contents

| Path | What it is |
|---|---|
| `innovation pbl sem-1.py` | Python program for the Semester 1 innovation PBL |
| `water.c` | C practice program (device logic exercise) |
| `PBLCODE` | Project code used by the PBL report |
| `digital-complaint-feedback-portal-github.zip` | Archived portal project (unzip to inspect) |

## Running

Python (3.10 or later):

```bash
python3 "innovation pbl sem-1.py"
```

C:

```bash
gcc -std=c11 -Wall -Wextra water.c -o water
./water
```

## Suggested structure for the next semester

```
.
├── python/      Python programs
├── c/           C programs
├── projects/    one folder per PBL project, with its own README
└── docs/        reports, circuit notes, screenshots
```

Moving files is safe once imports are fixed; until then the flat layout above
is kept so existing links in the report continue to work.

## Licence

MIT. See [LICENSE](LICENSE).
