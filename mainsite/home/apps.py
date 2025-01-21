import asyncio
import sys
from django.apps import AppConfig
from dotenv import load_dotenv

def is_running_from_manage_py():
    return sys.argv and 'manage.py' in sys.argv[0]

class HomeConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'home'    

    def ready(self):
        from home.telegram_bot import init_telegram_bot

        load_dotenv()

        if not is_running_from_manage_py():
            asyncio.create_task(init_telegram_bot())
