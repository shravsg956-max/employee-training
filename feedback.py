import os
import json
import logging
from typing import Dict, List, Any
from dotenv import load_dotenv
from groq import Groq

load_dotenv()
logger = logging.getLogger(__name__)

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")

def generate_feedback_local(results: List[Dict[str, Any]]) -> Dict[str, Any]:
    strengths = []
    weaknesses = []
    recommendations = []
    
    # Categorize questions based on content keywords
    categorized_results = {
        "Password & Credentials": {"correct": 0, "total": 0},
        "Phishing & Email Safety": {"correct": 0, "total": 0},
        "Data Privacy & Compliance": {"correct": 0, "total": 0},
        "Web Safe Browsing": {"correct": 0, "total": 0},
        "General IT Security": {"correct": 0, "total": 0}
    }
    
    for r in results:
        q_text = r["question"].lower()
        is_ok = r["score"] >= 7.0 # Graded >= 7 out of 10
        
        assigned = False
        if "password" in q_text or "credential" in q_text:
            categorized_results["Password & Credentials"]["total"] += 1
            if is_ok: categorized_results["Password & Credentials"]["correct"] += 1
            assigned = True
        if "phish" in q_text or "email" in q_text or "gift card" in q_text:
            categorized_results["Phishing & Email Safety"]["total"] += 1
            if is_ok: categorized_results["Phishing & Email Safety"]["correct"] += 1
            assigned = True
        if "privacy" in q_text or "gdpr" in q_text or "personal data" in q_text:
            categorized_results["Data Privacy & Compliance"]["total"] += 1
            if is_ok: categorized_results["Data Privacy & Compliance"]["correct"] += 1
            assigned = True
        if "browse" in q_text or "https" in q_text or "link" in q_text:
            categorized_results["Web Safe Browsing"]["total"] += 1
            if is_ok: categorized_results["Web Safe Browsing"]["correct"] += 1
            assigned = True
            
        if not assigned:
            categorized_results["General IT Security"]["total"] += 1
            if is_ok: categorized_results["General IT Security"]["correct"] += 1
            
    # Compile lists
    for topic, stats in categorized_results.items():
        if stats["total"] > 0:
            pct = (stats["correct"] / stats["total"]) * 100
            if pct >= 70:
                strengths.append(f"{topic} concepts")
            else:
                weaknesses.append(f"{topic} awareness")
                
                # Custom recommendation based on topic
                if topic == "Password & Credentials":
                    recommendations.append("Ensure you review credential policies and use a modern password manager for random passphrases.")
                elif topic == "Phishing & Email Safety":
                    recommendations.append("Review phishing email indicators; look out for urgency prompts and verify sender headers before clicking.")
                elif topic == "Data Privacy & Compliance":
                    recommendations.append("Review the company clean-desk guidelines and make sure to lock your computer using Win+L.")
                elif topic == "Web Safe Browsing":
                    recommendations.append("Use standard HTTPS sites and avoid downloading any third-party extensions on corporate networks.")
                else:
                    recommendations.append("Participate in the next IT Security general review session.")

    if not strengths:
        strengths = ["General participation and attempt"]
    if not weaknesses:
        weaknesses = ["None! Excellent performance."]
        recommendations = ["Keep up the great work! Share these security tips with your teammates."]

    summary_text = "Good overall attempt! "
    if len(weaknesses) > 0 and weaknesses[0] != "None! Excellent performance.":
        summary_text += f"You have strong skills in {', '.join(strengths)}, but need to focus on {', '.join(weaknesses)}."
    else:
        summary_text += "You demonstrated complete mastery over all training concepts."

    return {
        "summary": summary_text,
        "strengths": strengths,
        "weaknesses": weaknesses,
        "recommendations": recommendations
    }

def generate_personalized_feedback(results: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not GROQ_API_KEY:
        return generate_feedback_local(results)
        
    try:
        client = Groq(api_key=GROQ_API_KEY)
        
        prompt = f"""You are an AI Training Coordinator.
Analyze these graded quiz results and create a custom personalized feedback document.
Identify what topics they understand well (strengths), what topics they struggle with (weaknesses), and give clear concrete recommendations.

Graded Quiz Results:
{json.dumps(results, indent=2)}

Output ONLY a JSON document containing exactly:
{{
  "summary": "Overall evaluation summary paragraph (2-3 sentences)",
  "strengths": ["Strength point 1", "Strength point 2"],
  "weaknesses": ["Weakness point 1", "Weakness point 2"],
  "recommendations": ["Recommendation action item 1", "Recommendation action item 2"]
}}
"""
        response = client.chat.completions.create(
            model="llama3-8b-8192",
            messages=[
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=500,
            response_format={"type": "json_object"}
        )
        
        res_text = response.choices[0].message.content
        return json.loads(res_text)
    except Exception as e:
        logger.error(f"Error calling Groq for feedback: {e}. Using local feedback fallback.")
        return generate_feedback_local(results)
