import os
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3

app = Flask(__name__)
app.secret_key = 'your_secret_key_here'  # ⚠️ Обязательно для сессий! В продакшене используйте сложный ключ.

DATABASE = 'KaLL.db'

def init_db():
    """Создаёт таблицы users и messages, если их ещё нет"""
    with sqlite3.connect(DATABASE) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,   
                password_hash TEXT NOT NULL,
                fname TEXT NOT NULL,
                lname TEXT NOT NULL,
                age INTEGER NOT NULL,
                avatar TEXT
            )
        """)
        # 🛠️ ИСПРАВЛЕНО: Имя таблицы было 'users', а должно быть 'messages'. Также исправлено имя внешнего ключа.
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS messages(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,   
                content TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        """)
        conn.commit()

init_db()  # Вызываем при запуске

def get_db_connection():
    """Создаёт подключение к базе данных"""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row  # Позволяет обращаться к столбцам по имени
    return conn

def add_message(user_id, content):
    """Добавляет новое сообщение в базу данных."""
    if not content.strip():
        print('Ваше сообщение пустое')
        return False
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            # 🛠️ ИСПРАВЛЕНО: Вставляем в таблицу 'messages', а не 'users'
            cursor.execute("""
                INSERT INTO messages (user_id, content) 
                VALUES (?, ?)
            """, (user_id, content))
            conn.commit()
        print('Сообщение успешно добавлено')
        return True
    except Exception as e:
        print(f'Ошибка при добавлении сообщения: {e}')
        return False

def get_all_messages():
    """Получает все сообщения с именами пользователей, отсортированные по времени"""
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            # 🛠️ ИСПРАВЛЕНО: Имена таблиц 'messages' и 'users'. JOIN по 'user_id'
            cursor.execute(
                '''SELECT u.fname, u.lname, u.avatar, m.content, m.timestamp, m.user_id
                FROM messages m
                JOIN users u ON m.user_id = u.id
                ORDER BY m.timestamp ASC
                ''')
            return cursor.fetchall()
    except Exception as e:
        print(f'Ошибка при получении сообщений: {e}')
        return []

@app.route('/chat', methods=['GET', 'POST'])
def chat():
    if 'user_id' not in session:
        flash('Вы должны войти!')
        return redirect(url_for('login'))  # 🛠️ ИСПРАВЛЕНО: Перенаправление на 'login', а не на 'profile'

    if request.method == 'POST':
        message = request.form.get('message')
        if message:
            add_message(session['user_id'], message)
            return redirect(url_for('chat'))

    messages = get_all_messages()

    # 🛠️ ИСПРАВЛЕНО: Получаем данные текущего пользователя для шаблона
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            '''SELECT fname, lname FROM users WHERE id = ?''', (session['user_id'],))  # 🛠️ ИСПРАВЛЕНО: Синтаксис SQL и запятая после lname
        user = cursor.fetchone()

    return render_template('chat.html',
                           fname=user['fname'],
                           lname=user['lname'],
                           messages=messages)

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('profile'))
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        fname = request.form.get('fname')
        lname = request.form.get('lname')
        age = request.form.get('age')
        avatar = request.form.get('avatar', '')

        if not all([username, password, fname, lname, age]):
            flash('Все поля обязательны!')
            return render_template('register.html')

        try:
            age = int(age)
            if age < 0 or age > 150:
                flash('Возраст должен быть от 0 до 150 лет!')
                return render_template('register.html')
        except ValueError:
            flash('Возраст должен быть числом!')
            return render_template('register.html')

        password_hash = generate_password_hash(password)

        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO users (username, password_hash, fname, lname, age, avatar) 
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (username, password_hash, fname, lname, age, avatar))
                conn.commit()
            flash('Регистрация успешна! Теперь войдите.')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Пользователь с таким именем уже существует!')
            return render_template('register.html')

    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password')

        if not username or not password:
            flash('Введите имя и пароль!')
            return render_template('login.html')

        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT id, username, password_hash, fname, lname FROM users WHERE username = ?', (username,))
            user = cursor.fetchone()

        if user and check_password_hash(user['password_hash'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['fname'] = user['fname']  # 🛠️ ИСПРАВЛЕНО: Теперь мы извлекаем fname и lname при логине
            session['lname'] = user['lname']
            flash(f'Добро пожаловать, {user["fname"]} {user["lname"]}!')
            return redirect(url_for('profile'))
        else:
            flash('Неверное имя или пароль!')

    return render_template('login.html')

@app.route('/profile')
def profile():
    if 'user_id' not in session:
        flash('Вы должны войти, чтобы просмотреть профиль!')
        return redirect(url_for('login'))

    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT fname, lname, age, username, avatar 
            FROM users 
            WHERE id = ?
        ''', (session['user_id'],))
        user = cursor.fetchone()

    if not user:
        flash('Профиль не найден!')
        return redirect(url_for('logout'))

    return render_template('profile.html',
                           fname=user['fname'],
                           lname=user['lname'],
                           age=user['age'],
                           username=user['username'],
                           avatar=user['avatar'])

@app.route('/logout')
def logout():
    session.clear()
    flash('Вы вышли из системы.')
    return redirect(url_for('login'))

if __name__ == '__main__':
    app.run(debug=True)