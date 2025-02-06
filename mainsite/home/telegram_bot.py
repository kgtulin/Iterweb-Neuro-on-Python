import asyncio
import datetime
import json
import logging
import os
import re

from asgiref.sync import async_to_sync, sync_to_async
from django.http import HttpRequest, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from home.billing import (check_subscription, check_user_from_id, create_invoice,
                          create_user_from_id, create_yk_payment, get_invoice_description, get_subscriptions_periods,
                          get_user_from_id, make_tariff_title)
from home.model import NeuralNetwork, Tariff, User
from home.tools import conlog, fmt_num
from telegram import (CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message,
                      Update)
from telegram.ext import (Application, ApplicationBuilder,
                          CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters)

from home.chat_gpt import makeChatGPTBot, chat_gpt_reply_message


# Настройка логгера
logger = logging.getLogger("django")  # Получаем логгер для текущего модуля


conlog("_name_2", __name__)

async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Глобальный обработчик ошибок для логирования.
    """
    # Логируем основную ошибку
    logger.error(
        msg="Exception while telegram handling an update:",
        exc_info=context.error
    )

    # Логируем детали обновления, если они есть
    if isinstance(update, Update):
        logger.error(f"Update that caused the error: {update}")

    # Опционально: уведомить пользователя о возникновении ошибки
    if isinstance(update, Update) and update.effective_chat:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Произошла ошибка. Пожалуйста, попробуйте позже."
        )
        


telegram_bot: Application

def escape_markdown(text: str)->str:
    # Экранирование специальных символов в Markdown V2
    return re.sub(r'([_*[\]()~`>#+\-=|{}.!])', r'\\\1', text)



def make_tariff_detail(neural:str, tariff:str, cost:float, economy:float):
    return neural + " " + tariff + " " + fmt_num(cost) + " руб." + " Экономия "+ fmt_num(economy) + " руб."


async def create_telegram_user(update: Update)->User:

    assert update.effective_user is not None

    full_name = update.effective_user.first_name
    last_name= update.effective_user.last_name

    if  last_name is not None: full_name= full_name + " " + last_name

    return(await create_user_from_id(update.effective_user.id, str(update.effective_user.username), full_name))



#"select" | "payment"
@sync_to_async
def get_neural_networks_keyboard(mode):

    networks = NeuralNetwork.objects.all()
    keyboards = []

    
    for network in networks:

        if not network.active: continue

        if mode=="select":
            keyboards.append([InlineKeyboardButton(network.title, callback_data="select_network_"+str(network.pk))])
            conlog("keyboard: select_network_"+str(network.pk))
            
        elif not network.free :
            conlog("keyboard: payment_network_"+str(network.pk))
            keyboards.append([InlineKeyboardButton(network.title, callback_data="payment_network_"+str(network.pk))])


    return InlineKeyboardMarkup(keyboards)


@sync_to_async
def get_tariffs_keyboard(neural_network:NeuralNetwork):

    keyboards = []    

    for tariff in neural_network.tariffs.all():
        if not tariff.active: continue
        kyeboard = [InlineKeyboardButton(
            make_tariff_detail(neural_network.title, tariff.title, float(tariff.cost), float(tariff.economy)),
            callback_data="tariff_"+str(tariff.pk))]
        
        keyboards.append(kyeboard)
    
    if len(keyboards) == 0: return None

    return InlineKeyboardMarkup(keyboards)



async def make_payment_neural_networks_handlers(bot: Application):

    networks = await sync_to_async(lambda: [network for network in NeuralNetwork.objects.all()])()

    for network in networks:
        hander_data="payment_network_"+str(network.pk)

        def create_handler(network):
            async def handler(update: Update, context: ContextTypes.DEFAULT_TYPE):

                conlog("payment_hadler")

                query = update.callback_query

                if query:
                    await query.answer()

                    if not update.effective_user: return

                    user:User
                    if await check_user_from_id(update.effective_user.id):
                        user=await get_user_from_id(update.effective_user.id)
                    else:
                        user=await create_telegram_user(update)

                    await context.bot.send_message(user.telegram_id, text=f"Выберите тариф на {network.title}", reply_markup=await get_tariffs_keyboard(network), parse_mode="Markdown")
                    
            return handler
        bot.add_handler(CallbackQueryHandler(create_handler(network), pattern=hander_data))



async def make_select_neural_networks_handlers(bot: Application):

    networks = await sync_to_async(lambda: [network for network in NeuralNetwork.objects.all()])()

    for network in networks:
    
        hander_data="select_network_"+str(network.pk)

        conlog("Select Handler: "+hander_data)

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
                        user=await create_telegram_user(update)

                    user.current_neural_network= network
                    await sync_to_async(user.save)()


                    if await check_subscription(user, network):
                        await context.bot.send_message(user.telegram_id, text="Выбрана нейросеть \""+network.title+"\"")
                    else:
                        message="Подписка на нейросеть \"" + network.title + "\" закончилась.\n" + "Выберите тариф для возобновления подписки:"
                        await context.bot.send_message(user.telegram_id, text=message, reply_markup=await get_tariffs_keyboard(network))
            
            return handler

        bot.add_handler(CallbackQueryHandler(create_handler(network), pattern=hander_data))


async def make_tariffs_handlers(bot: Application):

    #networks = await sync_to_async(lambda: [network for network in NeuralNetwork.objects.all()])()
    networks = await sync_to_async( lambda: list(NeuralNetwork.objects.all()) )()

    for network in networks:

        tariffs = await sync_to_async(lambda: (list(network.tariffs.all())))()

        for tariff in tariffs:
            hander_data="tariff_"+str(tariff.pk)

            conlog("Tariff Handler: "+hander_data)

            def create_handler(network:NeuralNetwork, tariff:Tariff):
                async def handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
                    query = update.callback_query
                    if query:
                        await query.answer()

                    if update.effective_user:

                        user:User
                        if await check_user_from_id(update.effective_user.id):
                            user=await get_user_from_id(update.effective_user.id)
                        else:
                            user=await create_telegram_user(update)

                        invoice=await create_invoice(user, tariff)

                        descr = get_invoice_description(invoice)

                        payment = create_yk_payment(invoice, descr)
                        assert payment.confirmation is not None 
                        assert payment.id is not None

                        invoice.payment_id = payment.id

                        await sync_to_async(invoice.save)()

                        keyboard = [[
                            InlineKeyboardButton("Оплатить", url=payment.confirmation.confirmation_url)
                        ]]

                        reply_markup = InlineKeyboardMarkup(keyboard)

                        await context.bot.send_message(user.telegram_id, text=descr, reply_markup=reply_markup)
                return handler

            bot.add_handler(CallbackQueryHandler(create_handler(network, tariff), pattern=hander_data))    



async def on_select_network(update: Update, context: ContextTypes.DEFAULT_TYPE):

    query: CallbackQuery | None = update.callback_query
    if query:
        await query.answer()
        if not update.effective_user: return

        user:User
        if await check_user_from_id(update.effective_user.id):
            user=await get_user_from_id(update.effective_user.id)
        else:
            user=await create_telegram_user(update)

        neural = await sync_to_async(lambda: user.current_neural_network)()

        message=""

        if neural: message="Текущая нейросеть: *"+ escape_markdown(neural.title) + "*\\.\n\n"
        message +=  "Выберите нейросеть из списка:"

        await context.bot.send_message(user.telegram_id, text=message, reply_markup=await get_neural_networks_keyboard("select"), parse_mode="Markdown")



async def on_subscription(update: Update, context: ContextTypes.DEFAULT_TYPE):

    conlog("*** sbuscription ***")
    query = update.callback_query
    if query:
        await query.answer()
        if not update.effective_user: return

        user:User
        if await check_user_from_id(update.effective_user.id):
            user=await get_user_from_id(update.effective_user.id)
        else:
            user=await create_telegram_user(update)

        subscriptions= ["*"+escape_markdown(subscription)+"*" for subscription in await get_subscriptions_periods(user)]

        message=""

        if  len(subscriptions) > 0:
            message = "Ваши активные подписки:\n\n" + "\n".join(subscriptions) + "\n\n" "Для активации новой подписки или продления существующей выберите нейросеть:"
        else:
            message = "Для активации подписки выберите нейросеть."

        await context.bot.send_message(user.telegram_id, text=message, reply_markup=await get_neural_networks_keyboard("payment"), parse_mode="Markdown")


async def on_contacts(update: Update, context: ContextTypes.DEFAULT_TYPE):
    
    query = update.callback_query

    if query:
        await query.answer()

        if(update.effective_user):
            
            if await check_user_from_id(update.effective_user.id):
                user=await get_user_from_id(update.effective_user.id)
                #await context.bot.send_message(user.telegram_id, text="E-Mail: info@interweb.agency\nЧат поддержки: @kgtulin")
                await context.bot.send_message(user.telegram_id, text="Чат поддержки: @kktulin1, website: https://interweb.agency")


# Обработчик команды /start
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message: return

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
        conlog("****", query.data, "****")
        


async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if not update: return
    if not update.effective_user: return
    if not update.message: return

    user: User

    if await check_user_from_id(update.effective_user.id):
        user= await get_user_from_id(update.effective_user.id)
    else:
        user=await create_telegram_user(update)

    current_neural_network = await sync_to_async(lambda: user.current_neural_network)()

    if current_neural_network == None: 
        await context.bot.send_message(user.telegram_id, text="Не выбрана нейросеть. Выберите из списка", reply_markup=await get_neural_networks_keyboard("select"))
        return

    if not await check_subscription(user, current_neural_network): 

        message="Подписка на нейросеть \"" + current_neural_network.title + "\" закончилась.\n" + "Выберите тариф для возобновления подписки:"
        await context.bot.send_message(user.telegram_id, text=message, reply_markup=await get_tariffs_keyboard(current_neural_network))
        return

    #if current_neural_network.name == "gpt-4": #  or current_neural_network.name == "chat_gpt_mini":
    await chat_gpt_reply_message(update, context)


async def init_telegram_bot():

    global telegram_bot

    telegram_bot = Application.builder().token(str(os.getenv("TELEGRAM_TOKEN"))).build()    

    await telegram_bot.initialize()

    # Добавление обработчиков
    telegram_bot.add_handler(CommandHandler("start", start))
    telegram_bot.add_handler(CallbackQueryHandler(on_select_network, pattern="^select_network$"))
    telegram_bot.add_handler(CallbackQueryHandler(on_subscription, pattern="^subscription$"))
    telegram_bot.add_handler(CallbackQueryHandler(on_contacts, pattern="^contacts$"))
    telegram_bot.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, message_handler))
    telegram_bot.add_error_handler(error_handler)

    await make_select_neural_networks_handlers(telegram_bot)
    await make_payment_neural_networks_handlers(telegram_bot)
    await make_tariffs_handlers(telegram_bot)
    await makeChatGPTBot(telegram_bot)



    # Устанавливаем webhook
    webhook_url = f"{os.getenv("APP_URL")}/bot/{os.getenv("TELEGRAM_TOKEN")}"
    await telegram_bot.bot.set_webhook(webhook_url)    
    

    conlog("*********************init_telegram_bot**************************")



@csrf_exempt
async def telegram_webhook(request: HttpRequest):

    global telegram_bot

    if request.method == "POST":
        try:
            data = json.loads(request.body.decode('utf-8'))

            if telegram_bot is not None:

                update = Update.de_json(data, telegram_bot.bot)

                await telegram_bot.process_update(update)

                return JsonResponse({"status": "ok"})

        except Exception as e:
            conlog(f"Ошибка обработки Webhook: {e}")

        return JsonResponse({"status": "ok"})
     
    return JsonResponse({"error": "Invalid request"}, status=400)