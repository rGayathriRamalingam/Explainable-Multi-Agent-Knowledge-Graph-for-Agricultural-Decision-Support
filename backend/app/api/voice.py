"""
Voice transcription endpoint using OpenAI Whisper
"""
from fastapi import APIRouter, File, UploadFile, Form
from fastapi.responses import JSONResponse
import tempfile
import os

router = APIRouter()

# Lazy load Whisper model
_whisper_model = None

def get_whisper_model():
    global _whisper_model
    if _whisper_model is None:
        try:
            import whisper
            _whisper_model = whisper.load_model("medium")  # or "tiny", "base", "small", "large"
            print("✅ Whisper model loaded")
        except Exception as e:
            print(f"❌ Whisper model loading failed: {e}")
            raise
    return _whisper_model


@router.post("/transcribe")
async def transcribe_audio(
    audio: UploadFile = File(...),
    language: str = Form("en")
):
    """
    Transcribe audio to text using Whisper
    
    Args:
        audio: Audio file (wav, mp3, m4a, etc.)
        language: Target language code (en, ta, hi)
    
    Returns:
        {"text": "transcribed text"}
    """
    try:
        # Save uploaded file temporarily
        with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as temp_audio:
            content = await audio.read()
            temp_audio.write(content)
            temp_audio_path = temp_audio.name
        
        # Load Whisper model
        model = get_whisper_model()
        
        # Map language codes
        whisper_lang = {
            "en": "english",
            "ta": "tamil",
            "hi": "hindi"
        }.get(language, "english")
        
        # Transcribe
        result = model.transcribe(
            temp_audio_path,
            language=whisper_lang if language != "en" else None,
            fp16=False  # CPU compatibility
        )
        
        # Cleanup
        os.unlink(temp_audio_path)
        
        return JSONResponse({
            "text": result["text"].strip(),
            "language": language
        })
        
    except Exception as e:
        # Cleanup on error
        if 'temp_audio_path' in locals():
            try:
                os.unlink(temp_audio_path)
            except:
                pass
        
        return JSONResponse(
            status_code=500,
            content={"error": f"Transcription failed: {str(e)}"}
        )
