import os
import json
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime
from bson import ObjectId
import pymongo
import urllib.parse
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

MONGO_URI = os.getenv("MONGO_URI", "")
DB_NAME = os.getenv("MONGO_DB_NAME", "employee_training")

# Local fallback file path
JSON_DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "database_fallback.json")

class LocalJSONDatabase:
    def __init__(self, filepath: str):
        self.filepath = filepath
        if not os.path.exists(self.filepath):
            self._save_db({
                "users": [],
                "training_materials": [],
                "quizzes": [],
                "responses": [],
                "feedback": [],
                "progress_reports": []
            })

    def _read_db(self) -> Dict[str, List[Any]]:
        try:
            with open(self.filepath, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Error reading JSON database fallback: {e}")
            return {
                "users": [],
                "training_materials": [],
                "quizzes": [],
                "responses": [],
                "feedback": [],
                "progress_reports": []
            }

    def _save_db(self, db_data: Dict[str, List[Any]]):
        try:
            with open(self.filepath, "w", encoding="utf-8") as f:
                json.dump(db_data, f, indent=4, default=str)
        except Exception as e:
            logger.error(f"Error writing to JSON database fallback: {e}")

    def insert_one(self, collection: str, document: Dict[str, Any]) -> str:
        db = self._read_db()
        if collection not in db:
            db[collection] = []
        
        # Assign an ID if not exists
        if "_id" not in document:
            document["_id"] = str(ObjectId())
        
        if "created_at" not in document:
            document["created_at"] = datetime.utcnow().isoformat()
            
        db[collection].append(document)
        self._save_db(db)
        return str(document["_id"])

    def find(self, collection: str, query: Dict[str, Any] = None) -> List[Dict[str, Any]]:
        db = self._read_db()
        docs = db.get(collection, [])
        if not query:
            return docs
        
        filtered = []
        for doc in docs:
            match = True
            for k, v in query.items():
                if doc.get(k) != v:
                    match = False
                    break
            if match:
                filtered.append(doc)
        return filtered

    def find_one(self, collection: str, query: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        docs = self.find(collection, query)
        return docs[0] if docs else None

    def update_one(self, collection: str, query: Dict[str, Any], update: Dict[str, Any], upsert: bool = False) -> bool:
        db = self._read_db()
        docs = db.get(collection, [])
        
        updated = False
        for idx, doc in enumerate(docs):
            match = True
            for k, v in query.items():
                if doc.get(k) != v:
                    match = False
                    break
            if match:
                # Basic mock updates for "$set"
                if "$set" in update:
                    for uk, uv in update["$set"].items():
                        doc[uk] = uv
                else:
                    doc.update(update)
                docs[idx] = doc
                updated = True
                break
                
        if not updated and upsert:
            new_doc = query.copy()
            if "$set" in update:
                new_doc.update(update["$set"])
            else:
                new_doc.update(update)
            if "_id" not in new_doc:
                new_doc["_id"] = str(ObjectId())
            docs.append(new_doc)
            updated = True
            
        db[collection] = docs
        self._save_db(db)
        return updated

def escape_mongo_uri(uri: str) -> str:
    if not uri:
        return uri
    try:
        if "://" in uri:
            scheme, rest = uri.split("://", 1)
            end_idx = rest.find("/")
            if end_idx == -1:
                end_idx = rest.find("?")
            if end_idx == -1:
                end_idx = len(rest)
            cred_host_part = rest[:end_idx]
            remaining_part = rest[end_idx:]
            
            if "@" in cred_host_part:
                creds, host = cred_host_part.rsplit("@", 1)
                if ":" in creds:
                    username, password = creds.split(":", 1)
                    escaped_username = urllib.parse.quote_plus(username)
                    escaped_password = urllib.parse.quote_plus(password)
                    return f"{scheme}://{escaped_username}:{escaped_password}@{host}{remaining_part}"
    except Exception as e:
        logger.error(f"Error escaping MongoDB URI: {e}")
    return uri

# Database Client Selector
class DatabaseManager:
    def __init__(self):
        self.use_mongo = False
        self.mongo_client = None
        self.mongo_db = None
        self.local_db = None
        
        escaped_uri = escape_mongo_uri(MONGO_URI)
        if escaped_uri:
            try:
                # Connection with short timeout to fail fast if MongoDB is unavailable
                self.mongo_client = MongoClient(escaped_uri, serverSelectionTimeoutMS=2000)
                # Verify connection
                self.mongo_client.server_info()
                self.mongo_db = self.mongo_client[DB_NAME]
                self.use_mongo = True
                logger.info("Successfully connected to MongoDB.")
            except Exception as e:
                logger.warning(f"MongoDB connection failed: {e}. Falling back to local JSON database.")
                self.use_mongo = False
        else:
            logger.info("No MONGO_URI provided. Using local JSON database.")
            
        if not self.use_mongo:
            self.local_db = LocalJSONDatabase(JSON_DB_PATH)
        self.seed_data()

    def seed_data(self):
        try:
            if not self.find_one_document("quizzes", {"title": "Generative AI Fundamentals"}):
                logger.info("Seeding database with default training modules, quizzes, and users...")
                self.insert_document("users", {
                    "name": "Demo Manager",
                    "email": "manager@company.com",
                    "password": "manager123",
                    "role": "manager",
                    "created_at": datetime.utcnow().isoformat()
                })
                self.insert_document("users", {
                    "name": "Demo Employee",
                    "email": "employee@company.com",
                    "password": "employee123",
                    "role": "employee",
                    "created_at": datetime.utcnow().isoformat()
                })
                self.insert_document("users", {
                    "name": "Alice Developer",
                    "email": "alice@company.com",
                    "password": "alice123",
                    "role": "employee",
                    "created_at": datetime.utcnow().isoformat()
                })
                self.insert_document("users", {
                    "name": "Bob Cloudsmith",
                    "email": "bob@company.com",
                    "password": "bob123",
                    "role": "employee",
                    "created_at": datetime.utcnow().isoformat()
                })

                genai_material = {
                    "title": "Generative AI Fundamentals",
                    "filename": "gen_ai_handbook.pdf",
                    "char_count": 8500,
                    "summary": {
                        "topics": ["Large Language Models", "Prompt Engineering", "Neural Networks", "Transformers"],
                        "objectives": [
                            "Understand GPT & LLM foundational concepts",
                            "Learn prompt engineering structures like RAG and zero-shot",
                            "Know the safety concerns surrounding hallucination"
                        ],
                        "key_points": [
                            "Transformers are the building blocks of modern GenAI models.",
                            "RAG connects LLMs to external databases for accurate answers.",
                            "Always inspect and verify LLM outputs to prevent hallucinations."
                        ]
                    },
                    "created_at": datetime.utcnow().isoformat()
                }
                m1_id = self.insert_document("training_materials", genai_material)

                aws_material = {
                    "title": "AWS Cloud Essentials",
                    "filename": "aws_overview.docx",
                    "char_count": 9200,
                    "summary": {
                        "topics": ["EC2 Computing", "S3 Storage", "IAM Security", "VPC Networking"],
                        "objectives": [
                            "Configure basic EC2 instances and IAM access policies",
                            "Store data within secure S3 buckets",
                            "Configure custom Virtual Private Cloud configurations"
                        ],
                        "key_points": [
                            "EC2 provides virtual servers on demand.",
                            "IAM controls resource authentication and permission schemes.",
                            "The Shared Responsibility Model governs secure AWS deployments."
                        ]
                    },
                    "created_at": datetime.utcnow().isoformat()
                }
                m2_id = self.insert_document("training_materials", aws_material)

                genai_questions = [
                    {
                        "id": "q1",
                        "type": "mcq",
                        "question": "What does GPT stand for in generative artificial intelligence?",
                        "options": [
                            "General Purpose Technology",
                            "Generative Pre-trained Transformer",
                            "Global Positioning Transmitter",
                            "Graphical Processing Tool"
                        ],
                        "correct_answer": "Generative Pre-trained Transformer",
                        "explanation": "GPT stands for Generative Pre-trained Transformer, reflecting its generative capabilities, pre-training phase, and the underlying Transformer architecture."
                    },
                    {
                        "id": "q2",
                        "type": "true_false",
                        "question": "Generative AI models are strictly limited to text inputs and outputs.",
                        "options": ["True", "False"],
                        "correct_answer": "False",
                        "explanation": "Generative AI models are multimodal, capable of processing and generating text, images, audio, video, and code."
                    },
                    {
                        "id": "q3",
                        "type": "mcq",
                        "question": "What is 'hallucination' in Large Language Models?",
                        "options": [
                            "When the model refuses to respond to a prompt",
                            "When the model generates confident but factually incorrect or imaginary information",
                            "When the model runs out of GPU memory",
                            "When the model repeats the prompt indefinitely"
                        ],
                        "correct_answer": "When the model generates confident but factually incorrect or imaginary information",
                        "explanation": "Hallucination refers to the generation of plausible-sounding but completely incorrect, false, or fabricated statements."
                    },
                    {
                        "id": "q4",
                        "type": "true_false",
                        "question": "Fine-tuning an LLM requires training the model entirely from scratch using billions of parameters.",
                        "options": ["True", "False"],
                        "correct_answer": "False",
                        "explanation": "Fine-tuning takes a pre-trained model and adjusts a small subset of weights on a smaller, domain-specific dataset, which is much faster and cheaper."
                    },
                    {
                        "id": "q5",
                        "type": "mcq",
                        "question": "Which neural network architecture introduced in 2017 forms the baseline for modern LLMs?",
                        "options": [
                            "Recurrent Neural Network (RNN)",
                            "Convolutional Neural Network (CNN)",
                            "Transformer Architecture",
                            "Long Short-Term Memory (LSTM)"
                        ],
                        "correct_answer": "Transformer Architecture",
                        "explanation": "The Transformer architecture, utilizing self-attention mechanisms, revolutionized natural language processing and serves as the baseline for modern LLMs."
                    },
                    {
                        "id": "q6",
                        "type": "true_false",
                        "question": "Increasing the 'temperature' parameter when calling an LLM results in more creative and random responses.",
                        "options": ["True", "False"],
                        "correct_answer": "True",
                        "explanation": "Higher temperatures increase the probability of selecting less likely tokens, leading to more diverse and creative outputs."
                    },
                    {
                        "id": "q7",
                        "type": "mcq",
                        "question": "What is the primary role of prompt engineering in generative AI applications?",
                        "options": [
                            "Writing python scripts to deploy AI servers",
                            "Designing and optimizing input queries to guide LLM behavior and output formats",
                            "Optimizing GPU core usage speeds",
                            "Compiling massive datasets to pre-train foundation models"
                        ],
                        "correct_answer": "Designing and optimizing input queries to guide LLM behavior and output formats",
                        "explanation": "Prompt engineering focuses on structuring inputs so that generative models produce accurate, formatted, and relevant responses."
                    },
                    {
                        "id": "q8",
                        "type": "short_answer",
                        "question": "Briefly describe the purpose of Reinforcement Learning from Human Feedback (RLHF) in training LLMs.",
                        "options": [],
                        "correct_answer": "align model output, safety compliance, human preference, helpful and harmless",
                        "explanation": "RLHF is used to align LLM behaviors with human values, safety criteria, and stylistic preferences by using human rankings to train a reward model."
                    },
                    {
                        "id": "q9",
                        "type": "mcq",
                        "question": "What does RAG stand for in the context of improving AI accuracy?",
                        "options": [
                            "Rapid Application Generator",
                            "Retrieval-Augmented Generation",
                            "Random Attribute Grader",
                            "Robotic Assembly Grid"
                        ],
                        "correct_answer": "Retrieval-Augmented Generation",
                        "explanation": "Retrieval-Augmented Generation (RAG) fetches documents from external databases and appends them to the LLM prompt to ground answers in factual data."
                    },
                    {
                        "id": "q10",
                        "type": "short_answer",
                        "question": "Explain the difference between zero-shot prompting and few-shot prompting.",
                        "options": [],
                        "correct_answer": "zero-shot has no examples, few-shot contains input-output examples, instruction only",
                        "explanation": "Zero-shot prompting asks the model to perform a task without giving examples. Few-shot prompting provides one or more examples of the expected input and output."
                    }
                ]

                aws_questions = [
                    {
                        "id": "q1",
                        "type": "mcq",
                        "question": "Which AWS service provides resizable, on-demand virtual compute servers?",
                        "options": [
                            "Amazon S3",
                            "Amazon EC2",
                            "AWS Lambda",
                            "Amazon RDS"
                        ],
                        "correct_answer": "Amazon EC2",
                        "explanation": "Amazon EC2 (Elastic Compute Cloud) provides secure, resizable compute capacity in the cloud as virtual servers (instances)."
                    },
                    {
                        "id": "q2",
                        "type": "true_false",
                        "question": "Amazon Simple Storage Service (S3) stores data flatly as key-value objects inside buckets.",
                        "options": ["True", "False"],
                        "correct_answer": "True",
                        "explanation": "Amazon S3 is an object storage service that stores files as objects within containers called buckets."
                    },
                    {
                        "id": "q3",
                        "type": "mcq",
                        "question": "What is the primary role of AWS Identity and Access Management (IAM)?",
                        "options": [
                            "Monitoring network attack vectors",
                            "Securely managing access to AWS services, users, groups, and resource permissions",
                            "Encrypting static database storage files",
                            "Automating software builds"
                        ],
                        "correct_answer": "Securely managing access to AWS services, users, groups, and resource permissions",
                        "explanation": "AWS IAM allows you to specify who or what can access specific resources in your AWS account."
                    },
                    {
                        "id": "q4",
                        "type": "true_false",
                        "question": "Amazon S3 Standard storage is designed for 99.999999999% (11 nines) of data durability.",
                        "options": ["True", "False"],
                        "correct_answer": "True",
                        "explanation": "S3 is designed to deliver 99.999999999% durability by automatically replicating files across multiple physical devices in different availability zones."
                    },
                    {
                        "id": "q5",
                        "type": "mcq",
                        "question": "Which of the following is a fully-managed SQL relational database service in AWS?",
                        "options": [
                            "Amazon DynamoDB",
                            "Amazon RDS",
                            "Amazon ElastiCache",
                            "Amazon Redshift"
                        ],
                        "correct_answer": "Amazon RDS",
                        "explanation": "Amazon RDS (Relational Database Service) makes it easy to set up, operate, and scale SQL databases like MySQL, PostgreSQL, and Oracle in the cloud."
                    },
                    {
                        "id": "q6",
                        "type": "true_false",
                        "question": "A Virtual Private Cloud (VPC) lets you launch AWS resources into a virtual network that you define.",
                        "options": ["True", "False"],
                        "correct_answer": "True",
                        "explanation": "A VPC gives you complete control over your virtual networking environment, including selection of IP ranges, subnets, and route tables."
                    },
                    {
                        "id": "q7",
                        "type": "mcq",
                        "question": "What is the function of AWS CloudFront?",
                        "options": [
                            "Deploying firewall rules globally",
                            "A global Content Delivery Network (CDN) that caches data locally near endpoints to reduce latency",
                            "A dashboard to track active cloud billings",
                            "An automated load balancer"
                        ],
                        "correct_answer": "A global Content Delivery Network (CDN) that caches data locally near endpoints to reduce latency",
                        "explanation": "AWS CloudFront is a fast content delivery network service that securely delivers data, videos, applications, and APIs to customers globally with low latency."
                    },
                    {
                        "id": "q8",
                        "type": "short_answer",
                        "question": "Explain the difference between AWS Security Groups and Network Access Control Lists (NACLs).",
                        "options": [],
                        "correct_answer": "security groups are stateful, NACLs are stateless, instance level vs subnet level",
                        "explanation": "Security groups operate at the instance level and are stateful (returns are automatically allowed). NACLs operate at the subnet level and are stateless (explicit rules required for both directions)."
                    },
                    {
                        "id": "q9",
                        "type": "mcq",
                        "question": "What AWS service is a serverless event-driven compute engine that runs code in response to triggers?",
                        "options": [
                            "Amazon EC2",
                            "AWS Lambda",
                            "AWS Elastic Beanstalk",
                            "AWS CodeDeploy"
                        ],
                        "correct_answer": "AWS Lambda",
                        "explanation": "AWS Lambda lets you run code without provisioning or managing servers, charging only for the compute time you consume."
                    },
                    {
                        "id": "q10",
                        "type": "short_answer",
                        "question": "Describe the core concept of the AWS Shared Responsibility Model.",
                        "options": [],
                        "correct_answer": "security of the cloud, security in the cloud, shared responsibilities",
                        "explanation": "AWS is responsible for security 'of' the cloud (infrastructure, hardware, networking). The customer is responsible for security 'in' the cloud (data, OS, configurations, firewall rules)."
                    }
                ]

                q1_id = self.insert_document("quizzes", {
                    "material_id": m1_id,
                    "title": "Generative AI Fundamentals",
                    "questions": genai_questions,
                    "created_at": datetime.utcnow().isoformat()
                })

                q2_id = self.insert_document("quizzes", {
                    "material_id": m2_id,
                    "title": "AWS Cloud Essentials",
                    "questions": aws_questions,
                    "created_at": datetime.utcnow().isoformat()
                })

                self.insert_document("progress_reports", {
                    "employee_name": "Alice Developer",
                    "employee_email": "alice@company.com",
                    "quiz_id": q1_id,
                    "quiz_title": "Generative AI Fundamentals",
                    "score": 90.0,
                    "max_score": 100.0,
                    "percentage": 90.0,
                    "weak_topics": ["Hallucination risks"],
                    "strong_topics": ["Transformer models", "Prompt engineering"],
                    "completed": True,
                    "attempt_date": datetime.utcnow().isoformat()
                })
                self.insert_document("progress_reports", {
                    "employee_name": "Bob Cloudsmith",
                    "employee_email": "bob@company.com",
                    "quiz_id": q2_id,
                    "quiz_title": "AWS Cloud Essentials",
                    "score": 80.0,
                    "max_score": 100.0,
                    "percentage": 80.0,
                    "weak_topics": ["IAM Policies"],
                    "strong_topics": ["EC2 Computing", "VPC Networking"],
                    "completed": True,
                    "attempt_date": datetime.utcnow().isoformat()
                })
                self.insert_document("progress_reports", {
                    "employee_name": "Demo Employee",
                    "employee_email": "employee@company.com",
                    "quiz_id": q1_id,
                    "quiz_title": "Generative AI Fundamentals",
                    "score": 80.0,
                    "max_score": 100.0,
                    "percentage": 80.0,
                    "weak_topics": ["Hallucination risks"],
                    "strong_topics": ["Transformer models", "Prompt engineering"],
                    "completed": True,
                    "attempt_date": datetime.utcnow().isoformat()
                })
                self.insert_document("progress_reports", {
                    "employee_name": "Demo Employee",
                    "employee_email": "employee@company.com",
                    "quiz_id": q2_id,
                    "quiz_title": "AWS Cloud Essentials",
                    "score": 90.0,
                    "max_score": 100.0,
                    "percentage": 90.0,
                    "weak_topics": ["Security Group rules"],
                    "strong_topics": ["S3 Storage", "EC2 Computing"],
                    "completed": True,
                    "attempt_date": datetime.utcnow().isoformat()
                })
        except Exception as e:
            logger.error(f"Error seeding database: {e}")

    def get_collection(self, name: str):
        if self.use_mongo:
            return self.mongo_db[name]
        return name

    def _prepare_query(self, query: Dict[str, Any]) -> Dict[str, Any]:
        if not query:
            return {}
        q = query.copy()
        if "_id" in q:
            val = q["_id"]
            if isinstance(val, str) and len(val) == 24:
                try:
                    q["_id"] = ObjectId(val)
                except Exception:
                    pass
            elif isinstance(val, dict):
                for k, v in val.items():
                    if k == "$in" and isinstance(v, list):
                        new_list = []
                        for item in v:
                            if isinstance(item, str) and len(item) == 24:
                                try:
                                    new_list.append(ObjectId(item))
                                except Exception:
                                    new_list.append(item)
                            else:
                                new_list.append(item)
                        val[k] = new_list
        return q

    # Helper helper operations
    def insert_document(self, collection_name: str, document: Dict[str, Any]) -> str:
        if self.use_mongo:
            res = self.mongo_db[collection_name].insert_one(document)
            return str(res.inserted_id)
        else:
            return self.local_db.insert_one(collection_name, document)

    def find_documents(self, collection_name: str, query: Dict[str, Any] = None) -> List[Dict[str, Any]]:
        if self.use_mongo:
            mongo_query = self._prepare_query(query or {})
            cursor = self.mongo_db[collection_name].find(mongo_query)
            res = []
            for doc in cursor:
                doc["_id"] = str(doc["_id"])
                res.append(doc)
            return res
        else:
            return self.local_db.find(collection_name, query)

    def find_one_document(self, collection_name: str, query: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if self.use_mongo:
            mongo_query = self._prepare_query(query)
            doc = self.mongo_db[collection_name].find_one(mongo_query)
            if doc:
                doc["_id"] = str(doc["_id"])
            return doc
        else:
            return self.local_db.find_one(collection_name, query)

    def update_document(self, collection_name: str, query: Dict[str, Any], update: Dict[str, Any], upsert: bool = False) -> bool:
        if self.use_mongo:
            mongo_query = self._prepare_query(query)
            res = self.mongo_db[collection_name].update_one(mongo_query, update, upsert=upsert)
            return res.modified_count > 0 or (res.upserted_id is not None)
        else:
            return self.local_db.update_one(collection_name, query, update, upsert)

# Singleton DB Instance
db_manager = DatabaseManager()
