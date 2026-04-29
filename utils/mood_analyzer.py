import re
from config import config

class MoodAnalyzer:
    @staticmethod
    def analyze(text: str) -> str | None:
        text_lower = text.lower()
        
        for mood, pattern in config.MOOD_PATTERNS.items():
            if re.search(pattern, text_lower):
                return mood
        return None
    
    @staticmethod
    def get_mood_color(mood: str) -> str:
        colors = {
            'Happy': '#10b981',
            'Sad': '#6366f1',
            'Anxious': '#f59e0b',
            'Angry': '#ef4444',
            'Tired': '#8b5cf6',
            'Lonely': '#64748b'
        }
        return colors.get(mood, '#64748b')