from django.urls import path
from home import views


urlpatterns = [    
    path("auth", views.auth, name='auth'),
    path("oauth", views.o_auth, name='o_auth'),
    path("payment_from_site", views.payment_from_site, name="payment_from_site"),
    path("payment_confirm", views.payment_confirm, name="payment_confirm"),
    path("payment_result", views.payment_result, name="payment_result"),
    path("payment_success", views.payment_success, name="payment_success"),
    path("payment_fail", views.payment_fail, name="payment_fail"),
    path("chatgpt_message", views.chatgpt_message, name="chatgpt_message"),
    path("logoff", views.logoff, name="logoff"),
    path("oferta", views.oferta, name="oferta"),
    path('', views.home, name='home'),
]