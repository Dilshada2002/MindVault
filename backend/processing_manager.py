import speech_recognition as sr
import os
from pydub import AudioSegment
import io  # Import the 'in-memory' I/O module

def transcribe_audio(audio_file_storage):
    """
    Robust Speech-to-Text using in-memory conversion.
    This avoids disk I/O issues and handles file conversion.
    """
    r = sr.Recognizer()
    
    try:
        # 1. Load the uploaded audio file (webm, ogg, etc.) directly into pydub
        audio = AudioSegment.from_file(audio_file_storage)
        
        # 2. Create an in-memory byte buffer
        wav_buffer = io.BytesIO()
        
        # 3. Export the audio as WAV into the in-memory buffer
        audio.export(wav_buffer, format="wav")
        
        # 4. Rewind the buffer to the beginning
        wav_buffer.seek(0)
        
        # 5. Process the in-memory WAV data
        with sr.AudioFile(wav_buffer) as source:
            audio_data = r.record(source)
        
        # 6. Recognize speech
        text = r.recognize_google(audio_data)
        
        if not text:
            print("Google Speech Recognition could not understand audio")
            return "[No speech detected]"
            
        return text

    except sr.UnknownValueError:
        print("Google Speech Recognition could not understand audio")
        return "[No speech detected]"
    except sr.RequestError as e:
        print(f"Could not request results from Google service; {e}")
        return "[Speech service network error]"
    except Exception as e:
         print(f"Error during in-memory transcription: {e}")
         return "[Transcription Error: Failed to convert audio. Check logs.]"

def process_text_for_ai(note_id, text):
    """Future function for S-BERT, LangChain, and ChromaDB integration."""
    print(f"Text processed for AI: {note_id}") 
    return "temp_vector_id"