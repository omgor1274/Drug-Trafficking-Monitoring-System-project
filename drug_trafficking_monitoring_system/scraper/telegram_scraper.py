import sys
import os
import django
import asyncio
from telethon import TelegramClient, events
from asgiref.sync import sync_to_async
import re
import _json
# from .utills import calculate_severity


sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))


# Django setup
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "drug_trafficking_monitoring_system.settings")
django.setup()

from scraper.models import TelegramAlert,AlertKeyword


API_ID = '2079026'
API_HASH = '07f8d28fdcfb8009989ee8a316a1f1af'
SESSION_NAME = 'anon'

client = TelegramClient(SESSION_NAME, API_ID, API_HASH)

KEYWORDS = [
    "mdma", "lsd", "cocaine", "weed", "ecstasy", "heroin", "cock",'drug',
    "ketamine", "xanax", "oxycodone", "adderall", "fentanyl", "morphine","maal",
    "Ganja", "Charas", "Chitta", "aza", "Snow", "Plug", "Dope", "Narcotics",
    "Psychedelics", "Opioids", "Stimulants", "Depressants", "Cannabis", "Trafficking",
    "Smuggling", "Illicit", "Substance", "Methamphetamine",
]

@client.on(events.NewMessage())
async def handler(event):
    message = event.message.message.lower()
    if any(keyword in message for keyword in KEYWORDS):

        sender = await event.get_sender()
        chat = await event.get_chat()

        keyword_detected = [k for k in KEYWORDS if k in message][0]

        print(f"ALERT: Detected drug-related message: {message}")

        # ✅ Calculate severity based on message content
        # severity = calculate_severity(message)

        # ✅ Save to DB with severity
        await sync_to_async(TelegramAlert.objects.create)(
            keyword=keyword_detected,
            message_text=event.message.message,
            sender_username=getattr(sender, 'username', 'Unknown'),
            telegram_id=str(sender.id if sender else 'Unknown'),
            chat_name=getattr(chat, 'title', 'Private/Unknown'),
            # severity=severity  # Make sure this field exists in your model
        )


client.start()
print("Telegram Monitoring Started...")
client.run_until_disconnected()

