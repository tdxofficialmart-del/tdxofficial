#!/bin/bash
# Installation Script for Bot Hosting System on Nextcloud
# Run as root or with sudo

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Configuration
APP_DIR="/var/www/nextcloud/apps/bot-host"
SERVICE_NAME="bot-host"
WEB_USER="www-data"

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}  Bot Hosting System - Installer${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""

# Check if running as root
if [[ $EUID -ne 0 ]]; then
   echo -e "${RED}This script must be run as root (use sudo)${NC}"
   exit 1
fi

# Check if Nextcloud exists
if [[ ! -d "/var/www/nextcloud" ]]; then
    echo -e "${YELLOW}Warning: /var/www/nextcloud not found. Continue anyway? (y/N)${NC}"
    read -r response
    if [[ ! "$response" =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# Create app directory
echo -e "${GREEN}[1/7] Creating application directory...${NC}"
mkdir -p "$APP_DIR"
cd "$APP_DIR"

# Copy files (assumes they're in current directory or /workspace/app)
SOURCE_DIR="/workspace/app"
if [[ ! -f "$SOURCE_DIR/bot_host.py" ]]; then
    echo -e "${RED}Source files not found in $SOURCE_DIR${NC}"
    exit 1
fi

cp "$SOURCE_DIR/bot_host.py" "$APP_DIR/"
cp "$SOURCE_DIR/requirements.txt" "$APP_DIR/"
cp "$SOURCE_DIR/bot-host.service" "$APP_DIR/"
cp "$SOURCE_DIR/sample_bot_template.py" "$APP_DIR/"
cp "$SOURCE_DIR/DEPLOYMENT.md" "$APP_DIR/"

# Create subdirectories
mkdir -p "$APP_DIR/hosted_bots"
mkdir -p "$APP_DIR/logs"

echo -e "${GREEN}[2/7] Setting up Python virtual environment...${NC}"
python3 -m venv "$APP_DIR/venv"
source "$APP_DIR/venv/bin/activate"
pip install --upgrade pip
pip install -r "$APP_DIR/requirements.txt"

echo -e "${GREEN}[3/7] Setting permissions...${NC}"
chown -R "$WEB_USER:$WEB_USER" "$APP_DIR"
chmod +x "$APP_DIR/bot_host.py"
chmod 755 "$APP_DIR/hosted_bots" "$APP_DIR/logs"

echo -e "${GREEN}[4/7] Installing systemd service...${NC}"
cp "$APP_DIR/bot-host.service" "/etc/systemd/system/$SERVICE_NAME.service"
systemctl daemon-reload

echo -e "${GREEN}[5/7] Enabling and starting service...${NC}"
systemctl enable "$SERVICE_NAME"
systemctl start "$SERVICE_NAME"

echo -e "${GREEN}[6/7] Waiting for service to start...${NC}"
sleep 3

echo -e "${GREEN}[7/7] Checking service status...${NC}"
if systemctl is-active --quiet "$SERVICE_NAME"; then
    echo -e "${GREEN}✅ Service is running!${NC}"
else
    echo -e "${RED}❌ Service failed to start. Check logs:${NC}"
    echo "  journalctl -u $SERVICE_NAME -f"
    exit 1
fi

echo ""
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}  Installation Complete!${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo -e "Main bot: ${YELLOW}@tdxhostingbot${NC} (token: 9146601374:AAH6r_AHcN41XOo31mcxFhEkzzuWna7gDM4)"
echo -e "Admin ID: ${YELLOW}8764831323${NC}"
echo ""
echo "Next steps:"
echo "1. Send a .py bot file to @tdxhostingbot from admin account"
echo "2. Use /list to see hosted bots"
echo "3. Use /start_bot @username, /stop_bot @username, etc."
echo ""
echo "Logs:"
echo "  Main:  journalctl -u $SERVICE_NAME -f"
echo "  Host:  tail -f $APP_DIR/logs/host.log"
echo "  Bots:  tail -f $APP_DIR/logs/<botname>.log"
echo ""
echo "Config files:"
echo "  $APP_DIR/bot_registry.json"
echo "  $APP_DIR/bot_pids.json"
echo ""
echo -e "${YELLOW}To update bot token/username, edit bot_host.py directly${NC}"