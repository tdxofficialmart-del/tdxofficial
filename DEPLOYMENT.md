# Bot Hosting System - Deployment Guide for Nextcloud

## Overview
This system allows you to host multiple Telegram bots by simply uploading `.py` files to **@tdxhostingbot** (your main controller bot).

## Architecture
```
Nextcloud Server
├── bot-host/                 # Main hosting directory
│   ├── bot_host.py          # Main controller (tdxhostingbot)
│   ├── hosted_bots/         # Uploaded bot files (auto-managed)
│   │   ├── bot1.py
│   │   ├── bot2.py
│   │   └── ...
│   ├── logs/                # Bot logs
│   │   ├── host.log         # Main bot logs
│   │   ├── bot1.log         # Child bot logs
│   │   └── ...
│   ├── bot_registry.json    # Bot metadata registry
│   ├── bot_pids.json        # Process IDs
│   ├── venv/                # Python virtual environment
│   └── requirements.txt     # Dependencies
```

## Quick Deployment

### 1. Prepare Nextcloud App Directory
```bash
# SSH into your Nextcloud server
cd /var/www/nextcloud/apps

# Create app directory
mkdir -p bot-host
cd bot-host
```

### 2. Upload Files
Upload these files to `/var/www/nextcloud/apps/bot-host/`:
- `bot_host.py` (main controller)
- `requirements.txt`
- `bot-host.service` (systemd service)

### 3. Setup Python Environment
```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 4. Configure Permissions
```bash
# Set ownership to web server user (adjust for your setup)
chown -R www-data:www-data /var/www/nextcloud/apps/bot-host
chmod +x bot_host.py
```

### 5. Install Systemd Service
```bash
# Copy service file
sudo cp bot-host.service /etc/systemd/system/

# Reload systemd
sudo systemctl daemon-reload

# Enable and start
sudo systemctl enable bot-host
sudo systemctl start bot-host

# Check status
sudo systemctl status bot-host
```

### 6. Verify Deployment
```bash
# Check logs
sudo journalctl -u bot-host -f

# Or check host logs directly
tail -f /var/www/nextcloud/apps/bot-host/logs/host.log
```

## Usage

### For Admin (User ID: 8764831323)

1. **Start the controller bot**: The systemd service runs `@tdxhostingbot` automatically

2. **Host a new bot**:
   - Prepare your bot Python file (use `sample_bot_template.py` as reference)
   - **Important**: Your bot file MUST contain:
     ```python
     BOT_TOKEN = "your_token_from_botfather"
     BOT_USERNAME = "yourbotusername"  # Without @
     ```
   - Send the `.py` file to `@tdxhostingbot` via Telegram

3. **Manage hosted bots**:
   ```
   /list              - List all hosted bots
   /start_bot @name   - Start a bot
   /stop_bot @name    - Stop a bot
   /restart_bot @name - Restart a bot
   /delete_bot @name  - Delete a bot completely
   /logs @name        - View bot logs (last 50 lines)
   /logs @name 100    - View last 100 lines
   /status @name      - Detailed status
   ```

### Bot Update System
When you upload a `.py` file with the **same BOT_USERNAME** as an existing bot:
1. The old bot is automatically stopped
2. The old file is replaced with the new one
3. The new version is started automatically

This allows seamless updates without manual intervention.

## Bot File Requirements

Your uploaded `.py` file must include:

```python
# Required - for token detection
BOT_TOKEN = "123456:ABC-DEF..."  # or TOKEN = "..."

# Required - for username detection
BOT_USERNAME = "mybot"  # or USERNAME = "mybot" or @mybot_bot in code

# Your bot logic here...
```

Supported token patterns:
- `BOT_TOKEN = "..."`
- `TOKEN = "..."`
- `Application.builder().token("...")`

Supported username patterns:
- `BOT_USERNAME = "..."`
- `USERNAME = "..."`
- `@mybot_bot` anywhere in code

## Directory Structure After Deployment

```
/var/www/nextcloud/apps/bot-host/
├── bot_host.py
├── requirements.txt
├── bot-host.service
├── sample_bot_template.py
├── DEPLOYMENT.md
├── venv/
├── hosted_bots/
│   ├── tdxprivt_bot.py      # Your example bot
│   └── another_bot.py
├── logs/
│   ├── host.log
│   ├── tdxprivt_bot.log
│   └── another_bot.log
├── bot_registry.json
└── bot_pids.json
```

## Monitoring & Maintenance

### View Main Logs
```bash
# Systemd logs
sudo journalctl -u bot-host -f

# Application logs
tail -f /var/www/nextcloud/apps/bot-host/logs/host.log
```

### View Child Bot Logs
```bash
tail -f /var/www/nextcloud/apps/bot-host/logs/tdxprivt_bot.log
```

### Restart Main Controller
```bash
sudo systemctl restart bot-host
```

### Update Dependencies
```bash
cd /var/www/nextcloud/apps/bot-host
source venv/bin/activate
pip install -r requirements.txt --upgrade
sudo systemctl restart bot-host
```

## Security Notes

1. **Admin Only**: Only user ID `8764831323` can control the system
2. **Process Isolation**: Each bot runs in its own process group
3. **File Permissions**: Bot files are owned by `www-data` user
4. **No Shell Access**: Bots cannot execute arbitrary shell commands

## Troubleshooting

### Bot Fails to Start
1. Check logs: `/logs @botname`
2. Verify token format in uploaded file
3. Ensure bot file has valid Python syntax

### Main Controller Won't Start
```bash
# Check systemd status
sudo systemctl status bot-host

# Check for port conflicts (if using webhook)
# Check token validity
```

### Permission Errors
```bash
# Fix permissions
sudo chown -R www-data:www-data /var/www/nextcloud/apps/bot-host
sudo chmod -R 755 /var/www/nextcloud/apps/bot-host
```

## Backup & Restore

### Backup
```bash
# Backup registry and bot files
tar -czf bot-host-backup-$(date +%Y%m%d).tar.gz \
  /var/www/nextcloud/apps/bot-host/hosted_bots \
  /var/www/nextcloud/apps/bot-host/bot_registry.json \
  /var/www/nextcloud/apps/bot-host/bot_pids.json
```

### Restore
```bash
# Stop service
sudo systemctl stop bot-host

# Extract backup
tar -xzf bot-host-backup-YYYYMMDD.tar.gz -C /

# Restart
sudo systemctl start bot-host
```

## Support

For issues:
1. Check `logs/host.log` for main controller errors
2. Check `logs/<botname>.log` for child bot errors
3. Use `/status @botname` for detailed diagnostics