import os
import speech_recognition as sr
from gtts import gTTS
import tempfile
import logging

logger = logging.getLogger(__name__)

def text_to_speech(text, output_path):
    """
    Convert text to speech using Google Text-to-Speech
    
    Args:
        text (str): The text to convert to speech
        output_path (str): Path to save the audio file
    
    Returns:
        str: Path to the saved audio file
    """
    try:
        tts = gTTS(text=text, lang='en', slow=False)
        tts.save(output_path)
        return output_path
    except Exception as e:
        logger.error(f"Error in text_to_speech: {str(e)}")
        raise Exception(f"Failed to convert text to speech: {str(e)}")

def speech_to_text(audio_path):
    """
    Convert speech to text using SpeechRecognition
    
    Args:
        audio_path (str): Path to the audio file
    
    Returns:
        str: Transcribed text
    """
    recognizer = sr.Recognizer()
    
    try:
        # Convert webm to wav if needed
        if audio_path.endswith('.webm'):
            with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as temp_wav:
                temp_wav_path = temp_wav.name
            
            # Using ffmpeg to convert (assuming it's installed)
            os.system(f"ffmpeg -i {audio_path} {temp_wav_path}")
            audio_path = temp_wav_path
        
        with sr.AudioFile(audio_path) as source:
            audio_data = recognizer.record(source)
            text = recognizer.recognize_google(audio_data)
            
            # Clean up temporary file if created
            if 'temp_wav_path' in locals():
                try:
                    os.remove(temp_wav_path)
                except:
                    pass
                
            return text
    except sr.UnknownValueError:
        logger.warning("Google Speech Recognition could not understand audio")
        return "I couldn't understand what you said. Please try again."
    except sr.RequestError as e:
        logger.error(f"Could not request results from Google Speech Recognition service: {str(e)}")
        return "Sorry, the speech recognition service is unavailable."
    except Exception as e:
        logger.error(f"Error in speech_to_text: {str(e)}")
        raise Exception(f"Failed to transcribe speech: {str(e)}")
