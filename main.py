import os
import shutil
import logging
from typing import Dict, List, Any, Optional
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr
from datetime import datetime

# Import local backend helpers
from database import db_manager
from parser import parse_training_file
from quiz_generator import generate_quiz_from_text
from grading import evaluate_quiz
from feedback import generate_personalized_feedback

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Employee Training & Quiz Agent API")

# Allow CORS for Vite frontend running locally (typically port 5173 or 3000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # For local development ease, allow all origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Temp uploads directory
TEMP_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "temp_uploads")
os.makedirs(TEMP_DIR, exist_ok=True)

# Pydantic schemas
class UserLogin(BaseModel):
    email: EmailStr
    password: str
    role: str  # "manager" or "employee"

class UserRegister(BaseModel):
    name: str
    email: EmailStr
    password: str
    role: str  # "manager" or "employee"

class QuizSubmit(BaseModel):
    employee_name: str
    employee_email: str
    responses: Dict[str, str]  # q_id -> student answer option or string

# Auth routes (custom fallback/mock DB logic)
@app.post("/api/auth/register")
def register(user: UserRegister):
    existing = db_manager.find_one_document("users", {"email": user.email})
    if existing:
        raise HTTPException(status_code=400, detail="User already registered.")
        
    user_data = {
        "name": user.name,
        "email": user.email,
        "password": user.password,  # Stored as plain text for simple local testing / demo fallback
        "role": user.role.lower(),
        "created_at": datetime.utcnow().isoformat()
    }
    uid = db_manager.insert_document("users", user_data)
    return {"message": "Registration successful", "user_id": uid, "name": user.name, "role": user.role}

@app.post("/api/auth/login")
def login(user: UserLogin):
    # Bypass or check database
    db_user = db_manager.find_one_document("users", {"email": user.email})
    if not db_user:
        # Auto register mock users if database is empty to prevent friction
        # This makes it super smooth for the user!
        if user.email in ["manager@company.com", "employee@company.com"]:
            role = "manager" if "manager" in user.email else "employee"
            name = "Demo Manager" if role == "manager" else "Demo Employee"
            user_data = {
                "name": name,
                "email": user.email,
                "password": user.password,
                "role": role,
                "created_at": datetime.utcnow().isoformat()
            }
            db_manager.insert_document("users", user_data)
            return {"user_id": "demo", "name": name, "email": user.email, "role": role}
            
        raise HTTPException(status_code=400, detail="User not found. Try manager@company.com or employee@company.com")
        
    if db_user["password"] != user.password:
        raise HTTPException(status_code=400, detail="Invalid password.")
        
    if db_user["role"] != user.role.lower():
        raise HTTPException(status_code=400, detail=f"Incorrect role. This user is registered as a {db_user['role']}.")
        
    return {
        "user_id": str(db_user["_id"]),
        "name": db_user["name"],
        "email": db_user["email"],
        "role": db_user["role"]
    }

# File Upload and Training Document summary generation
@app.post("/api/upload")
async def upload_material(file: UploadFile = File(...), title: str = Form(...)):
    # Save file temporarily
    file_ext = os.path.splitext(file.filename)[1]
    temp_file_path = os.path.join(TEMP_DIR, f"{datetime.now().timestamp()}{file_ext}")
    
    try:
        with open(temp_file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        # Extract text content
        logger.info(f"Extracting text from uploaded file: {file.filename}")
        parsed_text = parse_training_file(temp_file_path)
        
        if not parsed_text.strip():
            raise HTTPException(status_code=400, detail="No readable text could be extracted from the uploaded document.")
            
        # Generate Quiz & Summary via AI
        logger.info("Generating quiz questions and content summaries via LLM...")
        quiz_data = generate_quiz_from_text(parsed_text)
        
        # Save Material to Database
        material_doc = {
            "title": title,
            "filename": file.filename,
            "char_count": len(parsed_text),
            "summary": quiz_data["summary"],
            "created_at": datetime.utcnow().isoformat()
        }
        material_id = db_manager.insert_document("training_materials", material_doc)
        
        # Save Quiz to Database
        quiz_doc = {
            "material_id": material_id,
            "title": title,
            "questions": quiz_data["questions"],
            "created_at": datetime.utcnow().isoformat()
        }
        quiz_id = db_manager.insert_document("quizzes", quiz_doc)
        
        return {
            "material_id": material_id,
            "quiz_id": quiz_id,
            "title": title,
            "summary": quiz_data["summary"]
        }
        
    except Exception as e:
        logger.exception("Error processing uploaded material")
        raise HTTPException(status_code=500, detail=str(e))
        
    finally:
        # Cleanup temp file
        if os.path.exists(temp_file_path):
            os.remove(temp_file_path)

# Get Materials List
@app.get("/api/materials")
def get_materials():
    materials = db_manager.find_documents("training_materials")
    # Link quizzes to materials
    quizzes = db_manager.find_documents("quizzes")
    quiz_map = {q.get("material_id"): q.get("_id") for q in quizzes}
    
    for m in materials:
        m["quiz_id"] = quiz_map.get(m["_id"])
    return materials

# Retrieve Quiz questions without answers (to avoid cheating)
@app.get("/api/quizzes/{quiz_id}")
def get_quiz(quiz_id: str):
    quiz = db_manager.find_one_document("quizzes", {"_id": quiz_id})
    if not quiz:
        # Check by material_id too
        quiz = db_manager.find_one_document("quizzes", {"material_id": quiz_id})
        
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found.")
        
    # Return questions with correct answers removed
    safe_questions = []
    for q in quiz["questions"]:
        safe_q = q.copy()
        # Keep explanation and correct answer private during quiz
        if "correct_answer" in safe_q:
            del safe_q["correct_answer"]
        if "explanation" in safe_q:
            del safe_q["explanation"]
        safe_questions.append(safe_q)
        
    return {
        "quiz_id": quiz["_id"],
        "title": quiz["title"],
        "questions": safe_questions
    }

# Submit quiz responses, auto-grade and generate feedback
@app.post("/api/quizzes/{quiz_id}/submit")
def submit_quiz(quiz_id: str, submission: QuizSubmit):
    # Fetch quiz with correct answers
    quiz = db_manager.find_one_document("quizzes", {"_id": quiz_id})
    if not quiz:
        # Check by material_id
        quiz = db_manager.find_one_document("quizzes", {"material_id": quiz_id})
        
    if not quiz:
        raise HTTPException(status_code=404, detail="Quiz not found.")
        
    # Evaluate answers
    eval_report = evaluate_quiz(quiz["questions"], submission.responses)
    
    # Generate Personalized Feedback
    feedback_report = generate_personalized_feedback(eval_report["results"])
    
    # Save Response
    response_doc = {
        "quiz_id": quiz["_id"],
        "title": quiz["title"],
        "employee_name": submission.employee_name,
        "employee_email": submission.employee_email,
        "responses": submission.responses,
        "results": eval_report["results"],
        "score": eval_report["score"],
        "percentage": eval_report["percentage"],
        "created_at": datetime.utcnow().isoformat()
    }
    response_id = db_manager.insert_document("responses", response_doc)
    
    # Save Feedback
    feedback_doc = {
        "response_id": response_id,
        "employee_email": submission.employee_email,
        "quiz_id": quiz["_id"],
        "summary": feedback_report.get("summary", ""),
        "strengths": feedback_report.get("strengths", []),
        "weaknesses": feedback_report.get("weaknesses", []),
        "recommendations": feedback_report.get("recommendations", []),
        "created_at": datetime.utcnow().isoformat()
    }
    db_manager.insert_document("feedback", feedback_doc)
    
    # Update/Save Progress Report for dashboard
    progress_report = {
        "employee_name": submission.employee_name,
        "employee_email": submission.employee_email,
        "quiz_id": quiz["_id"],
        "quiz_title": quiz["title"],
        "score": eval_report["score"],
        "max_score": eval_report["max_score"],
        "percentage": eval_report["percentage"],
        "weak_topics": feedback_doc["weaknesses"],
        "strong_topics": feedback_doc["strengths"],
        "completed": True,
        "attempt_date": datetime.utcnow().isoformat()
    }
    
    # Check if there is an existing progress record for this employee and quiz
    existing_prog = db_manager.find_one_document("progress_reports", {
        "employee_email": submission.employee_email,
        "quiz_id": quiz["_id"]
    })
    
    if existing_prog:
        db_manager.update_document(
            "progress_reports",
            {"_id": existing_prog["_id"]},
            {"$set": progress_report}
        )
    else:
        db_manager.insert_document("progress_reports", progress_report)
        
    return {
        "response_id": response_id,
        "score": eval_report["score"],
        "percentage": eval_report["percentage"],
        "results": eval_report["results"],
        "feedback": feedback_doc
    }

# Dashboard stats and Leaderboard
@app.get("/api/dashboard/stats")
def get_dashboard_stats(email: Optional[str] = None):
    # Fetch all progress reports
    all_reports = db_manager.find_documents("progress_reports")
    responses = db_manager.find_documents("responses")
    materials = db_manager.find_documents("training_materials")
    
    # If filtered by employee email
    if email:
        reports = [r for r in all_reports if r["employee_email"] == email]
    else:
        reports = all_reports
        
    # Calculate general metrics
    total_materials = len(materials)
    total_quizzes = len(db_manager.find_documents("quizzes"))
    attempts_count = len(reports)
    
    avg_score = 0.0
    passed_count = 0
    weaknesses_freq = {}
    strengths_freq = {}
    
    for r in reports:
        avg_score += r.get("percentage", 0.0)
        if r.get("percentage", 0.0) >= 70.0:
            passed_count += 1
        for w in r.get("weak_topics", []):
            if w and w != "None! Excellent performance.":
                weaknesses_freq[w] = weaknesses_freq.get(w, 0) + 1
        for s in r.get("strong_topics", []):
            if s:
                strengths_freq[s] = strengths_freq.get(s, 0) + 1
                
    if attempts_count > 0:
        avg_score = round(avg_score / attempts_count, 1)
    else:
        avg_score = 0.0
        
    # Format leaderboard (aggregate scores by user)
    user_scores = {}
    for r in all_reports:
        u_email = r["employee_email"]
        u_name = r["employee_name"]
        if u_email not in user_scores:
            user_scores[u_email] = {
                "name": u_name,
                "email": u_email,
                "total_quizzes": 0,
                "total_score": 0.0,
                "avg_percentage": 0.0
            }
        user_scores[u_email]["total_quizzes"] += 1
        user_scores[u_email]["total_score"] += r.get("percentage", 0.0)
        
    leaderboard = []
    for u_email, data in user_scores.items():
        data["avg_percentage"] = round(data["total_score"] / data["total_quizzes"], 1)
        leaderboard.append(data)
        
    # Sort leaderboard by average percentage descending
    leaderboard = sorted(leaderboard, key=lambda x: x["avg_percentage"], reverse=True)[:10]
    
    # Map weak/strong gaps for chart visuals
    gaps_chart = []
    all_topics = set(list(weaknesses_freq.keys()) + list(strengths_freq.keys()))
    for t in all_topics:
        gaps_chart.append({
            "topic": t,
            "weak_count": weaknesses_freq.get(t, 0),
            "strong_count": strengths_freq.get(t, 0)
        })
        
    # Recent attempts log
    recent_attempts = []
    sorted_reports = sorted(reports, key=lambda x: x.get("attempt_date", ""), reverse=True)
    for r in sorted_reports[:5]:
        recent_attempts.append({
            "quiz_title": r.get("quiz_title", "General Quiz"),
            "employee_name": r.get("employee_name", ""),
            "score": r.get("score"),
            "percentage": r.get("percentage"),
            "date": r.get("attempt_date", "")[:10]
        })
        
    return {
        "total_materials": total_materials,
        "total_quizzes": total_quizzes,
        "attempts_count": attempts_count,
        "average_score": avg_score,
        "pass_rate": round((passed_count / attempts_count * 100) if attempts_count > 0 else 0.0, 1),
        "leaderboard": leaderboard,
        "gaps": gaps_chart,
        "recent_attempts": recent_attempts
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
