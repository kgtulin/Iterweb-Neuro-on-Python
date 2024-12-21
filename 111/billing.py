from datetime import datetime
from typing import cast

from mainsite.home.model import Subscription, User, NeuralNetwork, Invoice, Tariff

from dateutil.relativedelta import relativedelta
from django.db import transaction

def make_tariff_title(neural:NeuralNetwork, tariff:Tariff) -> str:
    return neural.title + " - " + tariff.title + " - " + f"{float(tariff.cost):0,.2f}".replace(',', ' ') + " руб."


def check_user_from_id(user_id:int) -> bool:
    return User.objects.filter(id=user_id).exists()


def get_user_from_id(user_id: int) -> User:
    return User.objects.get(id=user_id)

def  create_user_from_id(user_id:int, login:str, name:str) -> User:

    if check_user_from_id(user_id):
        raise ValueError("User already exists")

    return User.objects.create(login=login, name=name, telegramId=id)


def create_invoice(user:User, tariff:Tariff) -> Invoice:

    invoice = Invoice()
    
    invoice.title=make_tariff_title(tariff.neural_network, tariff)
    invoice.sum=tariff.cost
    invoice.day_count=tariff.day_count
    invoice.month_count=tariff.month_count
    invoice.query_count=tariff.query_count
    invoice.paid=False
    invoice.neural_network=tariff.neural_network
    invoice.user=user
    invoice.save()

    return invoice


def get_user_subscription(user:User, neuralNetwork:NeuralNetwork) -> Subscription:

    result:Subscription|None = None

    subscriptions = user.subscriptions.all() # type: ignore
    for subscription in subscriptions:
        if subscription.neuralNetwork == neuralNetwork:
            return subscription.neuralNetwork
    subscription = Subscription(title=neuralNetwork.title, neuralNetwork=neuralNetwork, user=user)
    subscription.save()
    return subscription


def post_invoice(inv_id:int) -> None:

    invoice = Invoice.objects.get(id=inv_id)
    user = invoice.user

    if(invoice.paid): return

    subscription = get_user_subscription(user, cast(NeuralNetwork, invoice.neural_network))

    date = datetime.now()

    if date < subscription.paid_till:
        date = subscription.paid_till

    if invoice.day_count != 0:
        date = date + relativedelta(days=+invoice.day_count)
    elif invoice.month_count != 0:
        date = date + relativedelta(months=+invoice.month_count)

    subscription.paid_till = date
    subscription.query_count = subscription.query_count + invoice.query_count
    invoice.payment_date = datetime.now()

    invoice.paid=True

    try:
        with transaction.atomic():
            invoice.save()
            subscription.save()
    except Exception as e:
        print(e)



def get_invoice(id:int) -> Invoice:
    return Invoice.objects.get(id=id)


def get_subscription_period(user: User, neuralNetwork: NeuralNetwork) -> str:

    currentDate=datetime.now()
    subscription = get_user_subscription(user, neuralNetwork)

    paidTillDate = subscription.paid_till
    queryCount = subscription.query_count

    if neuralNetwork.active and neuralNetwork.free:
        return "У вас неограниченный доступ к " + neuralNetwork.title

    if currentDate<=paidTillDate:
        return "Подписка на " + neuralNetwork.title + " заканчивается " + paidTillDate.strftime("%d.%m.%Y")  + " г."

    if queryCount>0 :
        return "У вас еще "+str(queryCount)+" запросов к "+neuralNetwork.title

    return "У вас нет активной подписки на " + neuralNetwork.title



def get_subscriptions_periods(user: User) -> list[str]:

    currentDate=datetime.now()
    neuralNetworks = NeuralNetwork.objects.all()

    result = []

    for network in neuralNetworks:

        subscription = get_user_subscription(user, network);

        paidTillDate = subscription.paid_till
        queryCount = subscription.query_count

        if network.free and network.active:
            result.append("У Вас неограниченный доступ к "+network.title);
        
        elif currentDate<=paidTillDate:
            result.append("Подписка на " + network.title + " заканчивается " + paidTillDate.strftime("%d.%m.%Y"))

        elif queryCount!=0:
            result.append("У вас осталось еще "+str(queryCount)+" запросов к "+network.title)

    return result


def check_subscription(user:User, neuralNetwork: NeuralNetwork) -> bool:

    currentDate=datetime.now()

    if(neuralNetwork==None): return False

    if neuralNetwork.free and neuralNetwork.active: return True

    subscription = get_user_subscription(user, neuralNetwork)

    if currentDate>subscription.paid_till and subscription.query_count==0: return False
    else: return True 
