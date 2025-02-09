from __future__ import annotations
from operator import ne
from time import timezone
from django.db import models
from decimal import Decimal

from tomlkit import date

from django.utils.timezone import now

class Tariff(models.Model):
    """
    Тарифный план.


    Содержит информацию о тарифах, включая их название, описание, стоимость,
    количество дней, месяцев, запросов, а также информацию о скидках и активности.
    """

    class Meta:
        ordering = ['pk']

    name = models.CharField(max_length=255, default="", help_text="Внутренне имя тарифа")

    title = models.CharField(max_length=255, default="", help_text="Легко читаемое описание тарифа в одну строку")
    description = models.TextField(default="", help_text="Описание тарифа", blank=True, null=True)

    month_count = models.IntegerField(default=0, help_text="Количество оплачиваемых месяцев через этот тариф")
    day_count = models.IntegerField(default = 0, help_text="Количество оплачиваемых дней через этот тариф")
    query_count = models.IntegerField(default = 0, help_text="Количество оплачиваемых запрос через этот тариф")

    cost = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"), help_text="Полная стоимость тарифа")

    monthly_cost = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"), help_text="Стоимость одного месяца")
    query_cost = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"), help_text="Стоимость одного запроса")
    economy = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"), help_text="Экономия")
    

    active = models.BooleanField(default=False, help_text="Тариф активен, на него доступна оплата")

    neural_network = models.ForeignKey("NeuralNetwork", on_delete=models.CASCADE, related_name="tariffs")

    def __str__(self):
        return self.neural_network.title + " - " + self.title


class NeuralNetwork(models.Model):
    class Meta:
        ordering = ['pk']

    description = models.TextField(default="", help_text="Описание модели", blank=True, null=True)
    
    name = models.CharField(max_length=255, default="")
    title = models.CharField(max_length=255, default="")
    active = models.BooleanField(default=False)
    free = models.BooleanField(default=False, help_text="Сеть бесплатна")

    tariffs: models.Manager["Tariff"]

    def __str__(self):
        return self.title


class User(models.Model):
    class Meta:
        ordering = ['pk']

    login = models.CharField(max_length=255, unique=True)
    name = models.CharField(max_length=255, null=True, blank=True)

    telegram_id = models.IntegerField(unique=True)

    invoices: models.Manager["Invoice"]
    dialogs: models.Manager["ChatGPTDialog"]

    current_neural_network = models.ForeignKey(NeuralNetwork, on_delete=models.SET_NULL, related_name="networks",  null=True)

    def __str__(self) -> str :
        return (self.login or "") + "("+(self.name or "")+")"




class Subscription(models.Model):
    """Активная подписка пользователя"""

    class Meta:
        ordering = ['pk']


    title = models.CharField(max_length=255, default="")
    paid_till = models.DateTimeField(auto_now=False, auto_now_add=False)
    query_count = models.IntegerField(default=0)

    neural_network = models.ForeignKey("NeuralNetwork", on_delete=models.CASCADE, related_name="subscriptions", null=True)

    #neural_network = models.OneToOneField(
    #    NeuralNetwork,
    #    on_delete=models.SET_NULL,
    #    null=True,
    #    blank=True,
    #    related_name='subscription',
    #    help_text="Нейронная сеть, связанная с подпиской (опционально)."
    #)

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="subscriptions")

    def __str__(self):
    
        neural_network = ""
        if self.neural_network: neural_network = self.neural_network.title

        user=""
        if self.user is not None and self.user.name is not None: user = self.user.name + " ("+self.user.login+")"

        query_count=0
        if self.query_count is not None: query_count = self.query_count

        title = neural_network + " - Для " + user + " - Запросов: " + str(query_count) + " - Оплачено до: " + self.paid_till.strftime("%d.%m.%Y %H:%M:%S")
        
        return title
    



class Invoice(models.Model):

    class Meta:
        ordering = ['pk']

    payment_id = models.CharField(max_length=255, default="")

    title = models.CharField(max_length=255, default="")
    sum = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    day_count = models.IntegerField(default=0)
    month_count = models.IntegerField(default=0)
    query_count = models.IntegerField(default=0)

    payment_date = models.DateTimeField(auto_now=False, auto_now_add=False)

    paid = models.BooleanField(default=False)

    neural_network = models.ForeignKey(
        NeuralNetwork,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='invoices',
        help_text="Нейронная сеть, связанная с подпиской (опционально)."
    )

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="invoices")

    def __str__(self):

        userName =""
        if self.user is not None : userName = (self.user.name or "") + " ("+self.user.login+")"

        return self.title + "- Для " + userName + " - Оплачено: " +str(self.paid)+ " - Дата платежа: " + self.payment_date.strftime("%d.%m.%Y %H:%M:%S")


class ChatGPTDialogMessage(models.Model):
    class Meta:
        ordering = ['pk']

    question = models.TextField(default="")
    answer = models.TextField(default="")

    created_at = models.DateTimeField(auto_now_add=True)

    dialog = models.ForeignKey("ChatGPTDialog", on_delete=models.CASCADE, related_name="messages")

    def __str__(self) -> str:
        user = self.dialog.user
        assert user is not None

        return self.question[0:100]+"..."+"  -  " + user.name + " ("+user.login+")"


class ChatGPTDialog(models.Model):
    class Meta:
        ordering = ['pk']

    title = models.CharField(max_length=255, default="")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="dialogs")
    messages: models.Manager["ChatGPTDialogMessage"]

    def __str__(self) -> str:

        result= ""
        
        if self.user is not None:
           result = str(self.user.name) + " ("+self.user.login+")"

        if self.messages.count() > 0:
            first=self.messages.first()
            if first:
                result = result + " - " + first.question[0:100]+"..."

        return result