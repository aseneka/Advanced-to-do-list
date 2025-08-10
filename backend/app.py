import os
import jwt
import psycopg2
from psycopg2 import Error
from datetime import datetime, timedelta
from functools import wraps
from flask import Flask, request, jsonify
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash

# --- App Config ---
app = Flask(__name__)
CORS(app)

# Load environment variables from .env file
from dotenv import load_dotenv
load_dotenv()

# Get credentials from .env file
DB_NAME = os.getenv("DB_NAME", "advanced_todo_db")
DB_USER = os.getenv("DB_USER", "advanced_todo_user")
DB_PASSWORD = os.getenv("DB_PASSWORD", "Kagunza")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")
SECRET_KEY = os.getenv("SECRET_KEY", "a-very-secret-key-that-is-not-very-secret")


# --- Database Connection Function ---
def get_db_connection():
    conn = None
    try:
        conn = psycopg2.connect(
            database=DB_NAME,
            user=DB_USER,
            password=DB_PASSWORD,
            host=DB_HOST,
            port=DB_PORT
        )
    except Error as e:
        print(f"Error connecting to PostgreSQL: {e}")
    return conn


# --- JWT Decorator ---
def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_token = None
        if 'x-access-token' in request.headers:
            auth_token = request.headers['x-access-token']
        if not auth_token:
            return jsonify({'message': 'Token is missing!'}), 401

        conn = get_db_connection()
        if not conn:
            return jsonify({'message': 'Database connection error.'}), 500
        
        try:
            cur = conn.cursor()
            data = jwt.decode(auth_token, SECRET_KEY, algorithms=['HS256'])
            # Fetch user from database based on user_id from token
            cur.execute("SELECT id, username FROM users WHERE id = %s", (data['user_id'],))
            user_record = cur.fetchone()
            if not user_record:
                return jsonify({'message': 'User not found!'}), 404
            
            # Create a simple user object
            current_user = {'id': user_record[0], 'username': user_record[1]}
        except:
            return jsonify({'message': 'Token is invalid!'}), 401
        finally:
            if conn:
                cur.close()
                conn.close()

        return f(current_user, *args, **kwargs)

    return decorated


# --- User Registration Route ---
@app.route('/register', methods=['POST'])
def register():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')

    if not username or not password:
        return jsonify({'message': 'Username and password are required'}), 400

    conn = get_db_connection()
    if not conn:
        return jsonify({'message': 'Database connection error.'}), 500

    try:
        cur = conn.cursor()
        # Check if username already exists
        cur.execute("SELECT id FROM users WHERE username = %s", (username,))
        if cur.fetchone():
            return jsonify({'message': 'Username already exists!'}), 409

        # Hash password and insert new user
        hashed_password = generate_password_hash(password)
        cur.execute(
            "INSERT INTO users (username, password_hash) VALUES (%s, %s)",
            (username, hashed_password)
        )
        conn.commit()
        return jsonify({'message': 'User registered successfully!'}), 201
    except Error as e:
        conn.rollback()
        print(f"Error during registration: {e}")
        return jsonify({'message': 'An error occurred during registration.'}), 500
    finally:
        if conn:
            cur.close()
            conn.close()


# --- User Login Route ---
@app.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')

    conn = get_db_connection()
    if not conn:
        return jsonify({'message': 'Database connection error.'}), 500
    
    try:
        cur = conn.cursor()
        cur.execute("SELECT id, password_hash FROM users WHERE username = %s", (username,))
        user_record = cur.fetchone()

        if not user_record or not check_password_hash(user_record[1], password):
            return jsonify({'message': 'Invalid username or password!'}), 401
        
        token = jwt.encode({
            'user_id': user_record[0],
            'exp': datetime.utcnow() + timedelta(hours=24)
        }, SECRET_KEY)

        return jsonify({'token': token}), 200
    except Error as e:
        print(f"Error during login: {e}")
        return jsonify({'message': 'An error occurred during login.'}), 500
    finally:
        if conn:
            cur.close()
            conn.close()


# --- Task Management Routes ---
@app.route('/tasks', methods=['POST'])
@token_required
def create_task(current_user):
    data = request.get_json()
    title = data.get('title')
    description = data.get('description')
    due_date = data.get('due_date')
    priority = data.get('priority', 'medium')
    
    conn = get_db_connection()
    if not conn:
        return jsonify({'message': 'Database connection error.'}), 500
    
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO tasks (title, description, due_date, priority, user_id) VALUES (%s, %s, %s, %s, %s)",
            (title, description, due_date, priority, current_user['id'])
        )
        conn.commit()
        return jsonify({'message': 'Task created successfully!'}), 201
    except Error as e:
        conn.rollback()
        print(f"Error creating task: {e}")
        return jsonify({'message': 'An error occurred.'}), 500
    finally:
        if conn:
            cur.close()
            conn.close()


@app.route('/tasks', methods=['GET'])
@token_required
def get_tasks(current_user):
    conn = get_db_connection()
    if not conn:
        return jsonify({'message': 'Database connection error.'}), 500
    
    try:
        cur = conn.cursor()
        cur.execute("SELECT id, title, description, is_completed, due_date, priority, created_at, user_id FROM tasks WHERE user_id = %s", (current_user['id'],))
        tasks = [
            {
                'id': row[0],
                'title': row[1],
                'description': row[2],
                'is_completed': row[3],
                'due_date': row[4].isoformat() if row[4] else None,
                'priority': row[5],
                'created_at': row[6].isoformat(),
                'user_id': row[7]
            } for row in cur.fetchall()
        ]
        return jsonify(tasks)
    except Error as e:
        print(f"Error fetching tasks: {e}")
        return jsonify({'message': 'An error occurred.'}), 500
    finally:
        if conn:
            cur.close()
            conn.close()


@app.route('/tasks/<int:task_id>', methods=['GET'])
@token_required
def get_task(current_user, task_id):
    conn = get_db_connection()
    if not conn:
        return jsonify({'message': 'Database connection error.'}), 500
    
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT id, title, description, is_completed, due_date, priority, created_at, user_id FROM tasks WHERE id = %s AND user_id = %s",
            (task_id, current_user['id'])
        )
        row = cur.fetchone()

        if not row:
            return jsonify({'message': 'Task not found!'}), 404

        task = {
            'id': row[0],
            'title': row[1],
            'description': row[2],
            'is_completed': row[3],
            'due_date': row[4].isoformat() if row[4] else None,
            'priority': row[5],
            'created_at': row[6].isoformat(),
            'user_id': row[7]
        }
        return jsonify(task)
    except Error as e:
        print(f"Error fetching task: {e}")
        return jsonify({'message': 'An error occurred.'}), 500
    finally:
        if conn:
            cur.close()
            conn.close()


@app.route('/tasks/<int:task_id>', methods=['PUT'])
@token_required
def update_task(current_user, task_id):
    data = request.get_json()
    conn = get_db_connection()
    if not conn:
        return jsonify({'message': 'Database connection error.'}), 500
    
    try:
        cur = conn.cursor()
        cur.execute("SELECT id FROM tasks WHERE id = %s AND user_id = %s", (task_id, current_user['id']))
        if not cur.fetchone():
            return jsonify({'message': 'Task not found!'}), 404

        update_fields = []
        update_values = []
        
        # Build the update query dynamically
        if 'title' in data:
            update_fields.append("title = %s")
            update_values.append(data['title'])
        if 'description' in data:
            update_fields.append("description = %s")
            update_values.append(data['description'])
        if 'is_completed' in data:
            update_fields.append("is_completed = %s")
            update_values.append(data['is_completed'])
        if 'due_date' in data:
            update_fields.append("due_date = %s")
            update_values.append(data['due_date'])
        if 'priority' in data:
            update_fields.append("priority = %s")
            update_values.append(data['priority'])
        
        if not update_fields:
            return jsonify({'message': 'No fields to update.'}), 400

        update_query = f"UPDATE tasks SET {', '.join(update_fields)} WHERE id = %s AND user_id = %s"
        update_values.append(task_id)
        update_values.append(current_user['id'])

        cur.execute(update_query, tuple(update_values))
        conn.commit()

        return jsonify({'message': 'Task updated successfully!'}), 200
    except Error as e:
        conn.rollback()
        print(f"Error updating task: {e}")
        return jsonify({'message': 'An error occurred.'}), 500
    finally:
        if conn:
            cur.close()
            conn.close()


@app.route('/tasks/<int:task_id>', methods=['DELETE'])
@token_required
def delete_task(current_user, task_id):
    conn = get_db_connection()
    if not conn:
        return jsonify({'message': 'Database connection error.'}), 500
    
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM tasks WHERE id = %s AND user_id = %s RETURNING id", (task_id, current_user['id']))
        if not cur.fetchone():
            return jsonify({'message': 'Task not found!'}), 404
            
        conn.commit()
        return jsonify({'message': 'Task deleted successfully!'}), 200
    except Error as e:
        conn.rollback()
        print(f"Error deleting task: {e}")
        return jsonify({'message': 'An error occurred.'}), 500
    finally:
        if conn:
            cur.close()
            conn.close()

if __name__ == '__main__':
    app.run(debug=True)