from django.urls import path
from mainsite.home import views


urlpatterns = [
    path('', views.home, name='home'),

]