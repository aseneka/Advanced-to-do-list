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
    tags = data.get('tags', []) #New: get tags from request data

    if not title:
        return jsonify({'message': 'Title is required.'}), 400

    conn = get_db_connection()
    if not conn:
        return jsonify({'message': 'Database connection error.'}), 500
    
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO tasks (title, description, due_date, priority, user_id) VALUES (%s, %s, %s, %s, %s) RETURNING id",
            (title, description, due_date, priority, current_user['id'])
        )
        task_id = cur.fetchone()[0]

        # handle tags
        for tag_name in tags:
            cur.execute("SELECT id FROM tags WHERE name = %s", (tag_name,))
            tag = cur.fetchone()
            tag_id = None

            if tag:
                tag_id = tag[0]
            else:
                cur.execute("INSERT INTO tags (name) VALUES (%s) RETURNING id", (tag_name,))
                tag_id = cur.fetchone()[0]
            if tag_id:
                cur.execute("INSERT INTO task_tags (task_id, tag_id) VALUES (%s, %s) ON CONFLICT DO NOTHING", (task_id, tag_id))

        conn.commit()
        cur.close()
        conn.close()

        return jsonify({'message': 'Task created successfully!'}), 201
    except Exception as e:
        conn.rollback()
        conn.close()
        return jsonify({'message': str(e)}), 500


@app.route('/tasks', methods=['GET'])
@token_required
def get_tasks(current_user):
    user_id = current_user['id']
    conn = get_db_connection()
    if not conn:
        return jsonify({'message': 'Database connection error.'}), 500

    cur = conn.cursor()

    # Get query parameters for filtering
    priority_filter = request.args.get('priority')
    sort_by = request.args.get('sort_by', 'created_at') #default sorting by creation date
    sort_order = request.args.get('sort_order', 'desc') #default sorting order is descending

    # Updated query to fetch tags for each task
    query = """
        SELECT t.id, t.title, t.description, t.priority, t.is_completed, t.created_at, t.due_date,
               ARRAY_AGG(tag_name) as tags,
               ARRAY_AGG(tag_id) as tag_ids
        FROM tasks t
        LEFT JOIN (
            SELECT tt.task_id, tt.tag_id, ta.name as tag_name
            FROM task_tags tt
            JOIN tags ta ON tt.tag_id = ta.id
        ) tags_info ON tags_info.task_id = t.id
        WHERE t.user_id = %s
    """
    params = [user_id]
    # Add filtering by priority if provided
    if priority_filter and priority_filter in ['low', 'medium', 'high']:
        query += " AND priority = %s"
        params.append(priority_filter)

    query += " GROUP BY t.id"

    # Add sorting if provided
    if sort_by in ['title', 'priority', 'created_at', 'due_date']:
        order = 'ASC' if sort_order.lower() == 'asc' else 'DESC'
        query += f" ORDER BY t.{sort_by} {order}"

    cur.execute(query, tuple(params))
    tasks = cur.fetchall()
    cur.close()
    conn.close()

    # Convert tasks to JSON format
    task_list = []
    for task in tasks:
        task_list.append({
            'id': task[0],
            'title': task[1],
            'description': task[2],
            'priority': task[3],
            'is_completed': task[4],
            'created_at': task[5].isoformat(),
            'due_date': task[6].isoformat() if task[6] else None,
            'tags': task[7] if task[7] != [None] else []
        })

    return jsonify(task_list), 200

@app.route('/tasks/<int:task_id>', methods=['GET'])
@token_required
def get_task(current_user, task_id):
    #user_id = current_user['id']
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

# --- Helper function to get the user profile ---
def get_user_profile(user_id):
    conn = get_db_connection()
    if not conn:
        return None

    cur = conn.cursor()
    cur.execute(
        "SELECT full_name, avatar_url FROM profiles WHERE user_id = %s", 
        (user_id,)
    )
    profile = cur.fetchone()
    cur.close()
    conn.close()

    return profile

# --- New Routes for User Profile ---
@app.route('/profile', methods=['GET', 'PUT'])
@token_required
def profile(current_user):
    user_id = current_user['id']

    if request.method == 'GET':
        profile_data = get_user_profile(user_id)
        if profile_data:
            return jsonify({
                'full_name': profile_data[0],
                'avatar_url': profile_data[1]
            }), 200
        else:
            # if no profile exists, create a default one
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("INSERT INTO profiles (user_id) VALUES (%s) RETURNING full_name, avatar_url",  (user_id,))
            conn.commit()
            new_profile = cur.fetchone()
            cur.close()
            conn.close()
            return jsonify({'full_name': new_profile[0], 'avatar_url': new_profile[1]}), 200
        
    elif request.method == 'PUT':
        data = request.get_json()
        full_name = data.get('full_name')
        avatar_url = data.get('avatar_url')
        
        if not full_name and not avatar_url:
            return jsonify({'message': 'No fields to update.'}), 400

        updates = []
        params = []
        if full_name:
            updates.append("full_name = %s")
            params.append(full_name)
        if avatar_url:
            updates.append("avatar_url = %s")
            params.append(avatar_url)

       # update_query = f"UPDATE profiles SET {', '.join(updates)} WHERE user_id = %s"
        params.append(user_id)

        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute(
            f"UPDATE profiles SET {', '.join(updates)} WHERE user_id = %s",
            tuple(params)
        )
        conn.commit()
        cur.close()
        conn.close()

        return jsonify({'message': 'Profile updated successfully!'}), 200


# --- New Route for Getting and Creating Tags ---
@app.route('/tags', methods=['GET', 'POST'])
@token_required
def tags(current_user):
    conn = get_db_connection()
    if not conn:
        return jsonify({'message': 'Database connection error.'}), 500

    cur = conn.cursor()

    if request.method == 'GET':
        cur.execute("SELECT id, name FROM tags")
        tags_list = [{'id': tag[0], 'name': tag[1]} for tag in cur.fetchall()]
        cur.close()
        conn.close()
        return jsonify(tags_list), 200
    
    elif request.method == 'POST':
        data = request.get_json()
        name = data.get('name')
        if not name:
            return jsonify({'message': 'Tag name is required.'}), 400
        
        try:
            cur.execute("INSERT INTO tags (name) VALUES (%s) RETURNING id", (name,))
            new_tag = cur.fetchone()
            conn.commit()
            cur.close()
            conn.close()
            return jsonify({'id': new_tag[0], 'name': new_tag[1]}), 201
        except psycopg2.IntegrityError:
            cur.close()
            conn.close()
            return jsonify({'message': f'Tag "{name}" already exists.'}), 409
if __name__ == '__main__':
    app.run(debug=True)