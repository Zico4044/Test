from telegram import Update, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, MessageHandler, filters, CallbackQueryHandler
import random
import time
import database

# Инициализация базы данных
database.init_db()

TOKEN = "8304330517:AAHCeOuBqQN_gd8cHZwYTxg8wjiFIR1242k"

# Словари для хранения текущего состояния
quiz_state = {}
duel_invitations = {} # {duel_id: {challenger_id, challenged_id, message_id}}
active_duels_game = {} # {duel_id: {player1_id, player2_id, current_question_id, player1_score, player2_score, current_turn}}


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    database.create_user(user_id)
    keyboard = [
        [KeyboardButton("Начать викторину")],
        [KeyboardButton("Мой профиль"), KeyboardButton("Рейтинг")],
        [KeyboardButton("Бонус"), KeyboardButton("Сбросить прогресс")]
    ]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True, one_time_keyboard=False)
    await update.message.reply_text("Привет! Я бот-викторина. Выбери действие:", reply_markup=reply_markup)

async def send_question(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    question_data = database.get_random_question()
    if not question_data:
        await update.message.reply_text("Извините, пока нет вопросов в базе данных. Пожалуйста, добавьте их.")
        return

    question_text = question_data['question']
    correct_answer = question_data['correct_answer']
    options = question_data['options']

    # Перемешиваем варианты ответов
    random.shuffle(options)

    quiz_state[user_id] = {
        'question_id': question_data['id'],
        'correct_answer': correct_answer,
        'options': options
    }

    keyboard_buttons = [[KeyboardButton(option)] for option in options]
    reply_markup = ReplyKeyboardMarkup(keyboard_buttons, resize_keyboard=True, one_time_keyboard=True)

    await update.message.reply_text(question_text, reply_markup=reply_markup)

async def handle_answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_answer = update.message.text

    # Проверяем, является ли ответ частью викторины
    if user_id in quiz_state:
        current_question = quiz_state[user_id]
        correct_answer = current_question['correct_answer']

        user = database.get_user(user_id)
        score = user['score']
        level = user['level']

        if user_answer == correct_answer:
            database.update_user_score(user_id, 10) # Добавляем 10 очков за правильный ответ
            new_score = score + 10
            await update.message.reply_text(f"Верно! Твой счет: {new_score}")
            # Простая логика повышения уровня (можно улучшить)
            if new_score >= level * 50:
                new_level = level + 1
                database.update_user_level(user_id, new_level)
                await update.message.reply_text(f"Поздравляем! Ты достиг нового уровня: {new_level}!")
        else:
            database.update_user_score(user_id, -5) # Отнимаем 5 очков за неправильный ответ
            new_score = score - 5
            await update.message.reply_text(f"Неверно. Правильный ответ: {correct_answer}. Твой счет: {new_score}")

        del quiz_state[user_id] # Удаляем состояние вопроса после ответа
        await send_question(update, context) # Отправляем следующий вопрос
    # Проверяем, является ли ответ частью дуэли
    elif any(duel['current_turn'] == user_id for duel in active_duels_game.values()):
        # Логика обработки ответа в дуэли будет здесь
        # Пока заглушка
        await update.message.reply_text("Это ответ на дуэль. Логика дуэли пока не реализована полностью.")
    else:
        await update.message.reply_text("Я не понял твою команду. Пожалуйста, используй кнопки или команды.")


async def my_profile(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user = database.get_user(user_id)
    if user:
        medals_str = ", ".join(user['medals']) if user['medals'] else "Нет"
        await update.message.reply_text(f"Твой профиль:\n"
                                       f"Очки: {user['score']}\n"
                                       f"Уровень: {user['level']}\n"
                                       f"Медали: {medals_str}")
    else:
        await update.message.reply_text("Профиль не найден. Пожалуйста, начни игру командой /start.")

async def get_bonus(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user = database.get_user(user_id)
    if not user:
        await update.message.reply_text("Пожалуйста, начни игру командой /start.")
        return

    current_time = int(time.time())
    last_bonus_time = user['last_bonus_time']
    
    # 3600 секунд = 1 час
    if current_time - last_bonus_time >= 3600:
        database.update_user_score(user_id, 5)
        database.update_last_bonus_time(user_id, current_time)
        await update.message.reply_text("Ты получил бонус +5 очков!")
    else:
        remaining_time = 3600 - (current_time - last_bonus_time)
        minutes = remaining_time // 60
        seconds = remaining_time % 60
        await update.message.reply_text(f"Бонус можно получить раз в час. Осталось: {minutes} мин {seconds} сек.")

async def reset_progress(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    database.reset_user_progress(user_id)
    await update.message.reply_text("Твой прогресс сброшен. Начни новую игру!")

async def show_rating(update: Update, context: ContextTypes.DEFAULT_TYPE):
    top_users = database.get_top_users(10)
    if not top_users:
        await update.message.reply_text("Рейтинг пока пуст.")
        return

    rating_message = "🏆 **Топ игроков:**\n"
    medals = ["🥇", "🥈", "🥉"]
    for i, user_data in enumerate(top_users):
        medal = medals[i] if i < 3 else ""
        rating_message += f"{medal} ID: {user_data['user_id']}, Очки: {user_data['score']}, Уровень: {user_data['level']}\n"
    
    await update.message.reply_text(rating_message, parse_mode='Markdown')

async def duel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    challenger_id = update.effective_user.id
    challenger_name = update.effective_user.first_name

    if not context.args or not context.args[0].isdigit():
        await update.message.reply_text("Чтобы вызвать на дуэль, используй команду /duel <ID пользователя>. "
                                       "ID пользователя можно узнать в его профиле или при пересылке сообщения.")
        return

    challenged_id = int(context.args[0])

    if challenger_id == challenged_id:
        await update.message.reply_text("Ты не можешь вызвать сам себя на дуэль!")
        return

    challenged_user = database.get_user(challenged_id)
    if not challenged_user:
        await update.message.reply_text("Пользователь с таким ID не найден. Убедись, что он уже взаимодействовал с ботом.")
        return

    # Проверка на активные или ожидающие дуэли для обоих игроков
    existing_duel = database.get_duel(player_id=challenger_id, status='pending') or \
                    database.get_duel(player_id=challenger_id, status='active') or \
                    database.get_duel(player_id=challenged_id, status='pending') or \
                    database.get_duel(player_id=challenged_id, status='active')
    
    if existing_duel:
        await update.message.reply_text("Один из игроков уже участвует в дуэли или ожидает подтверждения.")
        return

    # Создаем новую дуэль в базе данных со статусом 'pending'
    duel_id = database.create_duel(challenger_id, challenged_id, None, None, 'pending', int(time.time()))

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("Принять", callback_data=f"accept_duel_{duel_id}"),
         InlineKeyboardButton("Отклонить", callback_data=f"reject_duel_{duel_id}")]
    ])

    await update.message.reply_text(f"@{challenger_name} вызвал тебя на дуэль! Принимаешь вызов?", reply_markup=keyboard)
    await context.bot.send_message(chat_id=challenger_id, text=f"Ты вызвал пользователя {challenged_id} на дуэль. Ожидаем ответа.")

async def handle_duel_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer() # Отвечаем на callback query, чтобы убрать "часики"

    data = query.data.split('_')
    action = data[0]
    duel_id = int(data[2])
    
    duel_info = database.get_duel(duel_id=duel_id)

    if not duel_info:
        await query.edit_message_text("Эта дуэль не найдена или уже завершена.")
        return

    challenger_id = duel_info['player1_id']
    challenged_id = duel_info['player2_id']
    current_user_id = query.from_user.id

    if current_user_id not in [challenger_id, challenged_id]:
        await query.edit_message_text("Ты не участник этой дуэли.")
        return

    if duel_info['status'] != 'pending':
        await query.edit_message_text("Эта дуэль уже не находится в статусе ожидания.")
        return

    if action == "accept":
        if current_user_id == challenged_id:
            database.update_duel_status(duel_id, 'active')
            # Отправляем первый вопрос первому игроку
            await context.bot.send_message(chat_id=challenger_id, text=f"Пользователь {query.from_user.first_name} принял твой вызов! Дуэль начинается!")
            await context.bot.send_message(chat_id=challenged_id, text="Ты принял вызов! Дуэль начинается!")
            
            # Начинаем дуэль, отправляя первый вопрос
            await send_duel_question(duel_id, challenger_id, context)
        else:
            await query.edit_message_text("Ты не можешь принять свой собственный вызов.")
    elif action == "reject":
        if current_user_id == challenged_id:
            database.delete_duel(duel_id)
            await query.edit_message_text("Ты отклонил вызов на дуэль.")
            await context.bot.send_message(chat_id=challenger_id, text=f"Пользователь {query.from_user.first_name} отклонил твой вызов на дуэль.")
        else:
            await query.edit_message_text("Ты не можешь отклонить свой собственный вызов.")

async def send_duel_question(duel_id, player_id, context: ContextTypes.DEFAULT_TYPE):
    question_data = database.get_random_question()
    if not question_data:
        # Если нет вопросов, завершаем дуэль
        database.delete_duel(duel_id)
        await context.bot.send_message(chat_id=player_id, text="Извините, нет вопросов для дуэли. Дуэль отменена.")
        return

    question_text = question_data['question']
    options = question_data['options']
    random.shuffle(options)

    database.update_duel_question(duel_id, question_data['id'])
    database.update_duel_turn(duel_id, player_id)
    database.update_duel_last_activity_time(duel_id, int(time.time()))

    keyboard_buttons = [[KeyboardButton(option)] for option in options]
    reply_markup = ReplyKeyboardMarkup(keyboard_buttons, resize_keyboard=True, one_time_keyboard=True)

    await context.bot.send_message(chat_id=player_id, text=f"Твой ход! Вопрос:\n{question_text}", reply_markup=reply_markup)
    
    # Сохраняем состояние дуэли в оперативной памяти для быстрой проверки ответов
    active_duels_game[duel_id] = {
        'player1_id': database.get_duel(duel_id)['player1_id'],
        'player2_id': database.get_duel(duel_id)['player2_id'],
        'current_question_id': question_data['id'],
        'correct_answer': question_data['correct_answer'],
        'options': options,
        'current_turn': player_id,
        'player1_score': database.get_duel(duel_id)['player1_score'],
        'player2_score': database.get_duel(duel_id)['player2_score']
    }


def main():
    application = ApplicationBuilder().token(TOKEN).build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("quiz", send_question))
    application.add_handler(CommandHandler("profile", my_profile))
    application.add_handler(CommandHandler("bonus", get_bonus))
    application.add_handler(CommandHandler("reset", reset_progress))
    application.add_handler(CommandHandler("rating", show_rating))
    application.add_handler(CommandHandler("duel", duel)) # Добавляем обработчик для команды /duel

    # Обработчик текстовых сообщений для ответов на викторину и кнопок
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_answer))
    application.add_handler(MessageHandler(filters.Regex("^Начать викторину$"), send_question))
    application.add_handler(MessageHandler(filters.Regex("^Мой профиль$"), my_profile))
    application.add_handler(MessageHandler(filters.Regex("^Рейтинг$"), show_rating))
    application.add_handler(MessageHandler(filters.Regex("^Бонус$"), get_bonus))
    application.add_handler(MessageHandler(filters.Regex("^Сбросить прогресс$"), reset_progress))

    # Обработчик для Inline-кнопок дуэли
    application.add_handler(CallbackQueryHandler(handle_duel_callback, pattern=r"^(accept|reject)_duel_\d+$"))


    application.run_polling()

if __name__ == "__main__":
    main()
