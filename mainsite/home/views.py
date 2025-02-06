import asyncio
import hashlib
import hmac
from importlib import metadata
import json
import os
import urllib.parse
from http.client import HTTPResponse
from typing import List

import markdown
from asgiref.sync import async_to_sync, sync_to_async
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from home import telegram_bot
from home.billing import (check_subscription, check_user_from_id,
                          create_invoice, create_user_from_id, get_invoice,
                          get_subscription_period, get_user_from_id,
                          post_invoice)
from home.model import (ChatGPTDialogMessage, Invoice, NeuralNetwork, Tariff,
                        User)
from home.tariff import get_tariffs

from home.tools import conlog
from markdown.extensions.codehilite import CodeHiliteExtension
from markdown.postprocessors import Postprocessor
from markdown.treeprocessors import Treeprocessor

from home.render_markdown_message import render_markdown
from mainsite.settings import SERVER_DATA

from yookassa import Configuration, Payment
import uuid

from django.views.decorators.csrf import csrf_exempt

async def get_active_subscriptions(user: User) -> List[str]:

    result = []

    networks = await sync_to_async(lambda: [network for network in NeuralNetwork.objects.all()])()

    for neural_network in networks:
        if await check_subscription(user, neural_network):
            result.append( await get_subscription_period(user, neural_network) )

    return result


def check_sign(sum: str, invoice_id: int, password: str, sign: str) -> bool:

    hash_object = hashlib.md5(f"{sum}:{invoice_id}:{password}".encode('utf-8'))
    hash_hex = hash_object.hexdigest().upper()
    return sign.upper() == hash_hex


def home(request):

    user: User | None = None

    if request.session.get("user") is not None:
        if async_to_sync(check_user_from_id)(request.session.get("user")["telegram_id"]):
            user = async_to_sync(get_user_from_id)(request.session.get("user")["telegram_id"])

    subscriptions: list[str] = []

    if user is None:
        if "user" in request.session:
            del request.session["user"]
    else:
        subscriptions = async_to_sync( lambda: get_active_subscriptions(user) )()
        
        request.session["user"] = {   
            "id": user.pk,
            "telegram_id": user.telegram_id,
            "name": user.name,
            "login": user.login
        }


    return render(request, 'home/home.html', {
        "neural_networks": get_tariffs(),
        "server_data": {**SERVER_DATA},
        "user": request.session.get("user"),
        "subscriptions": subscriptions,
    }) 




def auth(request):

    return render(request, 'home/auth.html', {"server_data": {**SERVER_DATA}})

def o_auth(request: HttpRequest) :

    body = json.loads(request.body)

    data = {key: value for key, value in body.items() if key != 'hash'}

    hash = body.get('hash')
    # Теперь hash_value содержит хеш, а data — все остальные данные
    
    
    check_string = "\n".join(f"{key}={value}" for key, value in sorted(data.items()))

    telegram_token = os.getenv("TELEGRAM_TOKEN") or ""
    secret_key = hashlib.sha256(telegram_token.encode()).digest()
    hash_check = hmac.new(secret_key, check_string.encode(), hashlib.sha256).hexdigest()

    if hash_check == hash:

        user:User

        last_name = "";

        if data.get("last_name"):  # Лучше использовать get(), чтобы избежать KeyError
            last_name = " " + data["last_name"]

        if async_to_sync(check_user_from_id)(data["id"]):
            user = async_to_sync(get_user_from_id)(data["id"])
        else:
            user = async_to_sync(create_user_from_id)(data["id"], data["username"], data["first_name"] + last_name)

        request.session["user"] = {"id":user.pk, "telegram_id": int(data["id"]), "name": user.name, "login": data["username"]}

        return JsonResponse({"success": True, "message": 'Авторизация подтверждена', "data": data})

    else: return JsonResponse({"success": False, "message": 'Ошибка авторизации'}, status=400)



    #Обработка ссылки Оплатить на главной странице. Создает счет на оплату и переадресует на страницу подтверждения

def payment_from_site(request:HttpRequest):


    telegram_id:int|None

    user_obj=request.session.get("user", None)
    if user_obj is not None: telegram_id = user_obj["telegram_id"]
    else: user_id = None
    
    
    if telegram_id is not None:
        user = async_to_sync(get_user_from_id)(telegram_id)
    else:
        return redirect("/")
    
    if not async_to_sync(check_user_from_id)(telegram_id):
        return redirect("/")
    
    tariff = Tariff.objects.get(id=request.GET.get("tariff_id", None))
        
    invoice = async_to_sync(create_invoice)(user, tariff)
      
    return redirect("/payment_create?invoice_id=" + str(invoice.pk))


#Страница подтверждения оплаты. На странице формируется ссылка на платеж в платежной системе
def payment_create(request:HttpRequest):

    invoice = Invoice.objects.get(pk=request.GET.get("invoice_id"))
    
    user=invoice.user
    if user == None:  return redirect("/")

    assert invoice.neural_network is not None

    descr =""
    sum_str = f"{invoice.sum:,.2f}".replace(',', ' ')

    if invoice.day_count != 0:
        descr = f"{invoice.neural_network.title}, подписка на {invoice.day_count} дн."

    elif(invoice.month_count != 0):
        descr = f"{invoice.neural_network.title}, подписка на {invoice.month_count} мес."

    elif(invoice.query_count !=0):
        descr = f"{invoice.neural_network.title}, {invoice.query_count} запросов."
            
    descr+=f" Сумма: {sum_str}  руб."

    
    Configuration.account_id = os.getenv("YOO_KASSA_ID")
    Configuration.secret_key = os.getenv("YOO_KASSA_KEY")

    payment = Payment.create({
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
        "test": True,
        "metadata": {"invoice_id": invoice.pk}

        }, uuid.uuid4())

    assert payment.confirmation is not None
    return redirect(payment.confirmation.confirmation_url)


@csrf_exempt
def yookassa(request:HttpRequest):    

    from home.telegram_bot import telegram_bot
    data = json.loads( request.body.decode('utf-8') )

    invoice_id = data['object']['metadata']['invoice_id']
    assert invoice_id is not None

    conlog("invoice_id", invoice_id)

    invoice = Invoice.objects.get(pk=invoice_id)

    return HttpResponse(f"OK{invoice.pk}", 200)

    if data.status == "succeeded":                
        async_to_sync(post_invoice)(invoice.pk)
        user = invoice.user
        async_to_sync(telegram_bot.bot.send_message)(user.telegram_id, "Подписка на "+invoice.title+ " оплачена!")
        return HttpResponse(f"OK{invoice.pk}", 200)


    return HttpResponse("ERROR", 500)


#ResultURL предназначен для получения Вашей системой оповещения об успешном платеже в автоматическом режиме
def payment_result(request:HttpRequest) -> HttpResponse:

    from home.telegram_bot import telegram_bot
    
    invoice:Invoice = Invoice.objects.get(pk=request.GET.get("InvId"))
    user = invoice.user
    

    if invoice.sum != int(request.GET.get("OutSum") or 0):
        conlog("Error sign");
        return JsonResponse('Unknown error', status=500)


    if not check_sign((request.GET.get("OutSum") or ""), invoice.pk, (os.getenv("ROBOKASSA_PASSWORD2") or ""), (request.GET.get("SignatureValue") or "")):
        conlog("Error sign");
        return JsonResponse('Unknown error', status=500)

    async_to_sync(post_invoice)(invoice.pk)
    
    async_to_sync(telegram_bot.bot.send_message)(user.telegram_id, "Подписка на "+invoice.title+ " оплачена!")

    return HttpResponse(f"OK{invoice.pk}", 200)


#Адрес страницы, на которую будет направлен покупатель в случае успешной оплаты.
async def payment_success(request:HttpRequest) -> HttpResponse:

    invoice = await get_invoice(int(request.GET.get("invoice_id") or ""))

    return render(request, "home/payment_success.html", {

        "server_data": {**SERVER_DATA},
        "header": "Успешная оплата",
        "subscription": invoice.title
    })




# Адрес страницы на которую будет перенаправлен покупатель в случае ошибки оплаты
def payment_fail(request:HttpRequest) -> HttpResponse:
    return render(request, "home/paument_fail.html", {

            "server_data": {**SERVER_DATA},
            "header": "Оплата не прошла!",
            "text": "Оплата не прошла!",
        })


def chatgpt_message(request:HttpRequest) -> HttpResponse:
    
    id = request.GET.get("id") or -1

    if not ChatGPTDialogMessage.objects.filter(pk=id).exists():
        return redirect("/");

    message = ChatGPTDialogMessage.objects.get(pk=id)

    return render(request, 'home/chatgpt_message.html', {
        "server_data": {**SERVER_DATA},
        "question": message.question,
        "answer": render_markdown(message.answer)
    }) 


def logoff(request:HttpRequest) -> HttpResponse:

    del request.session["user"]
    return redirect("/");



def oferta(request:HttpRequest) -> HttpResponse:
        return render(request, 'home/oferta.html', {
        "server_data": {**SERVER_DATA},
    })

