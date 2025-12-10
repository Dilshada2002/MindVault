import os
from dotenv import load_dotenv
from pymongo import MongoClient
from datetime import datetime
import uuid
# Import this to find notes by their ID
from bson.objectid import ObjectId

load_dotenv()
MONGO_URI = os.getenv("MONGO_URI")
DB_NAME = os.getenv("DB_NAME")
COLLECTION_NAME = "notes"

# --- Connection ---
try:
    client = MongoClient(MONGO_URI)
    client.admin.command('ping') 
    db = client[DB_NAME]
    notes_collection = db[COLLECTION_NAME]
    print("✅ MongoDB Atlas connection successful!")
except Exception as e:
    print(f"❌ Error connecting to MongoDB Atlas: {e}")

# Users collection
USERS_COLLECTION = "users"
try:
    users_collection = db[USERS_COLLECTION]
except Exception:
    users_collection = None

# --- CRUD Operations ---
def save_note(note_text: str, vector_id=None, owner_id: str = None):
    note_data = {
        "text": note_text,
        "timestamp": datetime.now(),
        # Use MongoDB's built-in _id
        "vector_id": vector_id,
    }
    if owner_id:
        note_data["owner_id"] = owner_id
    result = notes_collection.insert_one(note_data)
    # Return the string version of the new _id
    return str(result.inserted_id)

def get_all_notes(owner_id: str = None):
    notes = []
    query = {}
    if owner_id:
        query["owner_id"] = owner_id
    for note in notes_collection.find(query).sort("timestamp", -1):
        # Convert the MongoDB _id (which is an object) to a string
        note["_id"] = str(note["_id"])
        notes.append(note)
    return notes

# --- NEW: DELETE FUNCTION ---
def delete_note(note_id: str, owner_id: str = None):
    try:
        query = {"_id": ObjectId(note_id)}
        if owner_id:
            query["owner_id"] = owner_id
        result = notes_collection.delete_one(query)
        return result.deleted_count > 0 # Returns True if successful
    except Exception as e:
        print(f"Error deleting note: {e}")
        return False

# --- NEW: UPDATE FUNCTION ---
def update_note(note_id: str, new_text: str, owner_id: str = None):
    try:
        # Convert string ID to ObjectId
        query = {"_id": ObjectId(note_id)}
        if owner_id:
            query["owner_id"] = owner_id
        result = notes_collection.update_one(
            query,
            {"$set": {"text": new_text, "timestamp": datetime.now()}}
        )
        return result.matched_count > 0 # Returns True if successful
    except Exception as e:
        print(f"Error updating note: {e}")
        return False


# --- User functions ---
def create_user(email: str, password_hash: str):
    """Insert a new user. Returns inserted id string, or None if failed or exists."""
    try:
        if users_collection.find_one({"email": email}):
            return None
        user = {
            "email": email,
            "password_hash": password_hash,
            "created_at": datetime.now()
        }
        res = users_collection.insert_one(user)
        return str(res.inserted_id)
    except Exception as e:
        print(f"Error creating user: {e}")
        return None

def get_user_by_email(email: str):
    try:
        u = users_collection.find_one({"email": email})
        if not u:
            return None
        u["_id"] = str(u["_id"])
        return u
    except Exception as e:
        print(f"Error finding user: {e}")
        return None


def update_user(user_id: str, fields: dict):
    """Update a user document by string id. Returns the updated user dict or None."""
    try:
        query = {"_id": ObjectId(user_id)}
        # Only allow specific fields to be updated
        allowed = {k: v for k, v in fields.items() if k in ("display_name", "avatar_url")}
        if not allowed:
            return None
        users_collection.update_one(query, {"$set": allowed})
        u = users_collection.find_one(query)
        if not u:
            return None
        u["_id"] = str(u["_id"])
        # Do not return password_hash
        u.pop("password_hash", None)
        return u
    except Exception as e:
        print(f"Error updating user: {e}")
        return None