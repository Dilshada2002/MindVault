from datetime import datetime, timedelta
import os
import jwt
from functools import wraps

from flask import Flask, request, jsonify, g
from werkzeug.security import generate_password_hash, check_password_hash
from flask_cors import CORS

# Import DB functions
from db_manager import (
    save_note,
    get_all_notes,
    delete_note,
    update_note,
    create_user,
    get_user_by_email,
    update_user,
)

from processing_manager import transcribe_audio


app = Flask(__name__)
CORS(app)

# Config
SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret-change-me')
JWT_EXP_HOURS = int(os.getenv('JWT_EXP_HOURS', '24'))


def _unauthorized(msg='Unauthorized'):
    return jsonify({'error': msg}), 401


def require_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth = request.headers.get('Authorization', None)
        if not auth:
            return _unauthorized('Missing Authorization header')
        parts = auth.split()
        if parts[0].lower() != 'bearer' or len(parts) != 2:
            return _unauthorized('Invalid Authorization header')
        token = parts[1]
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=['HS256'])
        except jwt.ExpiredSignatureError:
            return _unauthorized('Token expired')
        except Exception as e:
            print(f'JWT decode error: {e}')
            return _unauthorized('Invalid token')
        # Attach user info to g
        g.current_user = {'_id': payload.get('sub'), 'email': payload.get('email')}
        return f(*args, **kwargs)
    return decorated


def _generate_token(user_id: str, email: str):
    exp = datetime.utcnow() + timedelta(hours=JWT_EXP_HOURS)
    payload = {"sub": user_id, "email": email, "exp": exp}
    token = jwt.encode(payload, SECRET_KEY, algorithm='HS256')
    if isinstance(token, bytes):
        token = token.decode('utf-8')
    return token


@app.route('/api/register', methods=['POST'])
def register():
    data = request.get_json() or {}
    email = (data.get('email') or '').strip().lower()
    password = data.get('password') or ''
    if not email or not password:
        return jsonify({"error": "Email and password are required"}), 400

    existing = get_user_by_email(email)
    if existing:
        return jsonify({"error": "User already exists"}), 409

    pw_hash = generate_password_hash(password)
    user_id = create_user(email, pw_hash)
    if user_id:
        token = _generate_token(user_id, email)
        return jsonify({"message": "User created", "user": {"_id": user_id, "email": email}, "token": token}), 201
    else:
        return jsonify({"error": "Failed to create user"}), 500


@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json() or {}
    email = (data.get('email') or '').strip().lower()
    password = data.get('password') or ''
    if not email or not password:
        return jsonify({"error": "Email and password are required"}), 400

    user = get_user_by_email(email)
    if not user:
        return jsonify({"error": "Invalid credentials"}), 401

    stored_hash = user.get('password_hash')
    if not stored_hash or not check_password_hash(stored_hash, password):
        return jsonify({"error": "Invalid credentials"}), 401

    user_id = user.get('_id')
    user.pop('password_hash', None)
    token = _generate_token(user_id, email)
    return jsonify({"message": "Login successful", "user": user, "token": token}), 200


@app.route('/api/user', methods=['PUT'])
@require_auth
def update_profile():
    data = request.get_json() or {}
    display_name = data.get('display_name')
    avatar_url = data.get('avatar_url')
    owner_id = g.current_user.get('_id')
    fields = {}
    if display_name is not None:
        fields['display_name'] = display_name
    if avatar_url is not None:
        fields['avatar_url'] = avatar_url
    if not fields:
        return jsonify({"error": "No fields to update"}), 400
    updated = update_user(owner_id, fields)
    if updated:
        return jsonify({"message": "User updated", "user": updated}), 200
    else:
        return jsonify({"error": "Update failed"}), 500


@app.route('/api/notes', methods=['POST'])
@require_auth
def add_note():
    data = request.get_json() or {}
    note_text = data.get('text', '').strip()
    if not note_text:
        return jsonify({"error": "Note text is required"}), 400

    owner_id = g.current_user.get('_id')
    note_id = save_note(note_text, owner_id=owner_id)
    if note_id:
        new_note = {"_id": note_id, "text": note_text, "timestamp": datetime.now(), "owner_id": owner_id}
        return jsonify(new_note), 201
    else:
        return jsonify({"error": "Failed to save note"}), 500


@app.route('/api/notes', methods=['GET'])
@require_auth
def retrieve_notes():
    owner_id = g.current_user.get('_id')
    notes = get_all_notes(owner_id=owner_id)
    return jsonify(notes), 200


@app.route('/api/notes/<string:note_id>', methods=['DELETE'])
@require_auth
def remove_note(note_id):
    owner_id = g.current_user.get('_id')
    if delete_note(note_id, owner_id=owner_id):
        return jsonify({"message": "Note deleted successfully"}), 200
    else:
        return jsonify({"error": "Note not found or delete failed"}), 404


@app.route('/api/notes/<string:note_id>', methods=['PUT'])
@require_auth
def edit_note(note_id):
    data = request.get_json() or {}
    new_text = (data.get('text') or '').strip()
    if not new_text:
        return jsonify({"error": "Note text is required"}), 400

    owner_id = g.current_user.get('_id')
    if update_note(note_id, new_text, owner_id=owner_id):
        return jsonify({"message": "Note updated successfully"}), 200
    else:
        return jsonify({"error": "Note not found or update failed"}), 404


@app.route('/api/transcribe', methods=['POST'])
def transcribe_speech_api():
    if 'audio' not in request.files:
        return jsonify({"error": "No audio file provided"}), 400

    audio_file = request.files['audio']
    try:
        transcribed_text = transcribe_audio(audio_file)
        return jsonify({"text": transcribed_text}), 200
    except Exception as e:
        print(f"Error in /api/transcribe: {e}")
        return jsonify({"error": "Transcription failed"}), 500


if __name__ == '__main__':
    app.run(debug=True, port=5000)
from datetime import datetime, timedelta
import os
import jwt
from functools import wraps

from flask import Flask, request, jsonify, g
from werkzeug.security import generate_password_hash, check_password_hash
from flask_cors import CORS

# Import all our DB functions
from db_manager import (
    save_note,
    get_all_notes,
    delete_note,
    update_note,
    create_user,
    get_user_by_email,
)

from processing_manager import transcribe_audio


app = Flask(__name__)
CORS(app)

# JWT secret (set SECRET_KEY in your environment for production)
SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret-change-me')
JWT_EXP_HOURS = int(os.getenv('JWT_EXP_HOURS', '24'))


def _unauthorized(msg='Unauthorized'):
    return jsonify({'error': msg}), 401


def require_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth = request.headers.get('Authorization', None)
        if not auth:
            return _unauthorized('Missing Authorization header')
        parts = auth.split()
        if parts[0].lower() != 'bearer' or len(parts) != 2:
            return _unauthorized('Invalid Authorization header')
        token = parts[1]
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=['HS256'])
        except jwt.ExpiredSignatureError:
            return _unauthorized('Token expired')
        except Exception as e:
            print(f'JWT decode error: {e}')
            return _unauthorized('Invalid token')
        # Attach user info to g
        g.current_user = {'_id': payload.get('sub'), 'email': payload.get('email')}
        return f(*args, **kwargs)
    return decorated


def _generate_token(user_id: str, email: str):
    exp = datetime.utcnow() + timedelta(hours=JWT_EXP_HOURS)
    payload = {"sub": user_id, "email": email, "exp": exp}
    token = jwt.encode(payload, SECRET_KEY, algorithm='HS256')
    # PyJWT returns str in v2+, ensure string
    if isinstance(token, bytes):
        token = token.decode('utf-8')
    return token


@app.route('/api/register', methods=['POST'])
def register():
    data = request.get_json() or {}
    email = (data.get('email') or '').strip().lower()
    password = data.get('password') or ''
    if not email or not password:
        return jsonify({"error": "Email and password are required"}), 400

    existing = get_user_by_email(email)
    if existing:
        return jsonify({"error": "User already exists"}), 409

    pw_hash = generate_password_hash(password)
    user_id = create_user(email, pw_hash)
    if user_id:
        token = _generate_token(user_id, email)
        return jsonify({"message": "User created", "user": {"_id": user_id, "email": email}, "token": token}), 201
    else:
        return jsonify({"error": "Failed to create user"}), 500


@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json() or {}
    email = (data.get('email') or '').strip().lower()
    password = data.get('password') or ''
    if not email or not password:
        return jsonify({"error": "Email and password are required"}), 400

    user = get_user_by_email(email)
    if not user:
        return jsonify({"error": "Invalid credentials"}), 401

    stored_hash = user.get('password_hash')
    if not stored_hash or not check_password_hash(stored_hash, password):
        return jsonify({"error": "Invalid credentials"}), 401

    user_id = user.get('_id')
    user.pop('password_hash', None)
    token = _generate_token(user_id, email)
    return jsonify({"message": "Login successful", "user": user, "token": token}), 200


@app.route('/api/notes', methods=['POST'])
@require_auth
def add_note():
    data = request.get_json() or {}
    note_text = data.get('text', '').strip()
    if not note_text:
        return jsonify({"error": "Note text is required"}), 400

    owner_id = g.current_user.get('_id')
    note_id = save_note(note_text, owner_id=owner_id)
    if note_id:
        new_note = {"_id": note_id, "text": note_text, "timestamp": datetime.now(), "owner_id": owner_id}
        return jsonify(new_note), 201
    else:
        return jsonify({"error": "Failed to save note"}), 500


@app.route('/api/notes', methods=['GET'])
@require_auth
def retrieve_notes():
    owner_id = g.current_user.get('_id')
    notes = get_all_notes(owner_id=owner_id)
    return jsonify(notes), 200


@app.route('/api/notes/<string:note_id>', methods=['DELETE'])
@require_auth
def remove_note(note_id):
    owner_id = g.current_user.get('_id')
    if delete_note(note_id, owner_id=owner_id):
        return jsonify({"message": "Note deleted successfully"}), 200
    else:
        return jsonify({"error": "Note not found or delete failed"}), 404


@app.route('/api/notes/<string:note_id>', methods=['PUT'])
@require_auth
def edit_note(note_id):
    data = request.get_json() or {}
    new_text = (data.get('text') or '').strip()
    if not new_text:
        return jsonify({"error": "Note text is required"}), 400

    owner_id = g.current_user.get('_id')
    if update_note(note_id, new_text, owner_id=owner_id):
        return jsonify({"message": "Note updated successfully"}), 200
    else:
        return jsonify({"error": "Note not found or update failed"}), 404


@app.route('/api/transcribe', methods=['POST'])
def transcribe_speech_api():
    if 'audio' not in request.files:
        return jsonify({"error": "No audio file provided"}), 400

    audio_file = request.files['audio']
    try:
        transcribed_text = transcribe_audio(audio_file)
        return jsonify({"text": transcribed_text}), 200
    except Exception as e:
        print(f"Error in /api/transcribe: {e}")
        return jsonify({"error": "Transcription failed"}), 500


if __name__ == '__main__':
    app.run(debug=True, port=5000)
from datetime import datetime

from flask import Flask, request, jsonify
from werkzeug.security import generate_password_hash, check_password_hash

from flask_cors import CORS

# Import all our DB functions

from db_manager import (
    save_note,
    get_all_notes,
    delete_note,
    update_note,
    create_user,
    get_user_by_email,
)

from processing_manager import transcribe_audio



app = Flask(__name__)

CORS(app) 



# --- POST: Add Note ---

@app.route('/api/notes', methods=['POST'])

def add_note():

    data = request.get_json()

    note_text = data.get('text', '').strip()

    if not note_text:

        return jsonify({"error": "Note text is required"}), 400

    

    note_id = save_note(note_text)

    if note_id:

        # Return the full new note object, including its ID

        new_note = {"_id": note_id, "text": note_text, "timestamp": datetime.now()}

        return jsonify(new_note), 201

    else:

        return jsonify({"error": "Failed to save note"}), 500



# --- GET: Retrieve Notes ---

@app.route('/api/notes', methods=['GET'])

def retrieve_notes():

    notes = get_all_notes()

    return jsonify(notes), 200



# --- NEW: DELETE Note ---

@app.route('/api/notes/<string:note_id>', methods=['DELETE'])

def remove_note(note_id):

    if delete_note(note_id):

        return jsonify({"message": "Note deleted successfully"}), 200

    else:

        return jsonify({"error": "Note not found or delete failed"}), 404



# --- NEW: UPDATE (Edit) Note ---

@app.route('/api/notes/<string:note_id>', methods=['PUT'])

def edit_note(note_id):

    data = request.get_json()

    new_text = data.get('text', '').strip()

    if not new_text:

        return jsonify({"error": "Note text is required"}), 400

    

    if update_note(note_id, new_text):

        return jsonify({"message": "Note updated successfully"}), 200

    else:

        return jsonify({"error": "Note not found or update failed"}), 404



# --- POST: Transcribe Audio ---

@app.route('/api/transcribe', methods=['POST'])

def transcribe_speech_api():

    if 'audio' not in request.files:

        return jsonify({"error": "No audio file provided"}), 400

    

    audio_file = request.files['audio']

    try:

        transcribed_text = transcribe_audio(audio_file)

        return jsonify({"text": transcribed_text}), 200

    except Exception as e:

        print(f"Error in /api/transcribe: {e}")

        return jsonify({"error": "Transcription failed"}), 500



@app.route('/api/register', methods=['POST'])
def register():
    data = request.get_json() or {}
    email = (data.get('email') or '').strip().lower()
    password = data.get('password') or ''
    if not email or not password:
        return jsonify({"error": "Email and password are required"}), 400

    existing = get_user_by_email(email)
    if existing:
        return jsonify({"error": "User already exists"}), 409

    pw_hash = generate_password_hash(password)
    user_id = create_user(email, pw_hash)
    if user_id:
        return jsonify({"message": "User created", "user": {"_id": user_id, "email": email}}), 201
    else:
        return jsonify({"error": "Failed to create user"}), 500


@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json() or {}
    email = (data.get('email') or '').strip().lower()
    password = data.get('password') or ''
    if not email or not password:
        return jsonify({"error": "Email and password are required"}), 400

    user = get_user_by_email(email)
    if not user:
        return jsonify({"error": "Invalid credentials"}), 401

    stored_hash = user.get('password_hash')
    if not stored_hash or not check_password_hash(stored_hash, password):
        return jsonify({"error": "Invalid credentials"}), 401

    user.pop('password_hash', None)
    return jsonify({"message": "Login successful", "user": user}), 200


if __name__ == '__main__':
    app.run(debug=True, port=5000)
