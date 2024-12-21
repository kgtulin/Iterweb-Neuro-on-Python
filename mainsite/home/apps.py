from django.apps import AppConfig
from dotenv import load_dotenv
import os

class HomeConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'home'    

    def ready(self):
        load_dotenv()
        