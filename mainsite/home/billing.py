from datetime import datetime
from typing import cast

from home.model import Subscription, User, Invoice, Tariff, NeuralNetwork

from dateutil.relativedelta import relativedelta
from django.db import transaction
from home.tools import fmt_num

from typing import Optional
from asgiref.sync import sync_to_async, async_to_sync


@sync_to_async
def make_tariff_title(neural:NeuralNetwork, tariff:Tariff) -> str:
    return neural.title + " - " + tariff.title + " - " + f"{float(tariff.cost):0,.2f}".replace(',', ' ') + " руб."

@sync_to_async
def make_tariff_detail(neural:str, tariff:str, cost:float, economy:float):
    return neural + " " + tariff + " " + fmt_num(cost) + " руб." + " Экономия "+ fmt_num(economy) + " руб."

@sync_to_async
def check_user_from_id(user_id:int|None) -> bool:
    return User.objects.filter(telegram_id=user_id).exists()

@sync_to_async
def get_user_from_id(user_id: int|None) -> User:
    return User.objects.get(telegram_id=user_id)

@sync_to_async
def  create_user_from_id(user_id:int|None, login:str, name:str) -> User:

    if async_to_sync(check_user_from_id)(user_id):
        raise ValueError("User already exists")

    return User.objects.create(login=login, name=name, telegram_id=user_id)


@sync_to_async
def create_invoice(user:User, tariff:Tariff) -> Invoice:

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

    subscriptions = user.subscriptions.all() # type: ignore
    for subscription in subscriptions:
        if subscription.neural_network == neural_network:
            return subscription

    subscription = Subscription(title=neural_network.title, neural_network=neural_network, user=user, paid_till=datetime.now())
    subscription.save()

    return subscription


@sync_to_async
def post_invoice(inv_id:int|None) -> None:

    invoice = Invoice.objects.get(pk=inv_id)
    user = invoice.user

    if invoice.paid: return

    subscription = async_to_sync(get_user_subscription)(user, cast(NeuralNetwork, invoice.neural_network))

    date = datetime.now()

    if date < subscription.paid_till.replace(tzinfo=None):
        date = subscription.paid_till.replace(tzinfo=None)

    if invoice.day_count != 0:
        date = date + relativedelta(days=+invoice.day_count)
    elif invoice.month_count != 0:
        date = date + relativedelta(months=+invoice.month_count)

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
def get_invoice(inv_id:int|None) -> Invoice:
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
        return "У вас еще "+str(query_count)+" запросов к "+neural_network.title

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

    subscription = async_to_sync(get_user_subscription)(user, neural_network)


    if current_date.replace(tzinfo=None)>subscription.paid_till.replace(tzinfo=None) and subscription.query_count==0: return False
    else: return True 
