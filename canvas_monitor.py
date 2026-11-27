import os
import requests
import json
import re
import time
import hashlib
from datetime import datetime, timezone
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

def validate_output(data):
    if not isinstance(data, dict):
        raise ValueError("AI output must be a JSON object.")
    guide, quiz = data.get("study_guide"), data.get("quiz")
    def text(value):
        return isinstance(value, str) and bool(value.strip())
    if not isinstance(guide, list) or not 1 <= len(guide) <= 4 or not all(map(text, guide)):
        raise ValueError("Expected 1–4 non-empty study guide points.")
    if not isinstance(quiz, list) or len(quiz) != 3:
        raise ValueError("Expected exactly three quiz questions.")
    for i, q in enumerate(quiz, 1):
        if not isinstance(q, dict) or not text(q.get("question")) or not text(q.get("explanation")):
            raise ValueError(f"Question {i}: missing question or explanation.")
        options = q.get("options")
        if not isinstance(options, dict) or set(options) != set("ABCD") or not all(map(text, options.values())):
            raise ValueError(f"Question {i}: expected four options A–D.")
        if q.get("answer") not in options:
            raise ValueError(f"Question {i}: invalid answer key.")
    return data

def generate_study_guide_and_quiz(lecture_text: str, user_api_key: str = None, model: str = "openrouter/free"):
    """
    透過 OpenRouter 的自動免費路由器，免除手動調整模型和地區限制的問題。
    內置自動防崩潰與格式容錯。
    """
    started = time.perf_counter()
    metadata = {"timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "requested_model": model, "temperature": 0.1,
                "input_sha256": hashlib.sha256(lecture_text.encode()).hexdigest(),
                "input_characters": len(lecture_text), "app_version": "evaluation-1"}
    def finish(result):
        metadata["duration_seconds"] = round(time.perf_counter() - started, 3)
        result["metadata"] = metadata
        return result
    if not lecture_text.strip():
        return finish({"error": "Lecture text is empty."})
    active_key = user_api_key if user_api_key else os.environ.get("OPENROUTER_API_KEY")
    
    if not active_key:
        return finish({"error": "Missing OpenRouter API Key! Please enter it in the sidebar."})
        
    try:
        client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=active_key,
            timeout=90.0, max_retries=0,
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
            model=model, 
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
        
        metadata["returned_model"] = response.model
        raw_text = response.choices[0].message.content
        
        # 呼叫強大的 JSON 解析器
        parsed_data = validate_output(clean_and_parse_json(raw_text))
        return finish(parsed_data)
        
    except Exception as e:
        # Do not expose provider error details, which may contain credentials.
        return finish({"error": "Generation failed. Check the API key/model and connection, then retry. No example content was substituted.",
                       "error_type": type(e).__name__})

def send_push_notification(course_name: str, topic: str, webhook_url: str = None):
    if not webhook_url:
        print("📲 Notification: New Study Guide ready for " + course_name)
        return True
        
    payload = {
        "content": f"🚀 **[Canvas Alert]** New lecture notes for **{course_name}** are out!\n📝 Topic: *{topic}*\n👉 Open your Pre-Learn app to unlock your Duolingo-style daily learning path and test!"
    }
    try:
        response = requests.post(webhook_url, json=payload, timeout=10)
        response.raise_for_status()
        return True
    except Exception as e:
        print(f"Failed to send notification: {e}")
        return False
