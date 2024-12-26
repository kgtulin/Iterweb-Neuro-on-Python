import asyncio
import datetime
import os
import re
from django.http import HttpRequest, JsonResponse
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Message, Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, CallbackQueryHandler
from telegram.ext import Application, CommandHandler, ContextTypes
import json
from home.tools import con_log, fmt_num
from home.billing import create_invoice, create_user_from_id, get_subscriptions_periods, get_user_from_id, make_tariff_title
from django.views.decorators.csrf import csrf_exempt
from home.model import User, NeuralNetwork
from home.billing import check_user_from_id
from asgiref.sync import sync_to_async, async_to_sync

telegram_bot = None

def escape_markdown(text: str)->str:
    # Экранирование специальных символов в Markdown V2
    return re.sub(r'([_*[\]()~`>#+\-=|{}.!])', r'\\\1', text)



def make_tariff_detail(neural:str, tariff:str, cost:float, economy:float):
    return neural + " " + tariff + " " + fmt_num(cost) + " руб." + " Экономия "+ fmt_num(economy) + " руб."


#"select" | "payment"
@sync_to_async
def get_neural_networks_keyboard(mode):

    networks = NeuralNetwork.objects.all()
    keyboards = []

    
    for network in networks:

        if not network.active: continue

        if mode=="select":
            keyboards.append([InlineKeyboardButton(network.title, callback_data="select_network_"+str(network.pk))])
            con_log("keyboard: select_network_"+str(network.pk))
        elif not network.free :
            con_log("keyboard: payment_network_"+str(network.pk))
            keyboards.append([InlineKeyboardButton(network.title, callback_data="payment_network_"+str(network.pk))])


    return InlineKeyboardMarkup(keyboards)


@sync_to_async
def get_tariffs_keyboard(neuralNetwork:NeuralNetwork):

    keyboards = [];
    tariffs = neuralNetwork.tariffs

    for tariff in tariffs:
        kyeboard = [InlineKeyboardButton(
            make_tariff_detail(neuralNetwork.title, tariff.title, float(tariff.cost), float(tariff.economy)),
            callback_data="tariff_"+str(tariff.pk))]
        
        con_log("keyboard: tariff_"+str(tariff.pk))
        
        keyboards.append([kyeboard])

    return InlineKeyboardMarkup([keyboards]);



@sync_to_async
def make_payment_neural_networks_handlers(bot: Application):

    networks = NeuralNetwork.objects.all()

    for network in networks:
        hander_data="payment_network_"+str(network.pk)

        con_log("Payment Handler: "+hander_data)
        async def handler(update: Update, context: ContextTypes.DEFAULT_TYPE):

            query = update.callback_query

            if query:
                await query.answer()

            if update.message:
                await update.message.reply_text(
                    f"Выберите тариф на {network.title}",
                    reply_markup = await get_tariffs_keyboard(network),
                )

        bot.add_handler(CallbackQueryHandler(handler, pattern=hander_data))



async def make_select_neural_networks_handlers(bot: Application):

    networks = await sync_to_async(lambda: [network for network in NeuralNetwork.objects.all()])()

    for network in networks:
    
        hander_data="select_network_"+str(network.pk)

        con_log("Select Handler: "+hander_data)

        def create_handler(network):
            async def handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
                query = update.callback_query

                if query: 
                    await query.answer()
                    
                if update.effective_user:
                
                    user:User

                    if await check_user_from_id(update.effective_user.id):
                        user=await get_user_from_id(update.effective_user.id)
                    else:
                        user=await create_user_from_id(update.effective_user.id, str(update.effective_user.username), update.effective_user.first_name)

                    user.current_neural_network= network
                    await sync_to_async(user.save)()

                    await context.bot.send_message(user.telegram_id, text="Выбрана нейросеть \""+network.title+"\"")
            
            return handler

        bot.add_handler(CallbackQueryHandler(create_handler(network), pattern=hander_data))


@sync_to_async
def make_tariffs_handlers(bot: Application):

    networks = NeuralNetwork.objects.all()
    for network in networks:

        tariffs = network.tariffs.all()

        for tariff in tariffs:
            hander_data="tariff_"+str(tariff.pk)

            con_log("Tariff Handler: "+hander_data)


            async def handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
                query = update.callback_query
                if query:
                    await query.answer()

                if update.message:
                    if update.effective_user:

                        user:User
                        if await check_user_from_id(update.effective_user.id):
                            user=await get_user_from_id(update.effective_user.id)
                        else:
                            user=await create_user_from_id(update.effective_user.id, str(update.effective_user.username), update.effective_user.first_name)



                        invoice=await create_invoice(user, tariff)

                        keyboard = [[
                              InlineKeyboardButton("Открыть", url=f"{os.getenv('APP_URL')}/payment_confirm?invoice_id={invoice.pk}")
                        ]]

                        reply_markup = InlineKeyboardMarkup(keyboard)


                        await update.message.reply_text("Оплата тарифа: " + await make_tariff_title(network, tariff)  +  " через сайт", reply_markup=reply_markup)
                                                        


            bot.add_handler(CallbackQueryHandler(handler, pattern=hander_data))



async def on_select_network(update: Update, context: ContextTypes.DEFAULT_TYPE):

    query = update.callback_query
    if query:
        await query.answer()
        if not update.effective_user: return

        user:User
        if await check_user_from_id(update.effective_user.id):
            user=await get_user_from_id(update.effective_user.id)
        else:
            user=await create_user_from_id(update.effective_user.id, str(update.effective_user.username), update.effective_user.first_name)

        neural = user.current_neural_network

        message=""

        if neural: message="Текущая нейросеть: *"+ escape_markdown(neural.title) + "*\\.\n\n"
        message +=  "Выберите нейросеть из списка:"

        await context.bot.send_message(user.telegram_id, text=message, reply_markup=await get_neural_networks_keyboard("select"), parse_mode="MarkdownV2")



async def on_subscription(update: Update, context: ContextTypes.DEFAULT_TYPE):

    query = update.callback_query
    if query:
        await query.answer()
        if not update.effective_user: return
        if not update.message: return


        user:User
        if await check_user_from_id(update.effective_user.id):
            user=await get_user_from_id(update.effective_user.id)
        else:
            user=await create_user_from_id(update.effective_user.id, str(update.effective_user.username), update.effective_user.first_name)

        subscriptions=[]
        for subscription in await get_subscriptions_periods(user):
            subscriptions.append("*"+escape_markdown(subscription+"*"))

        message="";

        if  len(subscriptions) > 0:
            message = "Ваши активные подписки:\n\n" + "\n".join(subscriptions) + "\n\n" "Для активации новой подписки или продления существующей выберите нейросеть:";
        else:
            message = "Для активации подписки выберите нейросеть."

        await update.message.reply_text(message, reply_markup=await get_neural_networks_keyboard("payment"), parse_mode="MarkdownV2")



async def on_contacts(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if query:
        await query.answer()
        if not update.effective_user: return
        if not update.message: return        
        await update.message.reply_text("E-Mail: info@interweb.agency\nЧат поддержки: @kgtulin")


# Обработчик команды /start
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message: return

    await update.message.reply_text("Привет! Я работаю через Webhook!")

    startKeyboard = [[
        InlineKeyboardButton("Выбор нейросети", callback_data="select_network"),
        InlineKeyboardButton("Подписка", callback_data="subscription"),
        InlineKeyboardButton("Контакты", callback_data="contacts"),
    ]]

    reply_markup = InlineKeyboardMarkup(startKeyboard)
    await update.message.reply_text("Что вас интересует?", reply_markup=reply_markup)



async def default_hander(update: Update, context: ContextTypes.DEFAULT_TYPE):    

    query = update.callback_query
    if query:
        await query.answer()
        
        if not update.effective_user: return

        await context.bot.send_message(update.effective_user.id, str(query.data)+str(datetime.datetime.now()))
        await asyncio.sleep(1)
        con_log("****", query.data, "****")
        



async def init_telegram_bot():

    global telegram_bot

    telegram_bot = Application.builder().token(str(os.getenv("TELEGRAM_TOKEN"))).build()    

    await telegram_bot.initialize()

    # Добавление обработчиков
    telegram_bot.add_handler(CommandHandler("start", start))
    #telegram_bot.add_handler(CallbackQueryHandler(default_hander))

    telegram_bot.add_handler(CallbackQueryHandler(on_select_network, pattern="^select_network$"))

    #telegram_bot.add_handler(CallbackQueryHandler(on_subscription, pattern="^subscription$"))
    #telegram_bot.add_handler(CallbackQueryHandler(on_contacts, pattern="^contacts$"))

    await make_select_neural_networks_handlers(telegram_bot)
    #await make_payment_neural_networks_handlers(telegram_bot)
    #await make_tariffs_handlers(telegram_bot)



    # Устанавливаем webhook
    webhook_url = f"{os.getenv("APP_URL")}/bot/{os.getenv("TELEGRAM_TOKEN")}"
    await telegram_bot.bot.set_webhook(webhook_url)    
    

    con_log("*********************init_telegram_bot**************************")



@csrf_exempt
async def telegram_webhook(request: HttpRequest):

    global telegram_bot

    if request.method == "POST":
        try:
            data = json.loads(request.body.decode('utf-8'))

            if telegram_bot != None:

                update = Update.de_json(data, telegram_bot.bot)

                await telegram_bot.process_update(update)

                return JsonResponse({"status": "ok"})

        except Exception as e:
            con_log(f"Ошибка обработки Webhook: {e}")

        return JsonResponse({"status": "ok"})
     
    return JsonResponse({"error": "Invalid request"}, status=400)