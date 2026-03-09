import whisper
import librosa
import librosa.display
import matplotlib.pyplot as plt
import numpy as np
import os
from fastapi import FastAPI, UploadFile, File
from fastapi.responses import FileResponse

# --- FFmpeg Path Configuration ---
# Ensure this points to your specific WinGet/Links folder
ffmpeg_dir = r"C:\Users\DELL'\AppData\Local\Microsoft\WinGet\Links"
os.environ["PATH"] += os.pathsep + ffmpeg_dir

app = FastAPI()

# Load the AI model (using 'base' for a good balance of speed/accuracy)
print("Loading AI Model... please wait.")
model = whisper.load_model("base")

@app.post("/analyze")
async def analyze_speech(file: UploadFile = File(...)):
    file_path = f"temp_{file.filename}"
    waveform_path = f"waveform_{file.filename}.png"
    
    try:
        # Save the incoming file
        contents = await file.read()
        with open(file_path, "wb") as f:
            f.write(contents)

        # 1. Transcription & WPM
        result = model.transcribe(file_path)
        text = result.get('text', "")
        words = text.split()
        
        # 2. Audio Processing with Librosa
        y, sr = librosa.load(file_path)
        duration_sec = librosa.get_duration(y=y, sr=sr)
        duration_min = duration_sec / 60
        wpm = len(words) / duration_min if duration_min > 0 else 0

        # 3. Tone & Confidence Analysis (Pitch Tracking)
        pitches, magnitudes = librosa.piptrack(y=y, sr=sr)
        valid_pitches = pitches[pitches > 0]
        pitch_std = np.std(valid_pitches) if len(valid_pitches) > 0 else 0
        
        if pitch_std > 50:
            tone = "Confident & Expressive"
        elif pitch_std < 15:
            tone = "Monotone / Nervous"
        else:
            tone = "Steady / Neutral"

        # 4. Visual Waveform Generation
        plt.figure(figsize=(10, 4))
        plt.axis('off') 
        librosa.display.waveshow(y, sr=sr, color='#6200EE') 
        plt.savefig(waveform_path, transparent=True, bbox_inches='tight', pad_inches=0)
        plt.close()

        # 5. Accent Comparison (MFCC & Spectral Contrast)
        # Feature Extraction: The "Voice Fingerprint"
        mfccs = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13)
        
        # Clarity Score logic: High spectral contrast usually means clear, distinct speech
        spectral_contrast = librosa.feature.spectral_contrast(y=y, sr=sr)
        clarity_value = np.mean(spectral_contrast)
        
        # Simulated Accent Score (70-98.5 range based on clarity)
        accent_score = min(98.5, 70 + (clarity_value * 1.5))

        # 6. Filler Word Detection (Manual Check)
        fillers = ["um", "uh", "ah", "like", "basically", "actually"]
        filler_count = sum(1 for word in words if word.lower().strip(",.") in fillers)

        return {
            "status": "success",
            "transcription": text.strip(),
            "wpm": round(wpm, 1),
            "tone_analysis": tone,
            "accent_score": round(accent_score, 1),
            "filler_count": filler_count,
            "waveform_url": f"http://localhost:8000/get-waveform/{waveform_path}",
            "confidence_score": max(0, 100 - (filler_count * 5))
        }

    except Exception as e:
        print(f"Error: {e}")
        return {"status": "error", "message": str(e)}

    finally:
        # Cleanup: Delete the temp audio file (keep the image for the URL to work)
        if os.path.exists(file_path):
            os.remove(file_path)

@app.get("/get-waveform/{filename}")
async def get_waveform(filename: str):
    # Ensure the file exists before sending
    if os.path.exists(filename):
        return FileResponse(filename)
    return {"status": "error", "message": "File not found"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)