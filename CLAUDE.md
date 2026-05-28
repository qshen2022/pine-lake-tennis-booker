# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

Tennis court booking automation for Pine Lake Club (pinelake.cactennis.com). Uses Playwright browser automation to log in, check reservation limits, find available courts, and book them. Designed to run unattended via cron/Task Scheduler.

## Running

```bash
# Requires Python 3.8+ with playwright installed
pip install -r requirements.txt
playwright install chromium

# Credentials must be in .env (copy from .env.example)
python book_tennis.py              # Book with default settings
python book_tennis.py --dry-run    # Test without booking
python book_tennis.py --time "8:00 PM" --waitlist
```

## Architecture

Single-file script (`book_tennis.py`) with one class `TennisBooker` that manages the full lifecycle:

1. **Login** — Fills email/password form, waits for redirect to `/members`
2. **Check reservations** — Scrapes the members page via JS `evaluate()` to count "Mine" and "Family" reservations under `<h3>` headings. Counts are combined against configurable limits (`MAX_ADVANCED`, `MAX_24HOUR`)
3. **Find slots** — Navigates to `/courts/day/{date}`, reads the schedule `<table>`, identifies available courts by CSS class `court nothing`
4. **Book** — Clicks court cell, selects booking type (Advanced/24 Hour), clicks "Make Reservation", handles optional pages (ball machine → Skip, confirm → Finish)
5. **Waitlist flow** — If courts are full and `--waitlist` is set, clicks "Add to Waitlist" link then Continue → Finish

All page interaction uses Playwright selectors with JS `evaluate()` fallbacks. The booking page DOM structure from cactennis.com drives the scraping logic.

## Configuration

All config is read from environment variables (loaded from `.env` file). The `.env` is loaded via a custom parser at module init — **all config variables are read after `load_env_file()`** to ensure `.env` values take effect.

## Key Design Decisions

- **Booking limits are per-account, not per-person.** The Pine Lake system shows "Mine" and "Family" reservations under one login. The script sums both against the limit. Users with larger families increase limits via `TENNIS_MAX_ADVANCED`/`TENNIS_MAX_24HOUR`.
- **Advanced booking tries furthest date first** (7 days out, then 6, 5... down to 2) to maximize court availability.
- **Cron timing matters.** 24-hour booking windows open exactly 24 hours before the slot time. Cron jobs must fire at the slot time (e.g., 8:00 PM cron for 8:00 PM slot).
- **Dry-run returns `True`** from `attempt_booking` so the exit code reflects "would have booked" (exit 0) rather than "no bookings made" (exit 1).

## Installers

`install.sh` (macOS/Linux) and `install.bat` (Windows) handle venv creation, Playwright setup, credential prompting, and scheduled task setup. The shell script must be compatible with **bash 3.2** (macOS default) — no `${var^^}` or other bash 4+ features.
