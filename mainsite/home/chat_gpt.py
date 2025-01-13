from ast import Raise
import math
import os
from typing import List

from httpx import get
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update

from home.billing import check_user_from_id, create_user_from_id, get_user_from_id
from home.model import ChatGPTDialog, ChatGPTDialogMessage, User
from asgiref.sync import async_to_sync, sync_to_async

from telegram.ext import (Application, ApplicationBuilder, CallbackQueryHandler, CommandHandler, ContextTypes)


from collections import namedtuple

from home.tools import conlog

# Создание именованного кортежа ChatGPTMessage
ChatGPTMessage = namedtuple('ChatGPTMessage', ['role', 'content'])


@sync_to_async
def get_last_chatgpt_dialog(userId:int) -> ChatGPTDialog:

    user= async_to_sync(get_user_from_id)(userId)

    dialog  = user.dialogs.last()

    if dialog is None:
        dialog = ChatGPTDialog(user=user)
        dialog.save()
    else:
        dialog= dialog

    return dialog


@sync_to_async
def get_last_chatgpt_message(userId:int):
    user = async_to_sync(get_user_from_id)(userId)

    dialog= async_to_sync(get_last_chatgpt_dialog)(userId)
    
    return dialog.messages.last()

@sync_to_async
def create_question_to_chatgpt(userId:int, question:str):

    dialog= async_to_sync(get_last_chatgpt_dialog)(userId)

    message = ChatGPTDialogMessage(dialog=dialog, question=question)
    message.save()

    return message

@sync_to_async
def create_new_chatgpt_dialog(userId:int):

    user= async_to_sync(get_user_from_id)(userId)


    dialog = dialogs=user.dialogs.last()

    #Если последний диалог в списке пуст, возвращаем его
    if dialog is not None and dialog.messages.count()==0: return dialog;

    #Создаем новый диалог
    dialog = ChatGPTDialog(user=user)
    dialog.save()

    return dialog

@sync_to_async
def move_last_message_to_new_chatgpt_dialog(userId:int):

    user = async_to_sync(get_user_from_id)(userId)
    dialog = async_to_sync(get_last_chatgpt_dialog)(userId)

    #Если сообщений 1 или меньше ничего не делаем
    if dialog.messages.count() <2: return

    message=dialog.messages.last()
    if message is None: return

    newDialog = async_to_sync(create_new_chatgpt_dialog)(userId)
    newMessage = ChatGPTDialogMessage(dialog=newDialog, question=message.question)
    newMessage.save()

    message.delete()



# Пример использования
#message = ChatGPTMessage(role="user", content="Hello, how are you?")
@sync_to_async
def prepare_query_to_chatgpt(userId:int) -> list[ChatGPTMessage]:

    dialog = async_to_sync(get_last_chatgpt_dialog)(userId)

    #//Формируем массив сообщений на основе истории из диалога
    result:list[ChatGPTMessage] = []

    for item in dialog.messages.all():

        result.append(ChatGPTMessage(role="user", content=item.question))
        
        answer = item.answer
        if len(answer) :
            result.append(ChatGPTMessage(role="assistant", content=answer))

    return result


#Регистрирует сообщение от OpenAI в диалоге
@sync_to_async
def registry_answer_from_chatgpt(answer:str, userId:int):

    user= async_to_sync(get_user_from_id)(userId)    

    dialog = user.dialogs.last()
    if dialog is None: return

    message = dialog.messages.last()
    if message is None: return

    message.answer=answer
    message.save()


async def new_chatgpt_dialog(update: Update, context: ContextTypes.DEFAULT_TYPE):

    assert update.effective_user is not None
    
    await create_new_chatgpt_dialog(update.effective_user.id)

    query = update.callback_query
    if query is None: return
    
    await query.answer()

    if not update.effective_user: return
    
    user:User

    id = update.effective_user.id

    if await check_user_from_id(id):
        user=await get_user_from_id(id)
    else:
        user=await create_user_from_id(id, str(update.effective_user.username), update.effective_user.first_name)

    await context.bot.send_message(user.telegram_id, text="Начат новый диалог с ChatGPT")


async def continue_with_new_chatgpt_dialog(update: Update, context: ContextTypes.DEFAULT_TYPE):

    query = update.callback_query
    if query is None: return
    if not update.effective_user: return

    await query.answer()
  
    user= await get_user_from_id(update.effective_user.id)

    #Переносим текущее сообщение в новый диалог
    await move_last_message_to_new_chatgpt_dialog(user.telegram_id)
    message= await get_last_chatgpt_message(user.telegram_id)
    if not message: return

    await context.bot.send_message(user.telegram_id, text=f"Сообщение {message.question} получено в новый диалог")

    #Отсылаем запрос на АПИ
    conlog(await prepare_query_to_chatgpt(user.telegram_id))

    #Регистрируем ответ от АПИ
    await registry_answer_from_chatgpt("Сообщение от нового диалога получено", user.telegram_id)

    await context.bot.send_message(user.telegram_id, text=f"Посмотреть ответ можно по адресу: {os.getenv('APP_URL')}/chatgpt_message?id={message.pk}")


async def continue_with_exists_chatgpt_dialog(update: Update, context: ContextTypes.DEFAULT_TYPE):

    query = update.callback_query
    if query is None: return
    if not update.effective_user: return

    await query.answer()
  
    user= await get_user_from_id(update.effective_user.id)

    message= await get_last_chatgpt_message(user.telegram_id)
    if not message: return

    await context.bot.send_message(user.telegram_id, text=f"Сообщение {message.question} получено в продолженный диалог")

    #Отсылаем запрос на АПИ
    conlog(await prepare_query_to_chatgpt(user.telegram_id))

    #Регистрируем ответ от АПИ
    await registry_answer_from_chatgpt("Сообщение от продолженного диалога получено", user.telegram_id)

    await context.bot.send_message(user.telegram_id, text=f"Посмотреть ответ можно по адресу: {os.getenv("APP_URL")}/chatgpt_message?id={message.pk}")



@sync_to_async
def makeChatGPTBot(bot: Application):

    bot.add_handler(CallbackQueryHandler(new_chatgpt_dialog, pattern="new_chatgpt_dialog"))
    bot.add_handler(CallbackQueryHandler(continue_with_new_chatgpt_dialog, pattern="continue_with_new_chatgpt_dialog"))
    bot.add_handler(CallbackQueryHandler(continue_with_exists_chatgpt_dialog, pattern="continue_with_exists_chatgpt_dialog"))    




async def chat_gpt_reply_message(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if update.message is None: return
    if not update.effective_user: return
    if not update.message.text: return

    messageText = update.message.text
    fromId = update.effective_user.id


    #/Сохраняем предыдущее сообщение
    prevMessage = await get_last_chatgpt_message(fromId)

    #Создаем новый запрос
    message = await create_question_to_chatgpt(fromId, messageText)

    #Проверяем не пора ли создавать новый диалог
    if prevMessage:

        # Вычисляем разницу в секундах
        differenceInSec =  (message.created_at - prevMessage.created_at).total_seconds() 

        #Преобразуем екунды в минуты
        differenceInMinutes =  math.floor(differenceInSec  / 60)

        if differenceInMinutes >= 0:
            
            keyboard = [[
                InlineKeyboardButton("Начать новый диалог", callback_data="continue_with_new_chatgpt_dialog"),
                InlineKeyboardButton("Продолжить диалог", callback_data="continue_with_exists_chatgpt_dialog"),
            ]]

            await context.bot.send_message(fromId, text="Вижу вы вернулись!", reply_markup=InlineKeyboardMarkup(keyboard))
            return


    await context.bot.send_message(fromId, text=f"Сообщение {message.question} получено")


    #Отсылаем запрос на АПИ
    conlog(await prepare_query_to_chatgpt(fromId));

    #Регистрируем ответ от АПИ
    await registry_answer_from_chatgpt("Сообщение " + messageText + " получено", fromId);

    await context.bot.send_message(fromId, text=f"Посмотреть ответ можно по адресу: {os.getenv("APP_URL")}/chatgpt_message?id={message.pk}")