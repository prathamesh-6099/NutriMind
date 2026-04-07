import os
import json
from datetime import datetime, timedelta
from typing import List, Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import firebase_admin
from firebase_admin import credentials, firestore
import google.generativeai as genai

# ==========================================
# 1. Initialization and Configuration
# ==========================================

load_dotenv()

# Setup FastAPI
app = FastAPI(title="NutriMind Backend API", description="Phase 2 - Complete API endpoints")

# Configure CORS
allowed_origins = os.getenv("ALLOWED_ORIGINS", "*").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Setup Firebase Admin
service_account_path = os.getenv("FIREBASE_SERVICE_ACCOUNT_PATH", "./service-account.json")
try:
    if not firebase_admin._apps:
        cred = credentials.Certificate(service_account_path)
        firebase_admin.initialize_app(cred)
    db = firestore.client()
except Exception as e:
    print(f"⚠️ Firebase Init Error: {e}")
    db = None

# Setup Gemini
gemini_api_key = os.getenv("GEMINI_API_KEY")
if gemini_api_key:
    genai.configure(api_key=gemini_api_key)
else:
    print("⚠️ GEMINI_API_KEY not found in environment")


# ==========================================
# 2. Pydantic Models (Schemas)
# ==========================================

class UserProfile(BaseModel):
    uid: str
    name: str
    email: str
    goal: str = Field(..., description="weight_loss | muscle_gain | diabetes_management | general_health")
    dietary_preference: str = Field(..., description="vegetarian | vegan | non-vegetarian")
    age: int
    weight_kg: float
    height_cm: float
    created_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())

class RecommendRequest(BaseModel):
    uid: str
    meal_type: str = Field(..., description="breakfast | lunch | dinner | snack")
    mood: Optional[str] = Field(None, description="happy | tired | stressed | energetic")
    recent_meals: Optional[List[str]] = []

class LogMealRequest(BaseModel):
    uid: str
    meal_name: str
    meal_type: str
    calories: int
    logged_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())


# ==========================================
# 3. API Endpoints
# ==========================================

@app.get("/health", tags=["System"])
async def health_check():
    """Health check endpoint required by Cloud Run."""
    return {"status": "ok"}


@app.post("/api/user/profile", tags=["User"])
async def save_user_profile(profile: UserProfile):
    """Save or update user profile in Firestore: users/{uid}"""
    if not db:
        raise HTTPException(status_code=500, detail="Database not initialized")
    
    try:
        user_ref = db.collection("users").document(profile.uid)
        user_ref.set(profile.model_dump(), merge=True)
        return {"status": "success", "message": "Profile saved/updated"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/user/profile/{uid}", tags=["User"])
async def get_user_profile(uid: str):
    """Fetch user profile from Firestore. Returns 404 if not found."""
    if not db:
        raise HTTPException(status_code=500, detail="Database not initialized")
    
    try:
        user_doc = db.collection("users").document(uid).get()
        if not user_doc.exists:
            raise HTTPException(status_code=404, detail="User profile not found")
        return user_doc.to_dict()
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/food/recommend", tags=["Food"])
async def get_food_recommendations(req: RecommendRequest):
    """
    Generate 3 meal recommendations using Gemini.
    Builds context from user profile and current meal state.
    """
    if not db:
        raise HTTPException(status_code=500, detail="Database not initialized")
    
    # 1. Fetch User Profile
    user_doc = db.collection("users").document(req.uid).get()
    if not user_doc.exists:
        raise HTTPException(status_code=404, detail="User profile not found. Please create profile first.")
    
    user_data = user_doc.to_dict()
    
    # 2. Build the LLM Prompt
    prompt = (
        f"You are NutriMind, an expert nutrition coach.\n"
        f"User Profile:\n"
        f"- Goal: {user_data.get('goal')}\n"
        f"- Diet: {user_data.get('dietary_preference')}\n"
        f"- Age: {user_data.get('age')}, Weight: {user_data.get('weight_kg')}kg, Height: {user_data.get('height_cm')}cm\n\n"
        f"Context:\n"
        f"- Needed meal: {req.meal_type}\n"
        f"- Current mood: {req.mood if req.mood else 'Not specified'}\n"
        f"- Recent meals: {', '.join(req.recent_meals) if req.recent_meals else 'None specified'}\n\n"
        f"Task: Provide exactly 3 healthy {req.meal_type} recommendations that fit the user's goal and diet.\n"
        f"Format the output strictly as a JSON list of objects with the following keys:\n"
        f"meal_name (string), description (string), calories_approx (integer), protein_g (integer), carbs_g (integer), fat_g (integer), why_recommended (string)."
    )

    # 3. Call Gemini API
    try:
        model = genai.GenerativeModel("gemini-1.5-flash")
        response = model.generate_content(
            prompt,
            generation_config=genai.GenerationConfig(
                response_mime_type="application/json"
            )
        )
        
        # 4. Parse the strict JSON response
        recommendations = json.loads(response.text)
        return {"recommendations": recommendations}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate recommendations: {str(e)}")


@app.post("/api/habits/log", tags=["Habits"])
async def log_meal(req: LogMealRequest):
    """Save a meal log to Firestore: users/{uid}/meal_logs/{auto-id}"""
    if not db:
        raise HTTPException(status_code=500, detail="Database not initialized")
    
    try:
        logs_ref = db.collection("users").document(req.uid).collection("meal_logs")
        _, doc_ref = logs_ref.add(req.model_dump())
        return {"status": "success", "log_id": doc_ref.id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/habits/summary/{uid}", tags=["Habits"])
async def get_habits_summary(uid: str):
    """
    Fetch last 7 days of meal logs.
    Calculates total meals, average calories, and current logging streak.
    Calls Gemini to generate a 2-sentence nudge based on these stats.
    """
    if not db:
        raise HTTPException(status_code=500, detail="Database not initialized")
    
    try:
        # Check user exists to get the persona/goal
        user_doc = db.collection("users").document(uid).get()
        if not user_doc.exists:
            raise HTTPException(status_code=404, detail="User profile not found")
        goal = user_doc.to_dict().get("goal", "general_health")

        # Calculate time cutoff (7 days ago)
        seven_days_ago = datetime.utcnow() - timedelta(days=7)
        iso_cutoff = seven_days_ago.isoformat()

        # Query meal logs
        logs_query = (
            db.collection("users")
            .document(uid)
            .collection("meal_logs")
            .where("logged_at", ">=", iso_cutoff)
            .stream()
        )
        
        logs = [log.to_dict() for log in logs_query]
        
        # Calculate stats
        total_meals = len(logs)
        total_calories = sum(log.get("calories", 0) for log in logs)
        avg_calories = int(total_calories / 7) if total_meals > 0 else 0
        
        # Calculate naive streak (number of unique consecutive days logged ending today/yesterday)
        # Assuming simple naive unique days set length for the last 7 days as a basic "recent streak"
        logged_dates = set()
        for log in logs:
            try:
                # parse out just the YY-MM-DD from the iso format string
                log_date = log.get("logged_at", "")[:10]
                if log_date:
                    logged_dates.add(log_date)
            except:
                pass
        
        streak_days = len(logged_dates)

        # Generate nudge message via Gemini
        prompt = (
            f"You are NutriMind, an encouraging nutrition coach.\n"
            f"User Goal: {goal}\n"
            f"Weekly Stats: {total_meals} meals logged, averaging {avg_calories} calories/day. "
            f"They logged on {streak_days} out of the last 7 days.\n"
            f"Task: Write a strictly 2-sentence highly personalized, encouraging nudge message for them based on these exact stats."
        )
        
        model = genai.GenerativeModel("gemini-1.5-flash")
        response = model.generate_content(prompt)
        nudge_message = response.text.strip()
        
        return {
            "total_meals_logged": total_meals,
            "avg_daily_calories": avg_calories,
            "streak": streak_days,
            "nudge_message": nudge_message
        }
        
    except httpx_exc if 'httpx_exc' in locals() else Exception as e:
        # Just generic catch for simplicity
        pass 
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
