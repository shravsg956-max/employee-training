import os
import json
import logging
from typing import Dict, List, Any
from dotenv import load_dotenv
from groq import Groq

load_dotenv()
logger = logging.getLogger(__name__)

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")

def grade_short_answer_local(question_text: str, expected_keywords_str: str, student_answer: str) -> Dict[str, Any]:
    # Check for match of comma-separated keywords
    keywords = [k.strip().lower() for k in expected_keywords_str.split(",") if k.strip()]
    student_lower = student_answer.lower()
    
    matches = []
    for kw in keywords:
        # Simple sub-phrase matching
        if kw in student_lower:
            matches.append(kw)
        else:
            # Check individual words in case of multi-word keywords
            words = kw.split()
            if len(words) > 1 and all(w in student_lower for w in words):
                matches.append(kw)
                
    match_count = len(matches)
    total_keywords = len(keywords) if keywords else 1
    
    if match_count >= min(2, total_keywords):
        score = 10
        justification = f"Excellent! Your answer correctly mentions key concepts like: {', '.join(matches)}."
    elif match_count == 1:
        score = 5
        justification = f"Partially correct. You mentioned '{matches[0]}', but you should also cover other guidelines (e.g., {expected_keywords_str})."
    else:
        score = 0
        justification = "The answer does not seem to cover the required concepts. Please review the training material topics."
        
    return {
        "score": score,  # out of 10
        "justification": justification
    }

def grade_short_answer_llm(question_text: str, expected_answer_key: str, student_answer: str) -> Dict[str, Any]:
    if not GROQ_API_KEY:
        return grade_short_answer_local(question_text, expected_answer_key, student_answer)
        
    try:
        client = Groq(api_key=GROQ_API_KEY)
        
        prompt = f"""You are an educational grader.
Grade this employee's short answer response to the training question.
Compare it against the expected correct key concepts.

Question: "{question_text}"
Expected Key Concepts / Answer: "{expected_answer_key}"
Employee's Answer: "{student_answer}"

Output ONLY a JSON document containing exactly:
{{
  "score": <integer from 0 to 10>,
  "justification": "<a short 1-2 sentence explanation of the score and feedback for the employee>"
}}
"""
        response = client.chat.completions.create(
            model="llama3-8b-8192",  # Fast model for individual questions
            messages=[
                {"role": "user", "content": prompt}
            ],
            temperature=0.0,
            max_tokens=250,
            response_format={"type": "json_object"}
        )
        
        res_text = response.choices[0].message.content
        res_json = json.loads(res_text)
        return {
            "score": int(res_json.get("score", 0)),
            "justification": res_json.get("justification", "Evaluated by AI.")
        }
    except Exception as e:
        logger.error(f"Error in LLM grading: {e}. Using local keyword fallback.")
        return grade_short_answer_local(question_text, expected_answer_key, student_answer)

def evaluate_quiz(questions: List[Dict[str, Any]], responses: Dict[str, str]) -> Dict[str, Any]:
    logger.info("Evaluating quiz responses...")
    graded_questions = []
    total_score = 0.0
    max_score = 0.0
    
    for q in questions:
        q_id = q["id"]
        student_ans = responses.get(q_id, "").strip()
        q_type = q["type"]
        
        is_correct = False
        earned_points = 0.0
        possible_points = 10.0  # Normalized to 10 points per question
        feedback_comment = ""
        
        if q_type in ["mcq", "true_false"]:
            correct_ans = q["correct_answer"].strip()
            # Case insensitive option check
            if student_ans.lower() == correct_ans.lower():
                is_correct = True
                earned_points = 10.0
                feedback_comment = "Correct! " + q.get("explanation", "")
            else:
                is_correct = False
                earned_points = 0.0
                feedback_comment = f"Incorrect. Correct answer: {correct_ans}. " + q.get("explanation", "")
        
        elif q_type == "short_answer":
            expected_key = q["correct_answer"]
            if not student_ans:
                earned_points = 0.0
                feedback_comment = "No answer provided. Expected concepts: " + q.get("explanation", "")
            else:
                eval_res = grade_short_answer_llm(q["question"], expected_key, student_ans)
                earned_points = float(eval_res["score"])
                is_correct = earned_points >= 7.0  # 70% threshold is correct
                feedback_comment = eval_res["justification"]
                
        total_score += earned_points
        max_score += possible_points
        
        graded_questions.append({
            "id": q_id,
            "question": q["question"],
            "type": q_type,
            "student_answer": student_ans,
            "correct_answer": q["correct_answer"],
            "is_correct": is_correct,
            "score": earned_points,
            "max_score": possible_points,
            "feedback": feedback_comment
        })
        
    overall_percentage = (total_score / max_score) * 100 if max_score > 0 else 0.0
    
    return {
        "score": round(total_score, 1),
        "max_score": max_score,
        "percentage": round(overall_percentage, 1),
        "results": graded_questions
    }
