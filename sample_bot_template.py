#!/usr/bin/env python3
"""
Sample Bot Template for tdxhostingbot
Upload this file to @tdxhostingbot to host your bot.

INSTRUCTIONS:
1. Replace BOT_TOKEN with your actual bot token from @BotFather
2. Replace BOT_USERNAME with your bot's username (without @)
3. Customize the bot logic below
4. Save as .py file and send to @tdxhostingbot
"""

import os
import logging
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters

# ==================== CONFIGURATION ====================
# IMPORTANT: The hosting system reads these variables to identify your bot
BOT_TOKEN = os.environ.get("BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")  # Get from @BotFather
BOT_USERNAME = os.environ.get("BOT_USERNAME", "yourbot")       # Your bot's username (without @)

# ==================== LOGGING ====================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


# ==================== BOT HANDLERS ====================
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /start command."""
    user = update.effective_user
    await update.message.reply_html(
        f"👋 Hello {user.mention_html()}!\n\n"
        f"I'm <b>@{BOT_USERNAME}</b> - a bot hosted on tdxhostingbot!\n\n"
        f"Try /help to see what I can do."
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /help command."""
    await update.message.reply_text(
        "🤖 <b>Available Commands:</b>\n\n"
        "/start - Start the bot\n"
        "/help - Show this help\n"
        "/echo <text> - Echo your message\n"
        "/info - Show bot info\n\n"
        "Just send me any text and I'll respond!",
        parse_mode="HTML"
    )


async def echo_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Echo the user's message."""
    text = " ".join(context.args) if context.args else "Nothing to echo!"
    await update.message.reply_text(f"🔁 Echo: {text}")


async def info_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show bot information."""
    await update.message.reply_html(
        f"ℹ️ <b>Bot Information:</b>\n\n"
        f"Username: @{BOT_USERNAME}\n"
        f"Hosted by: @tdxhostingbot\n"
        f"Platform: Nextcloud Bot Hosting\n"
        f"Framework: python-telegram-bot v21+"
    )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle regular text messages."""
    text = update.message.text
    await update.message.reply_text(
        f"💬 You said: {text}\n\n"
        f"Use /help to see available commands."
    )


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    """Log errors."""
    logger.error(f"Update {update} caused error: {context.error}")


# ==================== MAIN ====================
def main():
    """Run the bot."""
    # Validate token
    if BOT_TOKEN == "YOUR_BOT_TOKEN_HERE" or not BOT_TOKEN:
        logger.error("❌ BOT_TOKEN not set! Please configure your token.")
        return

    # Create application
    application = Application.builder().token(BOT_TOKEN).build()

    # Add handlers
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("echo", echo_command))
    application.add_handler(CommandHandler("info", info_command))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    # Error handler
    application.add_error_handler(error_handler)

    # Run
    logger.info(f"🚀 Starting @{BOT_USERNAME}...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()