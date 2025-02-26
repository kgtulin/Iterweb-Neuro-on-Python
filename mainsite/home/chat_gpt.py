from ast import Raise
import math
import os
from typing import List

from httpx import get
from openai import OpenAI
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update

from home.billing import check_user_from_id, create_user_from_id, get_user_from_id
from home.model import ChatGPTDialog, ChatGPTDialogMessage, NeuralNetwork, User
from asgiref.sync import async_to_sync, sync_to_async

from telegram.ext import (Application, ApplicationBuilder, CallbackQueryHandler, CommandHandler, ContextTypes)


from collections import namedtuple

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

    #Оставляем только последние 10 диалогов
    while user.dialogs.count() > 10:
        dlg= user.dialogs.first()
        if dlg is not None: dlg.delete()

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
def prepare_query_to_chatgpt(userId:int): # -> list[ChatGPTMessage]:

    dialog = async_to_sync(get_last_chatgpt_dialog)(userId)

    #//Формируем массив сообщений на основе истории из диалога
    result = []

    result.append({"role":"system", "content":"Дай ответ в формате Markdown"})

    for item in dialog.messages.all():

        result.append({"role":"user", "content": item.question})
        
        answer = item.answer
        if len(answer) :
            result.append({"role":"assistant", "content": answer})

    return result


def split_text(text, limit=4096):
    """Разбивает текст на части по лимиту символов, стараясь не разрывать разметку Markdown."""
    parts = []
    while len(text) > limit:
        # Ищем последнее место для разреза, чтобы не сломать разметку
        cut_index = text.rfind('\n', 0, limit)
        if cut_index == -1:
            cut_index = text.rfind(' ', 0, limit)
        if cut_index == -1:
            cut_index = limit
        parts.append(text[:cut_index])
        text = text[cut_index:].strip()
    parts.append(text)
    return parts


def escape_markdown_v2(text):
    """
    Экранирует текст для использования в MarkdownV2, сохраняя возможность форматирования.
    """
    # Список символов, которые всегда необходимо экранировать в любом контексте
    special_chars = [
        '_', '*', '[', ']', '(', ')', '~', '`', '>', '#', '+', '-', '=', '|', '{', '}', '.', '!'
    ]

    # Экранирование всех специальных символов
    escaped_text = ''
    for char in text:
        if char in special_chars:
            escaped_text += '\\' + char
        else:
            escaped_text += char
    return escaped_text


@sync_to_async
def send_message_to_chatgpt(message: ChatGPTDialogMessage, update: Update, context: ContextTypes.DEFAULT_TYPE):

    assert update.effective_user is not None
    user= async_to_sync(get_user_from_id)(update.effective_user.id)
    assert user.current_neural_network is not None

    telegram_msg = async_to_sync(context.bot.send_message)(user.telegram_id, text="Обработка запроса, пожалуйста, подождите...")

    client = OpenAI(api_key=os.getenv("OPEN_AI_KEY"))

    try:
        completion = client.chat.completions.create(
            model = user.current_neural_network.name,
            messages = async_to_sync(prepare_query_to_chatgpt)(update.effective_user.id),
            max_tokens=1000)
        
    except Exception as e:
        async_to_sync(context.bot.send_message)(user.telegram_id, text="Ошибка отправки данных, попробуйте позже: " + str(e))
        raise e

    full_text = completion.choices[0].message.content or ""

    if full_text is not None:
        async_to_sync(registry_answer_from_chatgpt)(full_text, user.telegram_id)

    try:
        async_to_sync(telegram_msg.edit_text)(escape_markdown_v2(full_text), parse_mode='MarkdownV2')
        
    except Exception as e:
        async_to_sync(context.bot.send_message)(user.telegram_id, text="Ошибка отправки данных, попробуйте позже: " + str(e))
        async_to_sync(context.bot.send_message)(user.telegram_id, text=f"Посмотреть форматированный ответ можно по адресу: {os.getenv('APP_URL')}/chatgpt_message?id={message.pk}")
        async_to_sync(telegram_msg.edit_text)(full_text)        
        raise e


    async_to_sync(context.bot.send_message)(user.telegram_id, text=f"Посмотреть форматированный ответ можно по адресу: {os.getenv('APP_URL')}/chatgpt_message?id={message.pk}")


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


@sync_to_async
def continue_with_new_chatgpt_dialog(update: Update, context: ContextTypes.DEFAULT_TYPE):

    query = update.callback_query
    if query is None: return
    if not update.effective_user: return

    async_to_sync(query.answer)()
  
    user= async_to_sync(get_user_from_id)(update.effective_user.id)

    assert user.current_neural_network is not None

    #Переносим текущее сообщение в новый диалог
    async_to_sync(move_last_message_to_new_chatgpt_dialog)(user.telegram_id)

    message= async_to_sync(get_last_chatgpt_message)(user.telegram_id)
    assert message is not None

    async_to_sync(send_message_to_chatgpt)(message, update, context)

@sync_to_async
def continue_with_exists_chatgpt_dialog(update: Update, context: ContextTypes.DEFAULT_TYPE):

    query = update.callback_query
    if query is None: return
    if not update.effective_user: return

    async_to_sync(query.answer)()
  
    user= async_to_sync(get_user_from_id)(update.effective_user.id)
    assert user.current_neural_network is not None

    message= async_to_sync(get_last_chatgpt_message)(user.telegram_id)
    assert message is not None

    async_to_sync(send_message_to_chatgpt)(message, update, context)


@sync_to_async
def makeChatGPTBot(bot: Application):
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

        if differenceInMinutes >= 5:
            
            keyboard = [[
                InlineKeyboardButton("Начать новый диалог", callback_data="continue_with_new_chatgpt_dialog"),
                InlineKeyboardButton("Продолжить диалог", callback_data="continue_with_exists_chatgpt_dialog"),
            ]]

            await context.bot.send_message(fromId, text="Вижу вы вернулись!", reply_markup=InlineKeyboardMarkup(keyboard))
            return


    await send_message_to_chatgpt(message, update, context)