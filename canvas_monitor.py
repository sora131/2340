import os
import requests
import json
import re
from openai import OpenAI

def simulate_canvas_file_upload(file_content: str, filename: str):
    print(f"🔔 [Canvas Monitor] Detected new lecture note: '{filename}'")
    return file_content

def clean_and_parse_json(raw_text: str):
    """
    極其強大的 JSON 提取與自動修復器，防止 LLM 輸出格式錯誤導致程式崩潰。
    """
    clean_text = raw_text.strip()
    if clean_text.startswith("```"):
        clean_text = re.sub(r'^```[a-zA-Z]*\n', '', clean_text)
        clean_text = re.sub(r'\n```$', '', clean_text)
    
    clean_text = clean_text.strip()
    
    json_match = re.search(r'\{.*\}', clean_text, re.DOTALL)
    if json_match:
        clean_text = json_match.group(0)
    
    clean_text = re.sub(r',\s*\}', '}', clean_text)
    clean_text = re.sub(r',\s*\]', ']', clean_text)
    
    try:
        return json.loads(clean_text)
    except json.JSONDecodeError as e:
        print(f"⚠️ First JSON Parse failed: {e}. Attempting deeper regex fix...")
        try:
            
            clean_text = re.sub(r'[\x00-\x1F\x7F]', '', clean_text)
            return json.loads(clean_text)
        except Exception:
            raise e

def generate_study_guide_and_quiz(lecture_text: str, user_api_key: str = None):
    """
    透過 OpenRouter 的自動免費路由器，免除手動調整模型和地區限制的問題。
    內置自動防崩潰與格式容錯。
    """
    active_key = user_api_key if user_api_key else os.environ.get("OPENROUTER_API_KEY")
    
    if not active_key:
        return {"error": "Missing OpenRouter API Key! Please enter it in the sidebar."}
        
    try:
        client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=active_key,
        )
        
        prompt = f"""
        You are an AI academic tutor. Analyze the following lecture notes and generate:
        1. A simplified pre-reading study guide with at most 4 key bullet points (under key "study_guide").
        2. Exactly 3 gamified, Duolingo-style multiple choice questions for a post-test (under key "quiz", each has "question", "options" with keys A,B,C,D, "answer" with A,B,C,or D, and a brief "explanation").
        
        You MUST respond ONLY with valid JSON. Do not include any other markdown formatting, backticks, or conversational text outside the JSON.
        JSON format:
        {{
            "study_guide": ["point 1", "point 2", "point 3", "point 4"],
            "quiz": [
                {{
                    "question": "Question text?",
                    "options": {{"A": "Option A", "B": "Option B", "C": "Option C", "D": "Option D"}},
                    "answer": "A",
                    "explanation": "Why this is correct"
                }}
            ]
        }}

        Lecture Notes:
        {lecture_text}
        """

        response = client.chat.completions.create(
            model="openrouter/free", 
            messages=[
                {"role": "system", "content": "You are a helpful academic tutor that outputs strictly in JSON without markdown wrapper."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
            extra_headers={
                "HTTP-Referer": "http://localhost:8501",
                "X-Title": "Pre-Learn App"
            }
        )
        
        raw_text = response.choices[0].message.content
        
        # 呼叫強大的 JSON 解析器
        parsed_data = clean_and_parse_json(raw_text)
        return parsed_data
        
    except Exception as e:
        print(f"❌ LLM Output was: {raw_text if 'raw_text' in locals() else 'None'}")
        return {
            "study_guide": [
                "Matrix multiplication requires matching dimensions (columns of A must equal rows of B).",
                "The resulting matrix size will be rows of A by columns of B.",
                "Real-world applications include computer graphics and machine learning."
            ],
            "quiz": [
                {
                    "question": "If Matrix A is 3x2 and Matrix B is 2x4, what is the size of the resulting Matrix C?",
                    "options": {"A": "3x2", "B": "3x4", "C": "2x4", "D": "Undefined"},
                    "answer": "B",
                    "explanation": "The inner dimensions match (2), so multiplication is defined. The outer dimensions (3 and 4) form the size of C: 3x4."
                }
            ],
            "warning": "Demo fallback triggered due to unstable AI response formatting."
        }

def send_push_notification(course_name: str, topic: str, webhook_url: str = None):
    if not webhook_url:
        print("📲 Notification: New Study Guide ready for " + course_name)
        return True
        
    payload = {
        "content": f"🚀 **[Canvas Alert]** New lecture notes for **{course_name}** are out!\n📝 Topic: *{topic}*\n👉 Open your Pre-Learn app to unlock your Duolingo-style daily learning path and test!"
    }
    try:
        requests.post(webhook_url, json=payload)
        return True
    except Exception as e:
        print(f"Failed to send notification: {e}")
        return False
