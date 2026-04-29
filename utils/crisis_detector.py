import re
from config import config

class CrisisDetector:
    @staticmethod
    def detect(text: str) -> dict:
        text_lower = text.lower()
        matched = [kw for kw in config.CRISIS_KEYWORDS if kw in text_lower]
        
        severity = "low"
        if len(matched) >= 3:
            severity = "high"
        elif len(matched) >= 1:
            severity = "medium"
            
        return {
            "is_crisis": len(matched) > 0,
            "severity": severity,
            "matched_keywords": matched
        }
    
    @staticmethod
    def get_crisis_response() -> str:
        return """I hear you, and I'm really glad you reached out. What you're feeling matters deeply. 💙

Please know you're not alone. Reach out to these resources right now:

🇵🇰 Pakistan — Umang Helpline: 0317-4288665
🌍 International — 988 Suicide & Crisis Lifeline: call or text 988

Please talk to someone you trust or a professional today. You deserve support and care."""