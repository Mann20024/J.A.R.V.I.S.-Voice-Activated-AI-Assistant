# skills/base_skill.py
# ============================================================
# BASE SKILL TEMPLATE
# All custom skills inherit from this class
# ============================================================

from abc import ABC, abstractmethod
from typing import Dict, Tuple


class BaseSkill(ABC):
    """
    Abstract base class for all JARVIS skills.
    
    To create a new skill:
    1. Create a new file in the skills/ folder
    2. Import and inherit from BaseSkill
    3. Implement the required methods
    4. Register your skill in main.py
    
    Example:
        class WeatherSkill(BaseSkill):
            def get_trigger_phrases(self):
                return ["weather", "temperature outside", "forecast"]
            
            def execute(self, user_text, params):
                # Your weather logic here
                return True, "It's partly cloudy, Sir."
    """
    
    @property
    @abstractmethod
    def name(self) -> str:
        """The skill's name (for logging)."""
        pass
    
    @property
    @abstractmethod  
    def description(self) -> str:
        """Brief description of what this skill does."""
        pass
    
    @abstractmethod
    def get_trigger_phrases(self) -> list:
        """
        Return list of phrases that activate this skill.
        
        These are checked against the user's command.
        Examples: ["open chrome", "launch browser", "start chrome"]
        """
        pass
    
    @abstractmethod
    def execute(self, user_text: str, params: Dict) -> Tuple[bool, str]:
        """
        Execute the skill.
        
        Args:
            user_text: The full transcribed command
            params: Any extracted parameters
            
        Returns:
            Tuple of (success: bool, result_message: str)
        """
        pass
    
    def can_handle(self, user_text: str) -> bool:
        """
        Check if this skill can handle the given command.
        
        Default implementation checks trigger phrases.
        Override for more sophisticated matching.
        
        Args:
            user_text: The transcribed command
            
        Returns:
            True if this skill should handle the command
        """
        user_text_lower = user_text.lower()
        return any(
            phrase.lower() in user_text_lower 
            for phrase in self.get_trigger_phrases()
        )