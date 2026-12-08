#!/usr/bin/env python3
"""
Telegram Bot Hosting System - Single File Deployment
=====================================================
Main controller: @tdxhostingbot (token: 9146601374:AAH6r_AHcN41XOo31mcxFhEkzzuWna7gDM4)
Admin only: 8764831323

Features:
- Upload .py files to host child bots
- Auto-detect BOT_TOKEN and BOT_USERNAME from file
- Duplicate username = auto-update (stop old, replace, start new)
- Process isolation with separate logs
- Admin commands: /list, /start_bot, /stop_bot, /restart_bot, /delete_bot, /logs, /status
- Auto-install requirements on first run

Usage:
1. Run: python3 tdx_hosting_bot.py
2. Send .py bot files to @tdxhostingbot from admin account
3. Manage with commands above
"""

import os
import sys
import asyncio
import logging
import subprocess
import signal
import json
import re
import shutil
import importlib.util
from pathlib import Path
from datetime import datetime
from typing import Dict, Optional, List
from dataclasses import dataclass, asdict

# ==================== AUTO REQUIREMENTS INSTALLER ====================
def install_requirements():
    """Auto-install required packages on first run."""
    required = {
        'telegram': 'python-telegram-bot==21.4',
    }
    
    missing = []
    for module, package in required.items():
        try:
            importlib.import_module(module)
        except ImportError:
            missing.append(package)
    
    if missing:
        print(f"Installing missing packages: {', '.join(missing)}")
        try:
            subprocess.check_call([sys.executable, '-m', 'pip', 'install', *missing, '-q'])
            print("✅ Requirements installed successfully")
        except subprocess.CalledProcessError as e:
            print(f"❌ Failed to install requirements: {e}")
            sys.exit(1)

# Install requirements before importing telegram
install_requirements()

# Now import telegram modules
from telegram import Update, Document, User
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

# ==================== CONFIGURATION ====================
BOT_TOKEN = "9146601374:AAH6r_AHcN41XOo31mcxFhEkzzuWna7gDM4"
ADMIN_ID = 8764831323
BOT_USERNAME = "tdxhostingbot"

# Directories (relative to script location)
BASE_DIR = Path(__file__).parent.absolute()
BOTS_DIR = BASE_DIR / "hosted_bots"
LOGS_DIR = BASE_DIR / "logs"
CONFIG_FILE = BASE_DIR / "bot_registry.json"
PID_FILE = BASE_DIR / "bot_pids.json"

# Ensure directories exist
BOTS_DIR.mkdir(exist_ok=True)
LOGS_DIR.mkdir(exist_ok=True)

# ==================== LOGGING SETUP ====================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler(LOGS_DIR / "host.log"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)


# ==================== DATA MODELS ====================
@dataclass
class BotInfo:
    """Information about a hosted bot."""
    username: str
    token: str
    file_path: str
    pid: Optional[int] = None
    status: str = "stopped"  # running, stopped, error
    started_at: Optional[str] = None
    updated_at: Optional[str] = None
    error_message: Optional[str] = None

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "BotInfo":
        return cls(**data)


# ==================== BOT REGISTRY ====================
class BotRegistry:
    """Manages the registry of hosted bots."""

    def __init__(self, config_file: Path):
        self.config_file = config_file
        self.bots: Dict[str, BotInfo] = {}
        self.load()

    def load(self):
        """Load registry from JSON file."""
        if self.config_file.exists():
            try:
                with open(self.config_file, "r") as f:
                    data = json.load(f)
                self.bots = {k: BotInfo.from_dict(v) for k, v in data.items()}
                logger.info(f"Loaded {len(self.bots)} bots from registry")
            except Exception as e:
                logger.error(f"Failed to load registry: {e}")
                self.bots = {}
        else:
            self.bots = {}

    def save(self):
        """Save registry to JSON file."""
        try:
            with open(self.config_file, "w") as f:
                json.dump({k: v.to_dict() for k, v in self.bots.items()}, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save registry: {e}")

    def get(self, username: str) -> Optional[BotInfo]:
        return self.bots.get(username.lower())

    def add(self, bot_info: BotInfo):
        self.bots[bot_info.username.lower()] = bot_info
        self.save()

    def remove(self, username: str) -> bool:
        key = username.lower()
        if key in self.bots:
            del self.bots[key]
            self.save()
            return True
        return False

    def list_all(self) -> List[BotInfo]:
        return list(self.bots.values())


# ==================== PROCESS MANAGER ====================
class ProcessManager:
    """Manages child bot processes."""

    def __init__(self, registry: BotRegistry, pid_file: Path):
        self.registry = registry
        self.pid_file = pid_file
        self.processes: Dict[str, subprocess.Popen] = {}
        self.load_pids()

    def load_pids(self):
        """Load saved PIDs and verify processes are still alive."""
        if self.pid_file.exists():
            try:
                with open(self.pid_file, "r") as f:
                    pids = json.load(f)
                for username, pid in pids.items():
                    if self.is_process_alive(pid):
                        bot_info = self.registry.get(username)
                        if bot_info:
                            # SECURITY: Kill any process claiming to be the main bot
                            if username == BOT_USERNAME or bot_info.token == BOT_TOKEN:
                                logger.warning(f"Killing unauthorized main-bot process: @{username} (PID: {pid})")
                                try:
                                    os.killpg(os.getpgid(pid), signal.SIGKILL)
                                except Exception:
                                    pass
                                continue
                            bot_info.pid = pid
                            bot_info.status = "running"
                            # Preserve original started_at if exists, otherwise set to now
                            if not bot_info.started_at:
                                bot_info.started_at = datetime.now().isoformat()
                self.registry.save()
            except Exception as e:
                logger.error(f"Failed to load PIDs: {e}")

    def save_pids(self):
        """Save current PIDs to file."""
        pids = {username: info.pid for username, info in self.registry.bots.items() if info.pid}
        try:
            with open(self.pid_file, "w") as f:
                json.dump(pids, f)
        except Exception as e:
            logger.error(f"Failed to save PIDs: {e}")

    @staticmethod
    def is_process_alive(pid: int) -> bool:
        """Check if a process is still running."""
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False

    def start_bot(self, bot_info: BotInfo) -> bool:
        """Start a bot process."""
        if bot_info.pid and self.is_process_alive(bot_info.pid):
            logger.warning(f"Bot @{bot_info.username} already running (PID: {bot_info.pid})")
            return False

        # Prepare environment
        env = os.environ.copy()
        env["BOT_TOKEN"] = bot_info.token
        env["BOT_USERNAME"] = bot_info.username

        # Create log file for this bot
        log_file = LOGS_DIR / f"{bot_info.username}.log"
        log_handle = open(log_file, "a")
        log_handle.write(f"\n=== Started at {datetime.now().isoformat()} ===\n")
        log_handle.flush()

        try:
            # Start the bot process
            proc = subprocess.Popen(
                [sys.executable, bot_info.file_path],
                env=env,
                stdout=log_handle,
                stderr=subprocess.STDOUT,
                start_new_session=True,  # Create new process group
            )

            self.processes[bot_info.username] = proc
            bot_info.pid = proc.pid
            bot_info.status = "running"
            bot_info.started_at = datetime.now().isoformat()
            bot_info.error_message = None
            self.registry.save()
            self.save_pids()

            logger.info(f"Started bot @{bot_info.username} (PID: {proc.pid})")
            return True

        except Exception as e:
            log_handle.close()
            bot_info.status = "error"
            bot_info.error_message = str(e)
            self.registry.save()
            logger.error(f"Failed to start bot @{bot_info.username}: {e}")
            return False

    def stop_bot(self, username: str) -> bool:
        """Stop a bot process gracefully."""
        bot_info = self.registry.get(username)
        if not bot_info or not bot_info.pid:
            return False

        if not self.is_process_alive(bot_info.pid):
            bot_info.pid = None
            bot_info.status = "stopped"
            self.registry.save()
            self.save_pids()
            return True

        try:
            # Send SIGTERM to the process group
            os.killpg(os.getpgid(bot_info.pid), signal.SIGTERM)

            # Wait for process to terminate
            proc = self.processes.get(username)
            if proc:
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    # Force kill if needed
                    os.killpg(os.getpgid(bot_info.pid), signal.SIGKILL)
                    proc.wait()

            bot_info.pid = None
            bot_info.status = "stopped"
            bot_info.started_at = None
            self.registry.save()
            self.save_pids()

            if username in self.processes:
                del self.processes[username]

            logger.info(f"Stopped bot @{username}")
            return True

        except Exception as e:
            logger.error(f"Failed to stop bot @{username}: {e}")
            return False

    def restart_bot(self, username: str) -> bool:
        """Restart a bot (stop then start)."""
        bot_info = self.registry.get(username)
        if not bot_info:
            return False

        self.stop_bot(username)
        return self.start_bot(bot_info)


# ==================== BOT FILE PARSER ====================
class BotFileParser:
    """Parses uploaded Python files to extract bot token and username."""

    TOKEN_PATTERNS = [
        r'["\']?BOT_TOKEN["\']?\s*[:=]\s*["\']([^"\']+)["\']',
        r'["\']?TOKEN["\']?\s*[:=]\s*["\']([^"\']+)["\']',
        r'bot\s*=\s*telegram\.Bot\s*\(\s*token\s*=\s*["\']([^"\']+)["\']',
        r'Application\.builder\(\)\.token\s*\(\s*["\']([^"\']+)["\']',
    ]

    USERNAME_PATTERNS = [
        r'["\']?BOT_USERNAME["\']?\s*[:=]\s*["\']([^"\']+)["\']',
        r'["\']?USERNAME["\']?\s*[:=]\s*["\']([^"\']+)["\']',
        r'@(\w+_bot)',
        r'username\s*[:=]\s*["\']@?(\w+_bot)["\']',
    ]

    @classmethod
    def extract_token(cls, content: str) -> Optional[str]:
        for pattern in cls.TOKEN_PATTERNS:
            matches = re.findall(pattern, content, re.IGNORECASE)
            if matches:
                token = matches[0]
                if ":" in token and len(token) > 30:
                    return token
        return None

    @classmethod
    def extract_username(cls, content: str) -> Optional[str]:
        for pattern in cls.USERNAME_PATTERNS:
            matches = re.findall(pattern, content, re.IGNORECASE)
            if matches:
                username = matches[0]
                if not username.startswith("@"):
                    username = "@" + username
                return username.lower()
        return None

    @classmethod
    def parse_file(cls, file_path: Path) -> tuple[Optional[str], Optional[str]]:
        try:
            content = file_path.read_text(encoding="utf-8")
            token = cls.extract_token(content)
            username = cls.extract_username(content)
            return token, username
        except Exception as e:
            logger.error(f"Failed to parse file {file_path}: {e}")
            return None, None


# ==================== MAIN HOST BOT ====================
class HostBot:
    """Main hosting bot (tdxhostingbot)."""

    def __init__(self):
        self.registry = BotRegistry(CONFIG_FILE)
        self.process_manager = ProcessManager(self.registry, PID_FILE)
        self.application = None

    def is_admin(self, user: User) -> bool:
        return user.id == ADMIN_ID

    async def admin_only(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
        if not self.is_admin(update.effective_user):
            await update.message.reply_text("⛔ Admin only. You are not authorized.")
            return False
        return True

    # ---- Command Handlers ----

    async def cmd_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not await self.admin_only(update, context):
            return

        text = (
            f"🤖 <b>Bot Hosting System</b>\n\n"
            f"Welcome, Admin! Send me a <b>.py file</b> to host a new bot.\n\n"
            f"<b>Commands:</b>\n"
            f"/list - List all hosted bots\n"
            f"/start_bot @username - Start a bot\n"
            f"/stop_bot @username - Stop a bot\n"
            f"/restart_bot @username - Restart a bot\n"
            f"/delete_bot @username - Delete a bot\n"
            f"/logs @username - View bot logs (last 50 lines)\n"
            f"/logs @username 100 - View last 100 lines\n"
            f"/status @username - Check bot status\n"
            f"/help - Show this help"
        )
        await update.message.reply_html(text)

    async def cmd_help(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        await self.cmd_start(update, context)

    async def cmd_list(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not await self.admin_only(update, context):
            return

        bots = self.registry.list_all()
        if not bots:
            await update.message.reply_text("📭 No bots hosted yet. Send a .py file to add one.")
            return

        text = "📋 <b>Hosted Bots:</b>\n\n"
        for bot in bots:
            status_emoji = {"running": "🟢", "stopped": "🔴", "error": "⚠️"}.get(bot.status, "⚪")
            text += (
                f"{status_emoji} <b>@{bot.username}</b>\n"
                f"   Status: {bot.status.capitalize()}\n"
                f"   File: {Path(bot.file_path).name}\n"
            )
            if bot.started_at:
                text += f"   Started: {bot.started_at[:19].replace('T', ' ')}\n"
            if bot.error_message:
                text += f"   Error: {bot.error_message[:100]}\n"
            text += "\n"

        await update.message.reply_html(text)

    async def cmd_start_bot(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not await self.admin_only(update, context):
            return

        if not context.args:
            await update.message.reply_text("Usage: /start_bot @username")
            return

        username = context.args[0].lstrip("@").lower()
        bot_info = self.registry.get(username)

        if not bot_info:
            await update.message.reply_text(f"❌ Bot @{username} not found.")
            return

        if bot_info.status == "running":
            await update.message.reply_text(f"⚠️ Bot @{username} is already running.")
            return

        await update.message.reply_text(f"🚀 Starting @{username}...")
        success = self.process_manager.start_bot(bot_info)

        if success:
            await update.message.reply_text(f"✅ Bot @{username} started successfully!")
        else:
            await update.message.reply_text(f"❌ Failed to start @{username}. Check logs.")

    async def cmd_stop_bot(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not await self.admin_only(update, context):
            return

        if not context.args:
            await update.message.reply_text("Usage: /stop_bot @username")
            return

        username = context.args[0].lstrip("@").lower()
        bot_info = self.registry.get(username)

        if not bot_info:
            await update.message.reply_text(f"❌ Bot @{username} not found.")
            return

        if bot_info.status != "running":
            await update.message.reply_text(f"⚠️ Bot @{username} is not running.")
            return

        await update.message.reply_text(f"🛑 Stopping @{username}...")
        success = self.process_manager.stop_bot(username)

        if success:
            await update.message.reply_text(f"✅ Bot @{username} stopped.")
        else:
            await update.message.reply_text(f"❌ Failed to stop @{username}.")

    async def cmd_restart_bot(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not await self.admin_only(update, context):
            return

        if not context.args:
            await update.message.reply_text("Usage: /restart_bot @username")
            return

        username = context.args[0].lstrip("@").lower()
        bot_info = self.registry.get(username)

        if not bot_info:
            await update.message.reply_text(f"❌ Bot @{username} not found.")
            return

        await update.message.reply_text(f"🔄 Restarting @{username}...")
        success = self.process_manager.restart_bot(username)

        if success:
            await update.message.reply_text(f"✅ Bot @{username} restarted!")
        else:
            await update.message.reply_text(f"❌ Failed to restart @{username}.")

    async def cmd_delete_bot(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not await self.admin_only(update, context):
            return

        if not context.args:
            await update.message.reply_text("Usage: /delete_bot @username")
            return

        username = context.args[0].lstrip("@").lower()
        bot_info = self.registry.get(username)

        if not bot_info:
            await update.message.reply_text(f"❌ Bot @{username} not found.")
            return

        # Stop if running
        if bot_info.status == "running":
            self.process_manager.stop_bot(username)

        # Delete the bot file
        try:
            file_path = Path(bot_info.file_path)
            if file_path.exists():
                file_path.unlink()
        except Exception as e:
            logger.error(f"Failed to delete bot file: {e}")

        # Remove from registry
        self.registry.remove(username)
        await update.message.reply_text(f"🗑️ Bot @{username} deleted completely.")

    async def cmd_logs(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not await self.admin_only(update, context):
            return

        if not context.args:
            await update.message.reply_text("Usage: /logs @username [lines]")
            return

        username = context.args[0].lstrip("@").lower()
        lines = int(context.args[1]) if len(context.args) > 1 else 50

        log_file = LOGS_DIR / f"{username}.log"
        if not log_file.exists():
            await update.message.reply_text(f"📭 No logs found for @{username}.")
            return

        try:
            content = log_file.read_text(encoding="utf-8")
            last_lines = "\n".join(content.splitlines()[-lines:])
            await update.message.reply_text(
                f"📄 <b>Last {lines} lines for @{username}:</b>\n\n<pre>{last_lines}</pre>",
                parse_mode="HTML"
            )
        except Exception as e:
            await update.message.reply_text(f"❌ Failed to read logs: {e}")

    async def cmd_status(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not await self.admin_only(update, context):
            return

        if not context.args:
            await update.message.reply_text("Usage: /status @username")
            return

        username = context.args[0].lstrip("@").lower()
        bot_info = self.registry.get(username)

        if not bot_info:
            await update.message.reply_text(f"❌ Bot @{username} not found.")
            return

        # Verify process
        is_alive = False
        if bot_info.pid:
            is_alive = self.process_manager.is_process_alive(bot_info.pid)
            if not is_alive and bot_info.status == "running":
                bot_info.status = "stopped"
                bot_info.pid = None
                self.registry.save()

        text = (
            f"📊 <b>Status for @{bot_info.username}</b>\n\n"
            f"Status: {bot_info.status.capitalize()}\n"
            f"Process Alive: {'Yes' if is_alive else 'No'}\n"
            f"PID: {bot_info.pid or 'N/A'}\n"
            f"File: {bot_info.file_path}\n"
        )
        if bot_info.started_at:
            text += f"Started: {bot_info.started_at[:19].replace('T', ' ')}\n"
        if bot_info.updated_at:
            text += f"Last Updated: {bot_info.updated_at[:19].replace('T', ' ')}\n"
        if bot_info.error_message:
            text += f"Error: {bot_info.error_message}\n"

        await update.message.reply_html(text)

    # ---- File Handler ----

    async def handle_document(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not await self.admin_only(update, context):
            return

        document: Document = update.message.document
        if not document:
            return

        file_name = document.file_name or ""
        if not file_name.endswith(".py"):
            await update.message.reply_text("❌ Only .py files are accepted.")
            return

        # Download file
        file = await context.bot.get_file(document.file_id)
        file_bytes = await file.download_as_bytearray()

        # Save to temporary location for parsing
        temp_path = BOTS_DIR / f"temp_{file_name}"
        temp_path.write_bytes(file_bytes)

        # Parse for token and username
        token, username = BotFileParser.parse_file(temp_path)

        if not token:
            temp_path.unlink(missing_ok=True)
            await update.message.reply_text(
                "❌ Could not find bot token in file.\n"
                "Make sure your file contains one of:\n"
                "• BOT_TOKEN = 'your_token'\n"
                "• TOKEN = 'your_token'\n"
                "• Application.builder().token('your_token')"
            )
            return

        if not username:
            temp_path.unlink(missing_ok=True)
            await update.message.reply_text(
                "❌ Could not find bot username in file.\n"
                "Make sure your file contains one of:\n"
                "• BOT_USERNAME = '@yourbot'\n"
                "• USERNAME = '@yourbot'\n"
                "• @yourbot_bot in the code"
            )
            return

        # Normalize username
        username = username.lstrip("@").lower()

        # ===== SECURITY CHECKS =====
        # 1. Prevent hosting the main controller bot itself
        if token == BOT_TOKEN:
            temp_path.unlink(missing_ok=True)
            await update.message.reply_text(
                "⛔ <b>Blocked:</b> This file uses the main controller bot's token.\n"
                "You cannot host @tdxhostingbot as a child bot.\n"
                "Use a <b>different bot token</b> from @BotFather for your bot.",
                parse_mode="HTML"
            )
            return

        # 2. Reserve main bot username
        if username == BOT_USERNAME:
            temp_path.unlink(missing_ok=True)
            await update.message.reply_text(
                f"⛔ <b>Reserved:</b> Username <b>@{BOT_USERNAME}</b> is reserved for the main controller.\n"
                "Please use a different username for your bot.",
                parse_mode="HTML"
            )
            return

        # 3. Prevent token collision with already hosted bots (different username but same token)
        for existing_bot in self.registry.list_all():
            if existing_bot.token == token and existing_bot.username != username:
                temp_path.unlink(missing_ok=True)
                await update.message.reply_text(
                    f"⛔ <b>Token Conflict:</b> This token is already used by <b>@{existing_bot.username}</b>.\n"
                    "Each bot must have a unique token from @BotFather.",
                    parse_mode="HTML"
                )
                return

        # Check if bot with this username already exists (update case)
        existing_bot = self.registry.get(username)
        is_update = existing_bot is not None

        if is_update:
            # For updates, verify the token matches (prevent token hijacking)
            if existing_bot.token != token:
                temp_path.unlink(missing_ok=True)
                await update.message.reply_text(
                    f"⛔ <b>Token Mismatch:</b> Cannot update @{username} with a different token.\n"
                    f"Current token: <code>{existing_bot.token[:10]}...{existing_bot.token[-5:]}</code>\n"
                    f"New token: <code>{token[:10]}...{token[-5:]}</code>\n"
                    "Delete the bot first if you want to change its token.",
                    parse_mode="HTML"
                )
                return

            await update.message.reply_text(
                f"🔄 Updating existing bot @{username}...\n"
                f"Stopping old version and replacing with new file."
            )
            # Stop existing bot
            self.process_manager.stop_bot(username)
            # Delete old file
            try:
                Path(existing_bot.file_path).unlink(missing_ok=True)
            except Exception:
                pass
        else:
            await update.message.reply_text(f"📥 New bot detected: @{username}\nSaving and starting...")

        # Save the new file
        final_path = BOTS_DIR / f"{username}.py"
        try:
            shutil.move(str(temp_path), str(final_path))
        except Exception as e:
            logger.error(f"Failed to move file: {e}")
            await update.message.reply_text(f"❌ Failed to save file: {e}")
            return

        # Create/update bot info
        bot_info = BotInfo(
            username=username,
            token=token,
            file_path=str(final_path),
            status="stopped",
            updated_at=datetime.now().isoformat(),
        )
        self.registry.add(bot_info)

        # Start the bot
        success = self.process_manager.start_bot(bot_info)

        if success:
            action = "updated and started" if is_update else "hosted and started"
            await update.message.reply_text(
                f"✅ Bot @{username} successfully {action}!\n"
                f"📁 File: {final_path.name}\n"
                f"🆔 PID: {bot_info.pid}"
            )
        else:
            await update.message.reply_text(
                f"⚠️ Bot @{username} saved but failed to start.\n"
                f"Check logs with: /logs @{username}"
            )

    # ---- Error Handler ----

    async def error_handler(self, update: object, context: ContextTypes.DEFAULT_TYPE):
        logger.error(f"Update {update} caused error: {context.error}")

    def run(self):
        self.application = Application.builder().token(BOT_TOKEN).build()

        # Command handlers
        self.application.add_handler(CommandHandler("start", self.cmd_start))
        self.application.add_handler(CommandHandler("help", self.cmd_help))
        self.application.add_handler(CommandHandler("list", self.cmd_list))
        self.application.add_handler(CommandHandler("start_bot", self.cmd_start_bot))
        self.application.add_handler(CommandHandler("stop_bot", self.cmd_stop_bot))
        self.application.add_handler(CommandHandler("restart_bot", self.cmd_restart_bot))
        self.application.add_handler(CommandHandler("delete_bot", self.cmd_delete_bot))
        self.application.add_handler(CommandHandler("logs", self.cmd_logs))
        self.application.add_handler(CommandHandler("status", self.cmd_status))

        # Document handler for .py files
        self.application.add_handler(MessageHandler(filters.Document.ALL, self.handle_document))

        # Error handler
        self.application.add_error_handler(self.error_handler)

        logger.info(f"Starting {BOT_USERNAME}...")
        self.application.run_polling(allowed_updates=Update.ALL_TYPES)


# ==================== ENTRY POINT ====================
def main():
    host_bot = HostBot()
    
    # Startup cleanup: kill any orphaned child processes that might be the main bot
    for bot_info in host_bot.registry.list_all():
        if bot_info.username == BOT_USERNAME or bot_info.token == BOT_TOKEN:
            if bot_info.pid and host_bot.process_manager.is_process_alive(bot_info.pid):
                logger.warning(f"Startup cleanup: Killing orphaned main-bot process @{bot_info.username} (PID: {bot_info.pid})")
                try:
                    os.killpg(os.getpgid(bot_info.pid), signal.SIGKILL)
                except Exception:
                    pass
            # Remove from registry as it shouldn't be there
            host_bot.registry.remove(bot_info.username)
            # Delete the bot file if it exists
            try:
                Path(bot_info.file_path).unlink(missing_ok=True)
            except Exception:
                pass
    
    try:
        host_bot.run()
    except KeyboardInterrupt:
        logger.info("Shutting down...")
        for bot_info in host_bot.registry.list_all():
            if bot_info.status == "running":
                host_bot.process_manager.stop_bot(bot_info.username)
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()