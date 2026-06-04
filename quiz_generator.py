import os
import json
import re
import logging
from typing import Dict, Any, List
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

logger = logging.getLogger(__name__)

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")

SYSTEM_PROMPT = """You are an advanced AI Training & Compliance Specialist.
Your task is to analyze the training content provided and output a single JSON document.
Do not output any introductory or concluding text. Do not wrap the JSON in Markdown block ticks (like ```json). Just output raw JSON.

JSON Structure:
{
  "summary": {
    "topics": ["list of key topics found"],
    "objectives": ["list of learning objectives"],
    "key_points": ["list of important guidelines/rules/key points from the text"]
  },
  "questions": [
    {
      "id": "q1",
      "type": "mcq",
      "question": "The question text?",
      "options": ["Option A", "Option B", "Option C", "Option D"],
      "correct_answer": "Option B",
      "explanation": "Why this answer is correct."
    },
    {
      "id": "q2",
      "type": "true_false",
      "question": "The true/false statement?",
      "options": ["True", "False"],
      "correct_answer": "True",
      "explanation": "Explanation why it's True."
    },
    {
      "id": "q3",
      "type": "short_answer",
      "question": "The open-ended short answer question?",
      "options": [],
      "correct_answer": "Expected key concepts or keywords that should be in the answer.",
      "explanation": "What elements a correct response should contain."
    }
  ]
}

Instructions:
1. Generate exactly 10 questions.
2. Mix the types: 5 MCQs, 3 True/False, and 2 Short Answers.
3. Ensure questions directly assess the core information from the uploaded content.
4. MCQs must have exactly 4 choices.
5. True/False questions must have exactly 2 choices: ["True", "False"].
"""

# High-fidelity mock generator as robust fallback
def generate_mock_quiz(text: str) -> Dict[str, Any]:
    logger.info("Generating mock quiz fallback based on training text content...")
    
    # Analyze text keywords to customize fallback
    text_lower = text.lower()
    
    topics = []
    objectives = []
    key_points = []
    questions = []
    
    # 1. Determine topics based on keywords
    if "password" in text_lower or "security" in text_lower or "credential" in text_lower:
        topics.append("Credential Protection & Password Security")
        objectives.append("Identify methods to create and store secure passwords")
        key_points.append("Always use passwords with a mix of numbers, symbols, and letters.")
        key_points.append("Never reuse passwords across different corporate accounts.")
        
    if "phish" in text_lower or "email" in text_lower or "link" in text_lower:
        topics.append("Phishing Identification & Email Safety")
        objectives.append("Detect suspicious email indicators and sender mismatch flags")
        key_points.append("Inspect sender addresses thoroughly before clicking any links.")
        key_points.append("Report suspicious emails immediately to security teams.")
        
    if "privacy" in text_lower or "gdpr" in text_lower or "data" in text_lower or "confidential" in text_lower:
        topics.append("Data Privacy & Information Protection")
        objectives.append("Understand corporate data classification policies")
        key_points.append("Lock workstations when stepping away from the desk.")
        key_points.append("Classify corporate data and do not store sensitive information locally.")
        
    if "browse" in text_lower or "web" in text_lower or "download" in text_lower or "internet" in text_lower:
        topics.append("Safe Browsing Practices")
        objectives.append("Learn to browse securely on corporate systems")
        key_points.append("Avoid installing unauthorized software/browser extensions.")
        key_points.append("Only download files from verified official sites.")
        
    # Default fallbacks if text is brief or generic
    if len(topics) == 0:
        topics = ["General Cybersecurity Compliance", "Data Privacy Essentials", "Safe Workplace Conduct"]
        objectives = ["Familiarize with standard company safety and data guidelines", "Understand general workstation hygiene"]
        key_points = [
            "Maintain clean-desk guidelines by locking all physical and digital files.",
            "Report any data exposures or anomalies to the IT Helpdesk.",
            "Complete yearly refresher training sessions on corporate policy."
        ]
        
    # Standard questions set (dynamic selection based on matched topics)
    all_mock_questions = [
        {
            "id": "q1",
            "type": "mcq",
            "question": "Which of the following is considered the strongest password practice?",
            "options": [
                "Using your name followed by your birth year",
                "Reusing a password that has worked for years",
                "A passphrase of 4 random words with digits and special characters",
                "Writing your password on a sticky note under your keyboard"
            ],
            "correct_answer": "A passphrase of 4 random words with digits and special characters",
            "explanation": "Passphrases of random words are extremely difficult for computer algorithms to crack, but easier for humans to remember."
        },
        {
            "id": "q2",
            "type": "true_false",
            "question": "It is safe to use the same password for both your corporate accounts and personal accounts.",
            "options": ["True", "False"],
            "correct_answer": "False",
            "explanation": "If your personal account is breached in a public database leak, hackers can use those credentials to compromise your work account (credential stuffing)."
        },
        {
            "id": "q3",
            "type": "mcq",
            "question": "You receive an urgent email from your CEO asking you to immediately buy gift cards and send the codes. What should you do?",
            "options": [
                "Buy the cards quickly to show efficiency",
                "Reply to the email requesting more details",
                "Verify by calling or messaging the CEO on a known separate channel first",
                "Forward the email to your teammates to help buy them"
            ],
            "correct_answer": "Verify by calling or messaging the CEO on a known separate channel first",
            "explanation": "Urgent requests for money, gift cards, or credentials are key indicators of Business Email Compromise (BEC) and phishing."
        },
        {
            "id": "q4",
            "type": "true_false",
            "question": "A phishing email always looks unprofessional and contains obvious spelling errors.",
            "options": ["True", "False"],
            "correct_answer": "False",
            "explanation": "Modern spear-phishing campaigns can be extremely professional, containing correct branding, proper grammar, and tailored information."
        },
        {
            "id": "q5",
            "type": "mcq",
            "question": "What is the best action to take when leaving your workstation temporarily?",
            "options": [
                "Leave the screen on so you can see new messages",
                "Lock your screen using Win+L (Windows) or Cmd+Ctrl+Q (Mac)",
                "Turn off the monitor but leave the PC unlocked",
                "Ask a nearby colleague to watch your screen"
            ],
            "correct_answer": "Lock your screen using Win+L (Windows) or Cmd+Ctrl+Q (Mac)",
            "explanation": "Locking your screen ensures that unauthorized users cannot view confidential files or execute actions in your name."
        },
        {
            "id": "q6",
            "type": "true_false",
            "question": "If you notice a suspicious link in an email, clicking it just to inspect the website domain is safe as long as you do not download anything.",
            "options": ["True", "False"],
            "correct_answer": "False",
            "explanation": "Simply clicking a malicious link can expose you to drive-by downloads, exploit kits, or notify the attacker that your email address is active."
        },
        {
            "id": "q7",
            "type": "mcq",
            "question": "Under GDPR and privacy regulations, which of the following is defined as Personal Data?",
            "options": [
                "Only Social Security Numbers or National IDs",
                "Any information relating to an identified or identifiable living individual",
                "Only financial credit card records",
                "Publicly available corporate phone lines"
            ],
            "correct_answer": "Any information relating to an identified or identifiable living individual",
            "explanation": "Personal data includes names, email addresses, IP addresses, location data, and any other attributes that can pinpoint a specific person."
        },
        {
            "id": "q8",
            "type": "short_answer",
            "question": "Briefly describe two key signs that an email might be a phishing attack.",
            "options": [],
            "correct_answer": "mismatched sender address, urgent tone, link requests, spelling mistakes, financial requests",
            "explanation": "Indicators include generic greetings, mismatching domains, sense of extreme urgency, unexpected attachments, or request for sensitive credentials."
        },
        {
            "id": "q9",
            "type": "mcq",
            "question": "What does a secure HTTPS prefix (with lock icon) on a website mean?",
            "options": [
                "The site is completely trustworthy and safe from malicious content",
                "The communication between your browser and the website is encrypted",
                "The website is owned by a Fortune 500 company",
                "Your computer is protected against all network viruses"
            ],
            "correct_answer": "The communication between your browser and the website is encrypted",
            "explanation": "HTTPS encrypts data in transit. However, malicious phishing sites can also easily obtain HTTPS certificates, so it does not guarantee the site's content is safe."
        },
        {
            "id": "q10",
            "type": "short_answer",
            "question": "What steps should you follow if you accidentally click a link in a suspicious email and enter your login password?",
            "options": [],
            "correct_answer": "change password immediately, contact IT security, report incident, activate MFA",
            "explanation": "First, change your password immediately. Second, notify the IT security team. Third, report the email using the standard reporting tool."
        }
    ]
    
    # Return structured dict
    return {
        "summary": {
            "topics": topics,
            "objectives": objectives,
            "key_points": key_points
        },
        "questions": all_mock_questions
    }

def generate_quiz_from_text(text: str) -> Dict[str, Any]:
    if not GROQ_API_KEY:
        logger.warning("No GROQ_API_KEY found in environment. Using high-fidelity local template fallback.")
        return generate_mock_quiz(text)
        
    try:
        client = Groq(api_key=GROQ_API_KEY)
        
        prompt = f"{SYSTEM_PROMPT}\n\nTraining Document Content:\n{text[:6000]}"
        
        response = client.chat.completions.create(
            model="llama3-70b-8192",  # Default highly powerful Llama 3 model on Groq
            messages=[
                {"role": "user", "content": prompt}
            ],
            temperature=0.2,
            max_tokens=2500,
            response_format={"type": "json_object"}
        )
        
        raw_content = response.choices[0].message.content
        logger.info("Successfully fetched quiz data from Groq API.")
        
        parsed_json = json.loads(raw_content)
        # Verify schema elements
        if "summary" in parsed_json and "questions" in parsed_json:
            # Add simple autoincrement IDs if LLM missed it
            for idx, q in enumerate(parsed_json["questions"]):
                q["id"] = f"q{idx+1}"
            return parsed_json
            
        logger.warning("Groq response JSON did not match expected structure. Using fallback.")
        return generate_mock_quiz(text)
        
    except Exception as e:
        logger.error(f"Error calling Groq API: {e}. Falling back to mock generator.")
        return generate_mock_quiz(text)
