from django.contrib import admin

from home.model import ChatGPTDialog, ChatGPTDialogMessage, Invoice, NeuralNetwork, Subscription, Tariff, User

# Register your models here.
admin.site.register(Tariff)
admin.site.register(NeuralNetwork)
admin.site.register(User)
admin.site.register(Subscription)
admin.site.register(Invoice)
admin.site.register(ChatGPTDialogMessage)
admin.site.register(ChatGPTDialog)
