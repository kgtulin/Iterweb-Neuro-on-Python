import hmac
import json
import os
from typing import List

from django.http import HttpRequest, JsonResponse

from mainsite.home.billing import check_subscription, check_user_from_id, create_user_from_id, get_subscription_period, get_user_from_id

from mainsite.home.model import NeuralNetwork, User
import hashlib
from django.shortcuts import render

def getActiveSubscriptions(user:User) -> List[str]:
    result = []
    for neural_network in NeuralNetwork.objects.all():
        if(check_subscription(user, neural_network)):
            result.append( get_subscription_period(user, neural_network) )

    return result



def check_sign(sum: str, invoice_id: int, password: str, sign: str) -> bool:

    hash_object = hashlib.md5(f"{sum}:{invoice_id}:{password}".encode('utf-8'))
    hash_hex = hash_object.hexdigest().upper()
    return sign.upper() == hash_hex



def home(request):
    return render(request, 'home/home.html')


def auth(request):
    return render(request, 'home/auth.html')


def o_auth(request: HttpRequest) :

    body = json.loads(request.body)
    data = {key: value for key, value in body.items() if key != 'hash'}

    hash_value = body.get('hash')
    # Теперь hash_value содержит хеш, а data — все остальные данные
    
    
    check_string = "\n".join(f"{key}={value}" for key, value in sorted(data.items()))

    telegram_token = os.getenv("TELEGRAM_TOKEN") or ""
    secret_key = hashlib.sha256(telegram_token.encode()).digest()
    hash_check = hmac.new(secret_key, check_string.encode(), hashlib.sha256).hexdigest()

    if hash_check == hash:

        user:User

        if check_user_from_id(data["id"]):
            user = get_user_from_id(data["id"])
        else:
            user = create_user_from_id(data["id"], data["username"], data["first_name"]);

        request.session["user"] = {"id": int(data["id"]), "name": data["first_name"], "login": data["username"]}


        return JsonResponse({"success": True, "message": 'Авторизация подтверждена', "data": data})

    else: return JsonResponse({"success": False, "message": 'Ошибка авторизации'}, status=400)
