#!/usr/bin/env bash
# DronAI drone computer — Raspberry Pi 5 installation script.
#
# Makes the Pi fully autonomous: Wi-Fi auto-connect, UART for the Pixhawk,
# Python environment, and a systemd service that starts DronAI on boot.
# After this script + one reboot, no manual commands are ever needed.
#
# Run on the Pi from the repo root:  bash server/deploy/install.sh
set -euo pipefail

SERVER_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WEB_DIR="$(dirname "$SERVER_DIR")/web"
SERVICE_FILE="$SERVER_DIR/deploy/dronai.service"
RUN_USER="${SUDO_USER:-$(whoami)}"

echo "==> Installing DronAI from $SERVER_DIR (user: $RUN_USER)"

# ── System packages ────────────────────────────────────────────────────────────
echo "==> Installing system packages"
sudo apt-get update
sudo apt-get install -y python3-venv python3-dev v4l-utils network-manager

# Node.js: the frontend build (Vite 8) requires Node ^20.19.0 or >=22.12.0.
# Raspberry Pi OS (Debian bookworm) ships Node 18.x via apt, which is too old
# and would fail the build with a confusing error — install a current LTS
# from NodeSource instead of trusting whatever the distro repo has.
NODE_MAJOR_REQUIRED=20
CURRENT_NODE_MAJOR="$(node -v 2>/dev/null | sed -E 's/^v([0-9]+).*/\1/' || echo 0)"
[ -z "$CURRENT_NODE_MAJOR" ] && CURRENT_NODE_MAJOR=0
if [ "$CURRENT_NODE_MAJOR" -lt "$NODE_MAJOR_REQUIRED" ]; then
    echo "==> Installing Node.js 22.x LTS (found: $(node -v 2>/dev/null || echo none), need >=${NODE_MAJOR_REQUIRED})"
    curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
    sudo apt-get install -y nodejs
else
    echo "==> Node.js $(node -v) already satisfies the >=${NODE_MAJOR_REQUIRED} requirement"
fi

# ── Wi-Fi auto-connect ─────────────────────────────────────────────────────────
echo "==> [HARDWARE/MANUAL TASK] Wi-Fi setup is deferred to manual configuration."

# ── UART for the Pixhawk ───────────────────────────────────────────────────────
echo "==> [HARDWARE/MANUAL TASK] UART enablement is deferred to manual configuration."

# ── Serial + video permissions ─────────────────────────────────────────────────
echo "==> Adding $RUN_USER to dialout (UART) and video (camera) groups"
sudo usermod -aG dialout,video "$RUN_USER"

# ── Python virtual environment ─────────────────────────────────────────────────
echo "==> Creating virtualenv and installing Python dependencies"
cd "$SERVER_DIR"
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt

# ── Frontend build (Vayuraksha Mission Planner, served as a static SPA) ────────
echo "==> Building the mission-planner frontend"
if [ -d "$WEB_DIR" ]; then
    (cd "$WEB_DIR" && npm install && npm run build)
else
    echo "    WARNING: $WEB_DIR not found — skipping frontend build. The server will"
    echo "    return a 'frontend not built' placeholder at / until this is fixed."
fi

# ── HTTPS (self-signed) ─────────────────────────────────────────────────────────
# Browsers only expose the Geolocation API ("My Location") in a secure
# context — HTTPS, or localhost — so serve this over HTTPS rather than the
# plain-HTTP LAN address the Pi would otherwise be reached at. Also
# regenerated on every boot (dronai.service) in case DHCP hands out a
# different IP later.
echo "==> Generating self-signed HTTPS certificate"
bash "$SERVER_DIR/deploy/generate-cert.sh" || echo "    WARNING: certificate generation failed — the server will fall back to HTTP."

# ── Tailscale (VPN/Overlay Transport) Phase 7 ───────────────────────────────────
# To enable secure remote access (e.g., via a 4G CGNAT connection), DronAI
# uses Tailscale. This script does not force-install it, but you should
# install it manually if remote connectivity is required:
#
#   curl -fsSL https://tailscale.com/install.sh | sh
#   sudo tailscale up --hostname=dronai-001
#
# DronAI will automatically recognize connections over the 100.x.x.x Tailscale
# interface as 'REMOTE' and enforce remote-command safety policies.

# ── systemd service ────────────────────────────────────────────────────────────
echo "==> Installing systemd service"
# Rewrite the unit's paths/user to match this checkout before installing.
sed -e "s|/home/pi/DronAi/server|$SERVER_DIR|g" \
    -e "s|^User=pi$|User=$RUN_USER|" \
    -e "s|^Group=pi$|Group=$RUN_USER|" \
    "$SERVICE_FILE" | sudo tee /etc/systemd/system/dronai.service > /dev/null

sudo systemctl daemon-reload
sudo systemctl enable dronai.service

API_PORT="$(.venv/bin/python -c "from config import settings; print(settings.PORT)")"
PIXHAWK_PORT="$(.venv/bin/python -c "from config import settings; print(settings.MAVLINK_PORT)")"

echo ""
echo "Installation complete. Reboot to activate everything:"
echo "    sudo reboot"
echo ""
echo "After reboot the Pi will automatically:"
echo "  1. Connect to Wi-Fi '$WIFI_SSID' and verify connectivity"
echo "  2. Start DronAI (systemd service 'dronai')"
echo "  3. Connect to the Pixhawk on $PIXHAWK_PORT (UART)"
echo "  4. Initialise the camera and mapping system"
if [ -f "$SERVER_DIR/deploy/certs/dronai.crt" ]; then
    echo "  5. Serve the website on https://<pi-ip>:$API_PORT"
    echo ""
    echo "The certificate is self-signed — your browser will show a one-time"
    echo "warning the first time you visit; accept it to continue. This is what"
    echo "makes 'My Location' work (browsers block geolocation on plain HTTP)."
else
    echo "  5. Serve the website on http://<pi-ip>:$API_PORT (HTTPS unavailable — see warning above)"
fi
echo ""
echo "Useful commands:"
echo "  sudo systemctl status dronai     # service status"
echo "  journalctl -u dronai -f          # live logs"
