#!/bin/bash
set -e

# Pine Lake Tennis Booker - Installer for macOS / Linux
# Sets up Python environment, installs dependencies, and configures cron jobs

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
VENV_DIR="$SCRIPT_DIR/.venv"
PYTHON_SCRIPT="$SCRIPT_DIR/book_tennis.py"
ENV_FILE="$SCRIPT_DIR/.env"

echo "==================================="
echo "Pine Lake Tennis Booker - Installer"
echo "==================================="
echo

# --- Check Python ---
PYTHON=""
for cmd in python3 python; do
    if command -v "$cmd" &>/dev/null; then
        # Make sure it's Python 3
        if "$cmd" -c "import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)" 2>/dev/null; then
            PYTHON="$cmd"
            break
        fi
    fi
done

if [ -z "$PYTHON" ]; then
    echo "Error: Python 3.8+ is required but not found."
    echo
    # Platform-specific install instructions
    if [[ "$(uname)" == "Darwin" ]]; then
        echo "Install with Homebrew:"
        echo "  brew install python"
        echo
        echo "Or download from https://www.python.org/downloads/"
    else
        echo "Install with your package manager:"
        echo "  Ubuntu/Debian: sudo apt install python3 python3-venv"
        echo "  Fedora:        sudo dnf install python3"
        echo
        echo "Or download from https://www.python.org/downloads/"
    fi
    exit 1
fi

PY_VERSION=$($PYTHON --version 2>&1)
echo "Found $PY_VERSION"

# --- Create virtual environment ---
echo
echo "Creating virtual environment..."
$PYTHON -m venv "$VENV_DIR"
source "$VENV_DIR/bin/activate"
echo "Virtual environment created at $VENV_DIR"

# --- Install dependencies ---
echo
echo "Installing dependencies..."
pip install --upgrade pip -q
pip install -r "$SCRIPT_DIR/requirements.txt" -q
echo "Installing Playwright browser..."
playwright install chromium
echo "Dependencies installed."

# --- Configure credentials ---
echo
if [ -f "$ENV_FILE" ]; then
    echo "Existing .env file found. Skipping credential setup."
    echo "Edit $ENV_FILE to change credentials."
else
    echo "Setting up credentials..."
    read -p "Pine Lake login email: " email
    read -s -p "Pine Lake login password: " password
    echo

    cat > "$ENV_FILE" <<EOF
TENNIS_EMAIL=$email
TENNIS_PASSWORD=$password
# TENNIS_COURTS=Indoor1,Indoor2,Indoor3,Indoor4
# TENNIS_TARGET_TIMES=9:15 PM,8:00 PM
# TENNIS_MAX_ADVANCED=2
# TENNIS_MAX_24HOUR=2
EOF
    chmod 600 "$ENV_FILE"
    echo "Credentials saved to .env (file permissions set to owner-only)."
fi

# --- Helper: parse "H:MM AM/PM" to cron hour and minute ---
parse_time() {
    local input="$1"
    # Extract components: "9:15 PM" -> hour=9, min=15, ampm=PM
    local hour min ampm
    hour=$(echo "$input" | sed -E 's/^([0-9]+):.*/\1/')
    min=$(echo "$input" | sed -E 's/^[0-9]+:([0-9]+).*/\1/')
    ampm=$(echo "$input" | grep -oiE '(AM|PM)' | tr '[:lower:]' '[:upper:]')

    if [[ "$ampm" == "PM" && "$hour" -ne 12 ]]; then
        hour=$((hour + 12))
    elif [[ "$ampm" == "AM" && "$hour" -eq 12 ]]; then
        hour=0
    fi

    echo "$min $hour"
}

# --- Set up cron jobs ---
echo
echo "Setting up cron jobs..."
echo
echo "The booker runs at the exact time each slot opens (24 hours before)."
echo "Enter the time slots you want to book, one per line."
echo "Examples: 8:00 PM, 9:15 PM, 6:45 AM"
echo
echo "Press Enter on an empty line when done."
echo

SLOTS=()
while true; do
    read -p "Time slot (or Enter to finish): " slot
    if [ -z "$slot" ]; then
        break
    fi
    SLOTS+=("$slot")
done

if [ ${#SLOTS[@]} -eq 0 ]; then
    echo "No time slots entered. Skipping cron setup."
    echo "You can run the script manually:"
    echo "  $VENV_DIR/bin/python $PYTHON_SCRIPT --time \"9:15 PM\""
    echo
    echo "Or re-run this installer to add cron jobs."
else
    CRON_MARKER="# pine-lake-tennis-booker"

    # Start with existing crontab minus any old pine-lake entries
    CRON_CONTENT=$(crontab -l 2>/dev/null | grep -v "$CRON_MARKER" || true)

    echo
    echo "Cron jobs to install:"
    for slot in "${SLOTS[@]}"; do
        CRON_TIME=$(parse_time "$slot")
        CRON_MIN=$(echo "$CRON_TIME" | awk '{print $1}')
        CRON_HOUR=$(echo "$CRON_TIME" | awk '{print $2}')
        CRON_LINE="$CRON_MIN $CRON_HOUR * * * cd $SCRIPT_DIR && $VENV_DIR/bin/python $PYTHON_SCRIPT --waitlist --time \"$slot\" >> $SCRIPT_DIR/booking.log 2>&1 $CRON_MARKER"
        CRON_CONTENT="$CRON_CONTENT
$CRON_LINE"
        echo "  - $slot daily (cron: $CRON_MIN $CRON_HOUR * * *)"
    done

    echo "$CRON_CONTENT" | crontab -

    echo
    echo "View with:   crontab -l"
    echo "Remove with: crontab -l | grep -v 'pine-lake-tennis-booker' | crontab -"
fi

# --- Done ---
echo
echo "==================================="
echo "Installation complete!"
echo "==================================="
echo
echo "Quick start:"
echo "  # Dry run (test without booking)"
echo "  $VENV_DIR/bin/python $PYTHON_SCRIPT --dry-run"
echo
echo "  # Book now"
echo "  $VENV_DIR/bin/python $PYTHON_SCRIPT"
echo
echo "Logs: $SCRIPT_DIR/booking.log"
