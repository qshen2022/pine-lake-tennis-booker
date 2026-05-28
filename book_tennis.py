#!/usr/bin/env python3
"""
Tennis Court Booking Automation for Pine Lake Club

Automatically books tennis courts at pinelake.cactennis.com using Playwright
browser automation. Supports advance booking, 24-hour booking, waitlists,
and dry-run mode.
"""

import argparse
import json
import os
import sys
from datetime import datetime, timedelta
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError


def load_env_file():
    """Load variables from .env file if it exists."""
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if not os.path.exists(env_path):
        return
    with open(env_path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                key, value = line.split("=", 1)
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key not in os.environ:  # Don't override existing env vars
                    os.environ[key] = value


# Load .env first, then read all config
load_env_file()

LOGIN_URL = os.environ.get("TENNIS_LOGIN_URL", "https://www.pinelake.cactennis.com/")
EMAIL = os.environ.get("TENNIS_EMAIL", "")
PASSWORD = os.environ.get("TENNIS_PASSWORD", "")
COURTS = os.environ.get("TENNIS_COURTS", "Indoor1,Indoor2,Indoor3,Indoor4").split(",")
TARGET_TIMES_DEFAULT = os.environ.get("TENNIS_TARGET_TIMES", "9:15 PM,8:00 PM").split(",")
MAX_ADVANCED = int(os.environ.get("TENNIS_MAX_ADVANCED", "2"))
MAX_24HOUR = int(os.environ.get("TENNIS_MAX_24HOUR", "2"))


class TennisBooker:
    def __init__(self, dry_run=False, target_time=None, enable_waitlist=False):
        self.dry_run = dry_run
        self.target_times = [target_time] if target_time else TARGET_TIMES_DEFAULT
        self.enable_waitlist = enable_waitlist
        self.playwright = None
        self.browser = None
        self.page = None
        self.advanced_count = 0
        self.hour24_count = 0
        self.advanced_mine = 0
        self.advanced_family = 0
        self.hour24_mine = 0
        self.hour24_family = 0

    def start_browser(self):
        """Initialize Playwright browser."""
        print("Starting browser...")
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(headless=True)
        self.page = self.browser.new_page()

    def close_browser(self):
        """Close browser and Playwright."""
        if self.browser:
            self.browser.close()
        if self.playwright:
            self.playwright.stop()

    def login(self):
        """Navigate to site and login."""
        if not EMAIL or not PASSWORD:
            print("Error: TENNIS_EMAIL and TENNIS_PASSWORD must be set.")
            print("Set them as environment variables or in a .env file.")
            print("See .env.example for details.")
            sys.exit(1)

        print(f"Navigating to {LOGIN_URL}")
        self.page.goto(LOGIN_URL)
        self.page.wait_for_load_state("networkidle")

        print("Logging in...")
        self.page.fill('input[type="text"]', EMAIL)
        self.page.fill('input[type="password"]', PASSWORD)
        self.page.click('button:has-text("Login")')

        # Wait for redirect to /members
        self.page.wait_for_url("**/members", timeout=15000)
        print("Login successful")

    def check_reservations(self):
        """Check current reservations and count by type."""
        print("\nChecking current reservations...")

        self.page.wait_for_load_state("networkidle")

        reservations_data = self.page.evaluate("""() => {
            const reservations = {
                mine: { advanced: 0, hour24: 0, list: [] },
                family: { advanced: 0, hour24: 0, list: [] }
            };

            const mineHeading = Array.from(document.querySelectorAll('h3'))
                .find(h => h.textContent.trim() === 'Mine');

            if (mineHeading) {
                let current = mineHeading.nextElementSibling;
                while (current && current.tagName !== 'H3') {
                    const text = current.textContent;
                    if (text.includes('Advanced')) {
                        reservations.mine.advanced++;
                        reservations.mine.list.push(text.trim());
                    } else if (text.includes('24 Hour')) {
                        reservations.mine.hour24++;
                        reservations.mine.list.push(text.trim());
                    }
                    current = current.nextElementSibling;
                }
            }

            const familyHeading = Array.from(document.querySelectorAll('h3'))
                .find(h => h.textContent.trim() === 'Family');

            if (familyHeading) {
                let current = familyHeading.nextElementSibling;
                while (current && !current.querySelector('article')) {
                    const text = current.textContent;
                    if (text.includes('Advanced')) {
                        reservations.family.advanced++;
                        reservations.family.list.push(text.trim());
                    } else if (text.includes('24 Hour')) {
                        reservations.family.hour24++;
                        reservations.family.list.push(text.trim());
                    }
                    current = current.nextElementSibling;
                }
            }

            return reservations;
        }""")

        self.advanced_mine = reservations_data['mine']['advanced']
        self.advanced_family = reservations_data['family']['advanced']
        self.hour24_mine = reservations_data['mine']['hour24']
        self.hour24_family = reservations_data['family']['hour24']

        self.advanced_count = self.advanced_mine + self.advanced_family
        self.hour24_count = self.hour24_mine + self.hour24_family

        print(f"Advanced reservations: {self.advanced_count}/{MAX_ADVANCED} (Mine: {self.advanced_mine}, Family: {self.advanced_family})")
        print(f"24 Hour reservations: {self.hour24_count}/{MAX_24HOUR} (Mine: {self.hour24_mine}, Family: {self.hour24_family})")

        if reservations_data['mine']['list']:
            print("\nMine:")
            for res in reservations_data['mine']['list']:
                print(f"  - {res}")

        if reservations_data['family']['list']:
            print("\nFamily:")
            for res in reservations_data['family']['list']:
                print(f"  - {res}")

    def should_stop_early(self):
        """Check if all booking limits are reached."""
        if self.advanced_count >= MAX_ADVANCED and self.hour24_count >= MAX_24HOUR:
            print(f"\nAll booking limits reached ({MAX_ADVANCED}/{MAX_ADVANCED} Advanced, {MAX_24HOUR}/{MAX_24HOUR} 24-Hour). No action needed.")
            return True
        return False

    def get_booking_dates(self):
        """Calculate booking dates - tries multiple dates within booking windows."""
        today = datetime.now()
        bookings = []

        # Advanced booking (2-7 days ahead) - try from furthest date first
        if self.advanced_count < MAX_ADVANCED:
            for days in range(7, 1, -1):
                advanced_date = (today + timedelta(days=days)).strftime("%Y-%m-%d")
                bookings.append(("Advanced", advanced_date, days))

        # 24-hour booking (1 day ahead)
        if self.hour24_count < MAX_24HOUR:
            hour24_date = (today + timedelta(days=1)).strftime("%Y-%m-%d")
            bookings.append(("24 Hour", hour24_date, 1))

        return bookings

    def find_available_slots(self, date, target_time, include_booked=False):
        """Navigate to date and find slots for target time."""
        url = f"{LOGIN_URL.rstrip('/')}/courts/day/{date}"
        print(f"\nNavigating to {url}")
        self.page.goto(url)
        self.page.wait_for_load_state("networkidle")
        self.page.wait_for_selector("table")

        courts_js = json.dumps(COURTS)
        slots_data = self.page.evaluate(f"""(params) => {{
            const {{ targetTime, includeBooked }} = params;
            const rows = document.querySelectorAll('table tr');
            let targetRow = null;

            for (const row of rows) {{
                const timeCell = row.querySelector('td:first-child');
                if (timeCell && timeCell.textContent.trim() === targetTime) {{
                    targetRow = row;
                    break;
                }}
            }}

            if (!targetRow) {{
                return {{ error: 'Time slot not found', slots: [] }};
            }}

            const courtCells = Array.from(targetRow.querySelectorAll('td')).slice(1);
            const courts = {courts_js};
            const available = [];

            courtCells.forEach((cell, index) => {{
                if (index < courts.length) {{
                    const className = cell.className;
                    const isAvailable = className.includes('court nothing');
                    const isBooked = !isAvailable && !className.includes('court mine') && !className.includes('court family');

                    if (isAvailable || (includeBooked && isBooked)) {{
                        available.push({{
                            court: courts[index],
                            className: className,
                            isAvailable: isAvailable
                        }});
                    }}
                }}
            }});

            return {{ slots: available }};
        }}""", {"targetTime": target_time, "includeBooked": include_booked})

        if slots_data.get('error'):
            print(f"  Error: {slots_data['error']}")
            return []

        slots = slots_data['slots']
        available_count = sum(1 for s in slots if s.get('isAvailable', True))
        booked_count = len(slots) - available_count

        if include_booked and booked_count > 0:
            print(f"  Found {available_count} available slot(s) and {booked_count} booked slot(s) at {target_time}")
        else:
            print(f"  Found {len(slots)} available slot(s) at {target_time}: {[s['court'] for s in slots]}")
        return slots

    def _click_button(self, label, selectors):
        """Try multiple selectors to click a button, return True if successful."""
        for selector in selectors:
            try:
                self.page.click(selector, timeout=2000)
                return True
            except Exception:
                continue
        print(f"  Could not find '{label}' button")
        return False

    def _click_waitlist_link(self):
        """Click the 'Add to Waitlist' link. Return True if successful."""
        clicked = self.page.evaluate("""() => {
            const links = Array.from(document.querySelectorAll('a[href*="/waitlists/add/"]'));
            if (links.length > 0) { links[0].click(); return true; }
            const allLinks = Array.from(document.querySelectorAll('a'));
            const wl = allLinks.find(a => a.textContent.includes('Add to Waitlist'));
            if (wl) { wl.click(); return true; }
            return false;
        }""")
        if not clicked:
            print("  Could not find 'Add to Waitlist' link")
        return clicked

    def complete_waitlist_booking(self, date, time, court):
        """Complete the waitlist booking flow: Continue -> Finish."""
        self.page.wait_for_load_state("networkidle")
        self.page.wait_for_timeout(500)

        if not self._click_button("Continue", [
            'button:has-text("Continue")',
            'input[value="Continue"]',
            'input[type="submit"][value="Continue"]',
            'a:has-text("Continue")',
        ]):
            return False

        self.page.wait_for_load_state("networkidle")
        self.page.wait_for_timeout(500)

        if not self._click_button("Finish", [
            'button:has-text("Finish")',
            'input[value="Finish"]',
            'input[type="submit"][value="Finish"]',
            'a:has-text("Finish")',
        ]):
            return False

        self.page.wait_for_load_state("networkidle")
        print(f"  Successfully added to waitlist for {court} at {time} on {date}")
        return True

    def attempt_booking(self, date, time, court, booking_type):
        """Attempt to book a specific court."""
        prefix = "[DRY RUN] " if self.dry_run else ""
        print(f"\n{prefix}Attempting to book {court} at {time} on {date} ({booking_type})")

        try:
            court_index = COURTS.index(court)
            courts_js = json.dumps(COURTS)

            # Try Playwright native click first, fall back to JS click
            try:
                cell_selector = f'table tr:has(td.timeslot:has-text("{time}")) td.court:nth-child({court_index + 2})'
                self.page.click(cell_selector, timeout=5000)
                clicked = True
            except Exception:
                click_result = self.page.evaluate(f"""(params) => {{
                    const {{ time, court }} = params;
                    const rows = document.querySelectorAll('table tr');

                    for (const row of rows) {{
                        const timeCell = row.querySelector('td:first-child');
                        if (timeCell && timeCell.textContent.trim() === time) {{
                            const courtCells = Array.from(row.querySelectorAll('td')).slice(1);
                            const courts = {courts_js};
                            const courtIndex = courts.indexOf(court);

                            if (courtIndex >= 0 && courtIndex < courtCells.length) {{
                                const cell = courtCells[courtIndex];
                                cell.click();
                                return {{ clicked: true }};
                            }}
                        }}
                    }}
                    return {{ clicked: false }};
                }}""", {"time": time, "court": court})
                clicked = click_result.get('clicked', False)

            if not clicked:
                print("  Failed to click court cell")
                return False

            try:
                self.page.wait_for_load_state("networkidle", timeout=5000)
            except Exception:
                pass
            self.page.wait_for_timeout(2000)

            # Check if waitlist link appeared
            if self.enable_waitlist:
                waitlist_appeared = self.page.evaluate("""() => {
                    const link = document.querySelector('a[href*="/waitlists/add/"]');
                    return { found: !!link };
                }""")

                if waitlist_appeared.get('found'):
                    print("  Court is full, joining waitlist...")
                    try:
                        self.page.evaluate("""() => {
                            const link = document.querySelector('a[href*="/waitlists/add/"]');
                            if (link) link.click();
                        }""")
                        return self.complete_waitlist_booking(date, time, court)
                    except Exception as e:
                        print(f"  Error clicking waitlist link: {e}")
                        return False

            page_text = self.page.content()

            # Check for waitlist-only availability
            is_waitlist = False
            if "Add to Waitlist" in page_text or "waitlist" in page_text.lower():
                is_waitlist = True
                if not self.enable_waitlist:
                    print("  Court is full (waitlist only, use --waitlist to join)")
                    return False
                print("  Court is full, will join waitlist...")

            if "No choice - no reservation types match" in page_text:
                print("  Court not available for booking")
                return False

            if self.dry_run:
                action = "join waitlist for" if is_waitlist else "book"
                print(f"  [DRY RUN] Would {action} {court} at {time} on {date}")
                return True

            # Process booking or waitlist
            try:
                if is_waitlist:
                    if not self._click_waitlist_link():
                        return False
                    return self.complete_waitlist_booking(date, time, court)
                else:
                    # Normal reservation - select booking type
                    if booking_type == "Advanced":
                        self.page.click('text=Advanced', timeout=5000)
                    elif booking_type == "24 Hour":
                        self.page.click('text=24 Hour', timeout=5000)

                    self.page.click('a:has-text("Make Reservation")', timeout=10000)
                    self.page.wait_for_load_state("networkidle")

                    # Handle optional ball machine page
                    if "/optional" in self.page.url:
                        try:
                            with self.page.expect_navigation(timeout=10000):
                                self.page.click('button.button.is-primary:has-text("Skip")', force=True)
                        except Exception:
                            pass

                    # Handle confirmation page
                    if "/confirm" in self.page.url:
                        self.page.click('input[value="Finish"]', timeout=5000)
                        self.page.wait_for_load_state("networkidle")

                    if "/courts/day/" in self.page.url or "/members" in self.page.url:
                        print(f"  Successfully booked {court} at {time} on {date}")
                        return True
                    else:
                        print(f"  Booking may have failed (unexpected page: {self.page.url})")
                        return False

            except Exception as e:
                print(f"  Error during booking: {e}")
                return False

        except Exception as e:
            print(f"  Error: {e}")
            return False

    def run(self):
        """Main booking flow."""
        try:
            self.start_browser()
            self.login()
            self.check_reservations()

            if self.should_stop_early():
                return 0

            bookings = self.get_booking_dates()
            if not bookings:
                print("\nNo bookings to attempt (all limits reached)")
                return 0

            bookings_made = 0
            advanced_booked = False

            for booking_type, date, days_ahead in bookings:
                if booking_type == "Advanced" and advanced_booked:
                    continue

                print(f"\n--- Attempting {booking_type} booking for {date} ({days_ahead} days ahead) ---")

                booking_made_for_date = False
                for target_time in self.target_times:
                    if booking_made_for_date:
                        break

                    print(f"\nChecking {target_time} slots...")
                    available_slots = self.find_available_slots(date, target_time, include_booked=self.enable_waitlist)

                    if not available_slots:
                        print(f"  No slots at {target_time}")
                        continue

                    # Try available courts first, then booked (for waitlist)
                    available_slots.sort(key=lambda s: (not s.get('isAvailable', True), s['court']))

                    for slot in available_slots:
                        court = slot['court']
                        if self.attempt_booking(date, target_time, court, booking_type):
                            if booking_type == "Advanced":
                                self.advanced_count += 1
                                advanced_booked = True
                            else:
                                self.hour24_count += 1

                            print(f"\n{booking_type} booking successful!")
                            print(f"Current status: Advanced {self.advanced_count}/{MAX_ADVANCED}, 24 Hour {self.hour24_count}/{MAX_24HOUR}")

                            bookings_made += 1
                            booking_made_for_date = True
                            break

                        # Navigate back to schedule
                        self.page.goto(f"{LOGIN_URL.rstrip('/')}/courts/day/{date}")
                        self.page.wait_for_load_state("networkidle")

            # Summary
            print(f"\n{'='*60}")
            if bookings_made > 0:
                print(f"Successfully made {bookings_made} booking(s)")
                print(f"Final status: Advanced {self.advanced_count}/{MAX_ADVANCED}, 24 Hour {self.hour24_count}/{MAX_24HOUR}")
                return 0
            else:
                print("No bookings were made")
                print(f"Final status: Advanced {self.advanced_count}/{MAX_ADVANCED}, 24 Hour {self.hour24_count}/{MAX_24HOUR}")
                return 1

        except Exception as e:
            print(f"\nError: {e}")
            import traceback
            traceback.print_exc()
            return 1
        finally:
            self.close_browser()


def main():
    parser = argparse.ArgumentParser(description="Book tennis courts at Pine Lake Club")
    parser.add_argument("--time", type=str,
                        help="Target time slot, e.g. '9:15 PM' (default: tries times from TENNIS_TARGET_TIMES)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Show what would be booked without actually booking")
    parser.add_argument("--waitlist", action="store_true",
                        help="Join waitlist if courts are full")

    args = parser.parse_args()

    booker = TennisBooker(dry_run=args.dry_run, target_time=args.time, enable_waitlist=args.waitlist)
    return booker.run()


if __name__ == "__main__":
    sys.exit(main())
