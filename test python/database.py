import sqlite3
import json # Для хранения медалей и опций вопросов в виде JSON-строк

DATABASE_NAME = 'quiz_bot.db'

def init_db():
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()

    # Таблица для пользователей
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            score INTEGER DEFAULT 0,
            level INTEGER DEFAULT 1,
            last_bonus_time INTEGER DEFAULT 0,
            medals TEXT DEFAULT '[]'
        )
    """)

    # Таблица для вопросов викторины
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question TEXT NOT NULL,
            correct_answer TEXT NOT NULL,
            options TEXT NOT NULL
        )
    """)

    # Таблица для активных дуэлей
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS active_duels (
            duel_id INTEGER PRIMARY KEY AUTOINCREMENT,
            player1_id INTEGER NOT NULL,
            player2_id INTEGER NOT NULL,
            current_question_id INTEGER,
            player1_score INTEGER DEFAULT 0,
            player2_score INTEGER DEFAULT 0,
            current_turn INTEGER,
            status TEXT NOT NULL, -- pending, active, finished
            last_activity_time INTEGER
        )
    """)

    conn.commit()
    conn.close()

def add_question(question, correct_answer, options):
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute("INSERT INTO questions (question, correct_answer, options) VALUES (?, ?, ?)",
                   (question, correct_answer, json.dumps(options)))
    conn.commit()
    conn.close()

def get_random_question():
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT id, question, correct_answer, options FROM questions ORDER BY RANDOM() LIMIT 1")
    question_data = cursor.fetchone()
    conn.close()
    if question_data:
        q_id, question, correct_answer, options_str = question_data
        options = json.loads(options_str)
        return {'id': q_id, 'question': question, 'correct_answer': correct_answer, 'options': options}
    return None

def get_user(user_id):
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT user_id, score, level, last_bonus_time, medals FROM users WHERE user_id = ?", (user_id,))
    user_data = cursor.fetchone()
    conn.close()
    if user_data:
        u_id, score, level, last_bonus_time, medals_str = user_data
        return {'user_id': u_id, 'score': score, 'level': level, 'last_bonus_time': last_bonus_time, 'medals': json.loads(medals_str)}
    return None

def create_user(user_id):
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (user_id,))
    conn.commit()
    conn.close()

def update_user_score(user_id, score_change):
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET score = score + ? WHERE user_id = ?", (score_change, user_id))
    conn.commit()
    conn.close()

def update_user_level(user_id, new_level):
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET level = ? WHERE user_id = ?", (new_level, user_id))
    conn.commit()
    conn.close()

def update_last_bonus_time(user_id, timestamp):
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET last_bonus_time = ? WHERE user_id = ?", (timestamp, user_id))
    conn.commit()
    conn.close()

def update_user_medals(user_id, medals):
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET medals = ? WHERE user_id = ?", (json.dumps(medals), user_id))
    conn.commit()
    conn.close()

def reset_user_progress(user_id):
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET score = 0, level = 1, last_bonus_time = 0, medals = '[]' WHERE user_id = ?", (user_id,))
    conn.commit()
    conn.close()

def get_top_users(limit=10):
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT user_id, score, level FROM users ORDER BY score DESC LIMIT ?", (limit,))
    top_users = cursor.fetchall()
    conn.close()
    return [{'user_id': u_id, 'score': score, 'level': level} for u_id, score, level in top_users]

# Функции для работы с дуэлями
def create_duel(player1_id, player2_id, current_question_id, current_turn, status, last_activity_time):
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute("INSERT INTO active_duels (player1_id, player2_id, current_question_id, current_turn, status, last_activity_time) VALUES (?, ?, ?, ?, ?, ?)",
                   (player1_id, player2_id, current_question_id, current_turn, status, last_activity_time))
    duel_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return duel_id

def get_duel(duel_id=None, player_id=None, status=None):
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    query = "SELECT duel_id, player1_id, player2_id, current_question_id, player1_score, player2_score, current_turn, status, last_activity_time FROM active_duels WHERE 1=1"
    params = []
    if duel_id:
        query += " AND duel_id = ?"
        params.append(duel_id)
    if player_id:
        query += " AND (player1_id = ? OR player2_id = ?)"
        params.append(player_id)
        params.append(player_id)
    if status:
        query += " AND status = ?"
        params.append(status)
    
    cursor.execute(query, tuple(params))
    duel_data = cursor.fetchone()
    conn.close()
    if duel_data:
        d_id, p1_id, p2_id, q_id, p1_score, p2_score, turn, stat, last_time = duel_data
        return {
            'duel_id': d_id,
            'player1_id': p1_id,
            'player2_id': p2_id,
            'current_question_id': q_id,
            'player1_score': p1_score,
            'player2_score': p2_score,
            'current_turn': turn,
            'status': stat,
            'last_activity_time': last_time
        }
    return None

def update_duel_status(duel_id, new_status):
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute("UPDATE active_duels SET status = ? WHERE duel_id = ?", (new_status, duel_id))
    conn.commit()
    conn.close()

def update_duel_scores(duel_id, player1_score, player2_score):
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute("UPDATE active_duels SET player1_score = ?, player2_score = ? WHERE duel_id = ?", (player1_score, player2_score, duel_id))
    conn.commit()
    conn.close()

def update_duel_turn(duel_id, new_turn):
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute("UPDATE active_duels SET current_turn = ? WHERE duel_id = ?", (new_turn, duel_id))
    conn.commit()
    conn.close()

def update_duel_question(duel_id, question_id):
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute("UPDATE active_duels SET current_question_id = ? WHERE duel_id = ?", (question_id, duel_id))
    conn.commit()
    conn.close()

def update_duel_last_activity_time(duel_id, timestamp):
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute("UPDATE active_duels SET last_activity_time = ? WHERE duel_id = ?", (timestamp, duel_id))
    conn.commit()
    conn.close()

def delete_duel(duel_id):
    conn = sqlite3.connect(DATABASE_NAME)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM active_duels WHERE duel_id = ?", (duel_id,))
    conn.commit()
    conn.close()

# Инициализация базы данных при первом импорте
init_db()

# Добавление нескольких тестовых вопросов (можно удалить после добавления реальных)
# add_question("Столица Франции?", "Париж", ["Берлин", "Лондон", "Рим", "Париж"])
# add_question("Какая планета известна как Красная планета?", "Марс", ["Венера", "Юпитер", "Марс", "Сатурн"])
# add_question("Сколько континентов на Земле?", "7", ["5", "6", "7", "8"])
