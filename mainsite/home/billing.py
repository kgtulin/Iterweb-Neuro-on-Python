from datetime import datetime
import os
from typing import Optional, cast
import uuid

from asgiref.sync import async_to_sync, sync_to_async
from dateutil.relativedelta import relativedelta
from django.db import transaction
from home.model import Invoice, NeuralNetwork, Subscription, Tariff, User
from home.tools import conlog, fmt_num

from yookassa import Configuration, Payment


@sync_to_async
def make_tariff_title(neural:NeuralNetwork, tariff:Tariff) -> str:
    assert neural is not None
    assert tariff is not None

    return neural.title + " - " + tariff.title + " - " + f"{float(tariff.cost):0,.2f}".replace(',', ' ') + " руб."

@sync_to_async
def make_tariff_detail(neural:str, tariff:str, cost:float, economy:float):
    assert neural is not None
    assert tariff is not None

    return neural + " " + tariff + " " + fmt_num(cost) + " руб." + " Экономия "+ fmt_num(economy) + " руб."

@sync_to_async
def check_user_from_id(user_id:int) -> bool:
    return User.objects.filter(telegram_id=user_id).exists()

@sync_to_async
def get_user_from_id(user_id: int) -> User:
    return User.objects.get(telegram_id=user_id)

@sync_to_async
def  create_user_from_id(user_id:int, login:str, name:str) -> User:

    if async_to_sync(check_user_from_id)(user_id):
        raise ValueError("User already exists")

    return User.objects.create(login=login, name=name, telegram_id=user_id)


@sync_to_async
def create_invoice(user:User, tariff:Tariff) -> Invoice:

    assert user is not None
    assert tariff is not None

    invoice = Invoice()
    
    invoice.title=async_to_sync(make_tariff_title)(tariff.neural_network, tariff)

    invoice.sum=tariff.cost
    invoice.day_count=tariff.day_count
    invoice.month_count=tariff.month_count
    invoice.query_count=tariff.query_count
    invoice.paid=False
    invoice.neural_network=tariff.neural_network
    invoice.user=user
    invoice.save()

    return invoice


@sync_to_async
def get_user_subscription(user:User, neural_network:NeuralNetwork) -> Subscription:

    assert user is not None
    assert neural_network is not None

    subscriptions = user.subscriptions.all() # type: ignore
    for subscription in subscriptions:
        if subscription.neural_network == neural_network:
            return subscription

    
    date = datetime.now()
    date = date + relativedelta(days=+int(os.getenv("TRIAL_PERIOD", 5)))

    subscription = Subscription(title=neural_network.title, neural_network=neural_network, user=user, paid_till=date, query_count=0)
    subscription.save()

    return subscription


@sync_to_async
def post_invoice(inv_id:int) -> None:

    invoice = Invoice.objects.get(pk=inv_id)
    assert invoice is not None

    user = invoice.user
    assert user is not None

    assert invoice.neural_network is not None

    if invoice.paid: return

    subscription = async_to_sync(get_user_subscription)(user, invoice.neural_network)

    date = datetime.now()

    if date < subscription.paid_till.replace(tzinfo=None):
        date = subscription.paid_till.replace(tzinfo=None)

    if invoice.day_count != 0:
        date = date + relativedelta(days=+invoice.day_count)
    elif invoice.month_count != 0:
        date = date + relativedelta(months=+invoice.month_count)

    #invoice.title=invoice.title + " (" + datetime.now().strftime("%d.%m.%Y") + " г.)"

    subscription.paid_till = date
    subscription.query_count = subscription.query_count + invoice.query_count
    invoice.payment_date = datetime.now().replace(tzinfo=None)

    invoice.paid=True

    try:
        with transaction.atomic():
            invoice.save()
            subscription.save()
    except Exception as e:
        print(e)


@sync_to_async
def get_invoice(inv_id:int) -> Invoice:
    return Invoice.objects.get(pk=inv_id)

@sync_to_async
def get_subscription_period(user: User, neural_network: NeuralNetwork) -> str:

    current_date=datetime.now()
    subscription =async_to_sync(get_user_subscription)(user, neural_network)

    paid_till_date = subscription.paid_till.replace(tzinfo=None)
    query_count = subscription.query_count

    if neural_network.active and neural_network.free:
        return "У вас неограниченный доступ к " + neural_network.title

    if current_date.replace(tzinfo=None)<=paid_till_date.replace(tzinfo=None):
        return "Подписка на " + neural_network.title + " заканчивается " + paid_till_date.strftime("%d.%m.%Y")  + " г."

    if query_count>0 :
        return "У вас запросов: "+str(query_count)+" к "+neural_network.title

    return "У вас нет активной подписки на " + neural_network.title


@sync_to_async
def get_subscriptions_periods(user: User) -> list[str]:

    current_date=datetime.now().replace(tzinfo=None)
    neural_networks = NeuralNetwork.objects.all()

    result = []

    for network in neural_networks:

        subscription = async_to_sync(get_user_subscription)(user, network)

        paid_till_date = subscription.paid_till.replace(tzinfo=None)
        query_count = subscription.query_count

        if network.free and network.active:
            result.append("У Вас неограниченный доступ к "+network.title)
        
        elif current_date.replace(tzinfo=None)<=paid_till_date.replace(tzinfo=None):
            result.append("Подписка на " + network.title + " заканчивается " + paid_till_date.strftime("%d.%m.%Y"))

        elif query_count!=0:
            result.append("У вас осталось еще "+str(query_count)+" запросов к "+network.title)

    return result

@sync_to_async
def check_subscription(user:User, neural_network: NeuralNetwork) -> bool:

    current_date=datetime.now().replace(tzinfo=None)

    if neural_network is None: return False
    if neural_network.free and neural_network.active: return True
    if neural_network.active==False: return False


    subscription = async_to_sync(get_user_subscription)(user, neural_network)

    if subscription.query_count > 0: return True;
    if current_date > subscription.paid_till.replace(tzinfo=None): return False
    else: return True 


def create_yk_payment(invoice, descr):

    Configuration.account_id = os.getenv("YOO_KASSA_ID")
    Configuration.secret_key = os.getenv("YOO_KASSA_KEY")

    conlog(os.getenv("YOO_KASSA_ID"), os.getenv("YOO_KASSA_KEY"))

    user = invoice.user
    assert user is not None

    payment_info = {
        "amount": {
            "value": invoice.sum,
            "currency": "RUB"
        },
        "confirmation": {
            "type": "redirect",
            "return_url": "http://interweb.agency/payment_success?invoice_id="+str(invoice.pk)
        },
        "capture": True,
        "description": descr,
        "metadata": {"invoice_id": invoice.pk},

        "receipt": {
              "customer": {
                "full_name": "Тулин Константин Георгиевич",
                "phone": "+79047761355",
              },
              "items": [{
                "description": descr,
                "quantity": "1.00",
                "amount": {
                  "value": invoice.sum,
                  "currency": "RUB"
                },
                #"vat_code": 1,
                #"payment_mode": "full_prepayment",
                #"payment_subject": "service"
              }]
        },

        }

    payment = Payment.create(payment_info, uuid.uuid4())
    
    return payment

def get_invoice_description(invoice:Invoice) -> str:

    descr =""
    sum_str = f"{invoice.sum:,.2f}".replace(',', ' ')

    assert invoice.neural_network is not None
    assert invoice.user is not None

    if invoice.day_count != 0:
        descr = f"{invoice.neural_network.title}, подписка на {invoice.day_count} дн. для {invoice.user.login}"

    elif(invoice.month_count != 0):
        descr = f"{invoice.neural_network.title}, подписка на {invoice.month_count} мес. для {invoice.user.login}"

    elif(invoice.query_count !=0):
        descr = f"{invoice.neural_network.title}, {invoice.query_count} запросов. для {invoice.user.login}"

    descr+=f" Сумма: {sum_str}  руб."
    
    return descr