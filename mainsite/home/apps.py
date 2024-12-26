import asyncio
from django.apps import AppConfig
from dotenv import load_dotenv

class HomeConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'home'    

    def ready(self):
        from home.telegram_bot import init_telegram_bot

        load_dotenv()

        asyncio.create_task(init_telegram_bot())

        #loop = asyncio.get_event_loop()
        #loop.create_task(init_telegram_bot())