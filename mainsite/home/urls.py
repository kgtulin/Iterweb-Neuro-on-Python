import os
from django.conf import settings
from django.urls import path
from home import views
from home import telegram_bot
from django.conf.urls.static import static

from home.tools import conlog
from mainsite.settings import DEBUG, STATIC_ROOT, STATIC_URL



urlpatterns = [    
    path("auth", views.auth, name='auth'),
    path("oauth", views.o_auth, name='o_auth'),
    path("payment_from_site", views.payment_from_site, name="payment_from_site"),
    path("payment_create", views.payment_create, name="payment_confirm"),
    path("payment_result", views.payment_result, name="payment_result"),
    path("payment_success", views.payment_success, name="payment_success"),
    path("payment_fail", views.payment_fail, name="payment_fail"),
    path("chatgpt_message", views.chatgpt_message, name="chatgpt_message"),
    path("logoff", views.logoff, name="logoff"),
    path("oferta", views.oferta, name="oferta"),
    path("yookassa", views.yookassa, name="yookassa"),
    path(f"bot/{os.getenv("TELEGRAM_TOKEN")}", telegram_bot.telegram_webhook, name='telegram_webhook'),
    path('', views.home, name='home'),
]