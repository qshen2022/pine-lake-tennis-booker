# Pine Lake Tennis Court Booker

Automatically books tennis courts at [Pine Lake Club](https://www.pinelake.cactennis.com/) using browser automation (Playwright).

## Features

- Automatic login and court booking
- Tracks existing reservations and respects booking limits (2 Advanced, 2 24-Hour)
- Tries Advanced booking (2-7 days ahead) first, then 24-Hour (1 day ahead)
- Configurable court priority order (default: Indoor1 > Indoor2 > Indoor3 > Indoor4)
- Waitlist support when courts are full
- Dry-run mode for testing
- Easy cron scheduling for fully automated booking

## Prerequisites

- **Python 3.8+** — [Download](https://www.python.org/downloads/)
  - macOS: `brew install python` or use the installer
  - Ubuntu/Debian: `sudo apt install python3 python3-venv`
  - Windows: check "Add Python to PATH" during installation

## Quick Install

### macOS / Linux

```bash
git clone https://github.com/YOUR_USERNAME/pine-lake-tennis-booker.git
cd pine-lake-tennis-booker
./install.sh
```

### Windows

```
git clone https://github.com/YOUR_USERNAME/pine-lake-tennis-booker.git
cd pine-lake-tennis-booker
install.bat
```

The installer will:
1. Create a Python virtual environment
2. Install Playwright and the Chromium browser
3. Prompt for your Pine Lake credentials (saved to `.env`)
4. Set up daily scheduled tasks (cron on Mac/Linux, Task Scheduler on Windows)

### Manual Setup

```bash
pip install -r requirements.txt
playwright install chromium
cp .env.example .env
# Edit .env with your Pine Lake login email and password
```

## Usage

```bash
# Book using default time preferences (9:15 PM, then 8:00 PM)
python book_tennis.py

# Book a specific time slot
python book_tennis.py --time "8:00 PM"

# Dry run - see what would be booked without booking
python book_tennis.py --dry-run

# Join waitlist if courts are full
python book_tennis.py --waitlist
```

## Configuration

All configuration is done via environment variables (or a `.env` file):

| Variable | Required | Default | Description |
|---|---|---|---|
| `TENNIS_EMAIL` | Yes | — | Your Pine Lake login email |
| `TENNIS_PASSWORD` | Yes | — | Your Pine Lake login password |
| `TENNIS_LOGIN_URL` | No | `https://www.pinelake.cactennis.com/` | Club website URL |
| `TENNIS_COURTS` | No | `Indoor1,Indoor2,Indoor3,Indoor4` | Courts in priority order |
| `TENNIS_TARGET_TIMES` | No | `9:15 PM,8:00 PM` | Preferred time slots in priority order |
| `TENNIS_MAX_ADVANCED` | No | `2` | Max Advanced reservations (increase for larger families) |
| `TENNIS_MAX_24HOUR` | No | `2` | Max 24-Hour reservations (increase for larger families) |

## Scheduled Tasks

The installer prompts you to enter the time slots you want to book. A cron job / scheduled task is created for each one, timed to run at the exact moment the 24-hour booking window opens.

For example, if you enter `8:00 PM` and `6:45 AM`, you'll get two daily jobs at those times.

### macOS / Linux (cron)

```bash
# View scheduled jobs
crontab -l

# Remove jobs
crontab -l | grep -v 'pine-lake-tennis-booker' | crontab -
```

### Windows (Task Scheduler)

```
# View tasks
schtasks /query /tn "PineLakeTennis-8PM"
schtasks /query /tn "PineLakeTennis-915PM"

# Remove tasks
schtasks /delete /tn "PineLakeTennis-8PM" /f
schtasks /delete /tn "PineLakeTennis-915PM" /f
```

### Manual cron setup

```bash
crontab -e

# Book at 8:00 PM daily
0 20 * * * cd /path/to/pine-lake-tennis-booker && .venv/bin/python book_tennis.py --time "8:00 PM" >> booking.log 2>&1

# Book at 9:15 PM daily
15 21 * * * cd /path/to/pine-lake-tennis-booker && .venv/bin/python book_tennis.py --time "9:15 PM" >> booking.log 2>&1
```

## Example Output

```
$ python book_tennis.py
Starting browser...
Navigating to https://www.pinelake.cactennis.com/
Logging in...
Login successful

Checking current reservations...
Advanced reservations: 1/2 (Mine: 1, Family: 0)
24 Hour reservations: 0/2 (Mine: 0, Family: 0)

Mine:
  - May 31st, 2026 - 3:15 PM - Indoor4 - Qifei Shen - Advanced

--- Attempting Advanced booking for 2026-06-03 (7 days ahead) ---

Checking 9:15 PM slots...

Navigating to https://www.pinelake.cactennis.com/courts/day/2026-06-03
  Found 3 available slot(s) at 9:15 PM: ['Indoor1', 'Indoor3', 'Indoor4']

Attempting to book Indoor1 at 9:15 PM on 2026-06-03 (Advanced)
  Successfully booked Indoor1 at 9:15 PM on 2026-06-03

Advanced booking successful!
Current status: Advanced 2/2, 24 Hour 0/2

--- Attempting 24 Hour booking for 2026-05-28 (1 days ahead) ---

Checking 9:15 PM slots...

Navigating to https://www.pinelake.cactennis.com/courts/day/2026-05-28
  Found 2 available slot(s) at 9:15 PM: ['Indoor2', 'Indoor3']

Attempting to book Indoor2 at 9:15 PM on 2026-05-28 (24 Hour)
  Successfully booked Indoor2 at 9:15 PM on 2026-05-28

24 Hour booking successful!
Current status: Advanced 2/2, 24 Hour 1/2

============================================================
Successfully made 2 booking(s)
Final status: Advanced 2/2, 24 Hour 1/2
```

## How It Works

1. **Login** — Logs into pinelake.cactennis.com with your credentials
2. **Check Reservations** — Counts your existing Advanced and 24-Hour reservations
3. **Early Stop** — Exits if all limits are reached (2/2 Advanced, 2/2 24-Hour)
4. **Find Slots** — Checks target dates for available courts at your preferred times
5. **Book** — Books the first available court in priority order
6. **Report** — Prints booking status and final reservation counts

### Court Availability Detection

The script reads CSS classes on the booking grid:
- `court nothing` — Available
- `court reserved` — Booked by someone else
- `court mine` / `court family` — Your existing reservation

## Exit Codes

- `0` — Success (booking made or all limits already reached)
- `1` — No bookings made (no availability or error)
