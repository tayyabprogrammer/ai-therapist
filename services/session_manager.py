from models.session import Session, Phase, Message
from services.prompt_engine import PromptEngine
from utils.crisis_detector import CrisisDetector
from utils.mood_analyzer import MoodAnalyzer
from services.groq_service import GroqService
import json
from datetime import datetime

class SessionManager:
    def __init__(self):
        self.gemini = GroqService()
        self.crisis = CrisisDetector()
        self.mood = MoodAnalyzer()
        self.techniques_db = self._load_techniques()
        self.sessions = {}
    
    def _load_techniques(self):
        try:
            with open('data/techniques.json', 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading techniques: {e}")
            return {}
    
    def get_or_create_session(self, user_id: str) -> Session:
        """Get active session or create new"""
        # Check for active session
        for sid, session in self.sessions.items():
            if session.user_id == user_id and session.phase != Phase.CLOSED.value:
                print(f"DEBUG: Found existing session {sid}")
                return session
        
        # Count closed sessions
        closed_count = sum(
            1 for s in self.sessions.values() 
            if s.user_id == user_id and s.phase == Phase.CLOSED.value
        )
        
        # Create new session
        new_session = Session(
            user_id=user_id,
            session_number=closed_count + 1,
            phase=Phase.INTAKE.value if closed_count == 0 else Phase.CHECKIN.value
        )
        
        session_id = f"{user_id}_{new_session.session_number}"
        self.sessions[session_id] = new_session
        
        print(f"DEBUG: Created new session {session_id}")
        print(f"DEBUG: All sessions: {list(self.sessions.keys())}")
        
        return new_session
    
    async def process_message(self, session_id: str, message: str) -> dict:
        """Process user message and return AI response"""
        print(f"DEBUG PROCESS: Looking for session {session_id}")
        print(f"DEBUG PROCESS: Available: {list(self.sessions.keys())}")
        
        session = self.sessions.get(session_id)
        if not session:
            return {"error": f"Session {session_id} not found"}
        
        # Crisis detection
        crisis_result = self.crisis.detect(message)
        if crisis_result["is_crisis"]:
            session.crisis_detected = True
            return {
                "reply": self.crisis.get_crisis_response(),
                "is_crisis": True,
                "session": session.dict(),
                "phase": session.phase,
                "detected_mood": session.detected_mood
            }
        
        # Mood detection
        detected_mood = self.mood.analyze(message)
        if detected_mood:
            session.detected_mood = detected_mood
        
        # Save user message
        user_msg = Message(
            role="user",
            content=message,
            phase=session.phase
        )
        session.messages.append(user_msg)
        
        # Build prompt and history
        try:
            system_prompt = PromptEngine.get_prompt_for_phase(session, self.techniques_db)
            history = self._build_history(session)
        except Exception as e:
            print(f"DEBUG: Prompt build error: {e}")
            system_prompt = PromptEngine.build_intake_prompt()
            history = []
        
        # Get AI response
        try:
            ai_response = await self.gemini.generate_response(system_prompt, history, message)
            print(f"DEBUG: AI response received: {ai_response[:100]}...")
        except Exception as e:
            print(f"DEBUG: AI error: {e}")
            ai_response = "I'm sorry, I'm having trouble responding right now. Please try again."
        
        # Check phase advance
        try:
            phase_advance = self._check_phase_advance(session, ai_response, message)
            if phase_advance:
                session.phase = phase_advance.value if isinstance(phase_advance, Phase) else str(phase_advance)
                print(f"DEBUG: Phase advanced to {session.phase}")
        except Exception as e:
            print(f"DEBUG: Phase advance error: {e}")
        
        # Save AI message
        ai_msg = Message(
            role="assistant",
            content=ai_response,
            phase=session.phase,
            technique_context=session.main_session.technique_used
        )
        session.messages.append(ai_msg)
        
        # Update timestamp
        session.updated_at = datetime.now().isoformat()
        
        # Return serializable response
        return {
            "success": True,
            "reply": ai_response,
            "session": session.dict(),
            "phase": session.phase,
            "detected_mood": detected_mood,
            "is_crisis": False
        }
    
    def _build_history(self, session: Session) -> list:
        """Build Groq-compatible history"""
        # Sirf current phase ke messages nikalna [cite: 100]
        phase_messages = [m for m in session.messages if m.phase == session.phase]
        recent = phase_messages[-15:] if len(phase_messages) > 15 else phase_messages
        
        history = []
        for msg in recent[:-1] if len(recent) > 1 else recent:
            history.append({
                # Groq mein role 'assistant' hota hai 'model' nahi
                "role": "assistant" if msg.role == "assistant" else "user",
                # 'parts' ki list ki bajaye direct content string deni hai
                "content": msg.content
            })
        return history
    
    def _check_phase_advance(self, session: Session, ai_response: str, user_message: str):
        """Determine if session should advance to next phase"""
        phase_msgs = [m for m in session.messages if m.phase == session.phase]
        msg_count = len(phase_msgs)
        
        ai_lower = ai_response.lower() if ai_response else ""
        user_lower = user_message.lower() if user_message else ""
        
        current_phase = session.phase if isinstance(session.phase, str) else session.phase.value
        
        # Intake → Checkin
        if current_phase == Phase.INTAKE.value and msg_count > 10:
            if any(kw in ai_lower for kw in ["next session", "let's begin", "ready to start"]):
                session.intake.completed = True
                return Phase.CHECKIN
        
        # Checkin → Main
        if current_phase == Phase.CHECKIN.value and msg_count > 6:
            if any(kw in ai_lower for kw in ["work on", "technique", "let's start", "exercise"]):
                session.checkin.completed = True
                return Phase.MAIN
        
        # Main → Wrapup
        if current_phase == Phase.MAIN.value and msg_count > 12:
            if any(kw in ai_lower for kw in ["homework", "practice", "wrap up", "close", "done for today"]):
                session.main_session.completed = True
                return Phase.WRAPUP
        
        # Wrapup → Closed
        if current_phase == Phase.WRAPUP.value and msg_count > 5:
            if any(kw in ai_lower for kw in ["take care", "see you", "goodbye", "well done"]):
                session.wrapup.completed = True
                return Phase.CLOSED
        
        return None
    
    async def close_session(self, session_id: str) -> dict:
        """Manually close session and generate summary"""
        session = self.sessions.get(session_id)
        if not session:
            return {"error": "Session not found"}
        
        # Generate summary
        try:
            summary = await self.gemini.generate_summary(session.messages)
        except Exception as e:
            print(f"DEBUG: Summary error: {e}")
            summary = "Session completed. Continue practicing the techniques we discussed."
        
        session.wrapup.session_summary = summary
        session.wrapup.completed = True
        session.phase = Phase.CLOSED.value
        session.updated_at = datetime.now().isoformat()
        
        return {
            "success": True,
            "summary": summary,
            "session": session.dict()
        }