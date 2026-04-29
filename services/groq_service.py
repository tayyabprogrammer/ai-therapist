import os
from groq import Groq
from config import config
import json

class GroqService:
    def __init__(self):
        # Groq client initialize karein
        self.client = Groq(api_key=config.GROQ_API_KEY)
    
    async def generate_response(self, system_prompt: str, history: list, user_message: str) -> str:
        """Groq API ke zariye therapy response generate karein""" 
        try:
            # Messages array banayein (System prompt + History + User message) [cite: 15, 16]
            messages = [
                {"role": "system", "content": system_prompt},
                *history,
                {"role": "user", "content": user_message}
            ]
            
            completion = self.client.chat.completions.create(
                model=config.MODEL_NAME,
                messages=messages,
                temperature=0.7,
                max_tokens=1024
            )
            return completion.choices[0].message.content 
            
        except Exception as e:
            print(f"Groq API error: {e}") 
            return "I'm sorry, I'm having trouble responding right now. Please try again."
    
    async def generate_summary(self, messages: list) -> str:
        """Session ki summary banayein""" 
        prompt = f"Summarize this therapy session in 3-4 sentences: {json.dumps([{'role': m.role, 'content': m.content} for m in messages[-20:]])}" 
        
        try:
            completion = self.client.chat.completions.create(
                model=config.MODEL_NAME,
                messages=[{"role": "user", "content": prompt}]
            )
            return completion.choices[0].message.content 
        except:
            return "Session completed. Continue practicing the techniques." 