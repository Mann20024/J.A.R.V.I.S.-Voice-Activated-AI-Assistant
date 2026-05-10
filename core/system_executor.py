# core/system_executor.py
# ============================================================
# SYSTEM EXECUTOR MODULE
# Safely executes system-level commands and tasks
# ============================================================

import logging
import os
import sys
import subprocess
import datetime
import psutil
from typing import Dict, Optional, Tuple

logger = logging.getLogger(__name__)

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config.settings import ALLOWED_APPLICATIONS


class SystemExecutor:
    """
    Executes system commands on behalf of JARVIS.
    
    Safety features:
    - Application whitelist (only allowed apps can be launched)
    - No arbitrary command execution (prevents accidents)
    - All actions are logged
    
    Available actions:
    - Launch applications
    - Get system info (CPU, RAM, disk, battery)
    - Get current time/date
    - Control volume
    - Open URLs in browser
    """
    
    def __init__(self):
        """Initialize the system executor."""
        # Get current Windows username for path substitution
        self.username = os.getenv('USERNAME', 'User')
        self.allowed_apps = self._prepare_app_paths()
        
        logger.info(f"SystemExecutor initialized")
        logger.info(f"Allowed applications: {list(self.allowed_apps.keys())}")
    
    def _prepare_app_paths(self) -> Dict[str, str]:
        """
        Prepare application paths by substituting username placeholders.
        
        Returns:
            Dict of app_name → executable_path
        """
        prepared = {}
        
        for app_name, path in ALLOWED_APPLICATIONS.items():
            # Replace {username} placeholder with actual username
            actual_path = path.format(username=self.username)
            prepared[app_name] = actual_path
        
        return prepared
    
    def execute_intent(self, intent: str, params: Dict) -> Tuple[bool, str]:
        """
        Execute a detected intent.
        
        This is the main method called by main.py.
        
        Args:
            intent: The intent type detected by LLMBrain
            params: Parameters for the intent
            
        Returns:
            Tuple of (success: bool, message: str)
        """
        logger.info(f"Executing intent: {intent} with params: {params}")
        
        intent_handlers = {
            "open_app":    self._handle_open_app,
            "system_info": self._handle_system_info,
            "get_datetime": self._handle_datetime,
            "web_search":  self._handle_web_search,
            "volume":      self._handle_volume,
            "open_url":    self._handle_open_url,      # ← ADD THIS LINE
            "conversation": self._handle_conversation,
        }
        
        handler = intent_handlers.get(intent, self._handle_unknown)
        
        try:
            return handler(params)
        except Exception as e:
            logger.error(f"Intent execution failed: {e}")
            return False, f"I encountered an error executing that command, Sir: {str(e)}"
    
    def _handle_open_app(self, params: Dict) -> Tuple[bool, str]:
        """
        Launch an application or open a website.

        Handles two types of entries in ALLOWED_APPLICATIONS:
        1. Normal path  : "notepad.exe" or full .exe path
        2. URL prefix   : "url:https://..." → opens in default browser
        """
        app_name = params.get("app_name", "").lower().strip()
        app_name = app_name.rstrip('?.!,').strip()

        if not app_name:
            return False, "No application name provided, Sir."

        logger.info(f"Attempting to launch: '{app_name}'")

        matched_app  = None
        matched_path = None

        # ── Round 1: Exact match ──────────────────────────────
        if app_name in self.allowed_apps:
            matched_app  = app_name
            matched_path = self.allowed_apps[app_name]

        # ── Round 2: Request is contained in allowed name ──────
        if not matched_app:
            for name, path in self.allowed_apps.items():
                if app_name == name:
                    matched_app  = name
                    matched_path = path
                    break

        # ── Round 3: Allowed name inside request ───────────────
        if not matched_app:
            for name, path in self.allowed_apps.items():
                if name in app_name:
                    matched_app  = name
                    matched_path = path
                    break

        # ── Round 4: Request inside allowed name ───────────────
        if not matched_app:
            for name, path in self.allowed_apps.items():
                if app_name in name:
                    matched_app  = name
                    matched_path = path
                    break

        # ── Round 5: Partial word match (first 4 chars) ────────
        if not matched_app and len(app_name) >= 4:
            for name, path in self.allowed_apps.items():
                if app_name[:4] in name or name[:4] in app_name:
                    matched_app  = name
                    matched_path = path
                    break

        if not matched_app:
            logger.warning(f"No match found for: '{app_name}'")
            return False, (
                f"I'm afraid '{app_name}' is not in my authorized "
                f"application list, Sir. You may add it to settings."
            )

        # ── Execute: URL or Desktop App ────────────────────────
        try:
            if matched_path.startswith("url:"):
                # This is a website — open in default browser
                import webbrowser
                url = matched_path[4:]   # Remove the "url:" prefix
                webbrowser.open(url)
                logger.info(f"✓ Opened URL: {url}")
                return True, f"Opening {matched_app}, Sir."

            else:
                # This is a desktop application
                actual_path = matched_path.format(username=self.username)
                subprocess.Popen(
                    actual_path,
                    shell=True,
                    creationflags=subprocess.DETACHED_PROCESS
                )
                logger.info(f"✓ Launched: {matched_app} ({actual_path})")
                return True, f"Launching {matched_app}, Sir."

        except Exception as e:
            logger.error(f"Failed to launch {matched_app}: {e}")
            return False, (
                f"I was unable to open {matched_app}, Sir. "
                f"Please verify the path in settings."
            )
    
    def _handle_system_info(self, params: Dict) -> Tuple[bool, str]:
        """
        Gather and return system performance information.
        
        Args:
            params: {"query": "cpu usage"}
            
        Returns:
            (success, system_info_string)
        """
        query = params.get("query", "").lower()
        
        try:
            info_parts = []
            
            # CPU
            if "cpu" in query or "processor" in query or "system" in query:
                cpu_percent = psutil.cpu_percent(interval=1)
                cpu_freq = psutil.cpu_freq()
                cores = psutil.cpu_count()
                freq_str = f" at {cpu_freq.current:.0f}MHz" if cpu_freq else ""
                info_parts.append(f"CPU: {cpu_percent}% usage, {cores} cores{freq_str}")
            
            # RAM/Memory
            if "ram" in query or "memory" in query or "system" in query:
                ram = psutil.virtual_memory()
                used_gb = ram.used / (1024**3)
                total_gb = ram.total / (1024**3)
                info_parts.append(f"RAM: {used_gb:.1f}GB of {total_gb:.1f}GB used ({ram.percent}%)")
            
            # Disk
            if "disk" in query or "storage" in query or "drive" in query:
                disk = psutil.disk_usage('C:\\')
                used_gb = disk.used / (1024**3)
                total_gb = disk.total / (1024**3)
                free_gb = disk.free / (1024**3)
                info_parts.append(f"C: Drive: {used_gb:.1f}GB used, {free_gb:.1f}GB free of {total_gb:.1f}GB")
            
            # Battery
            if "battery" in query or "power" in query:
                battery = psutil.sensors_battery()
                if battery:
                    status = "charging" if battery.power_plugged else "on battery"
                    info_parts.append(f"Battery: {battery.percent:.0f}% ({status})")
                else:
                    info_parts.append("No battery detected (desktop system)")
            
            # If no specific query, return all info
            if not info_parts:
                cpu_percent = psutil.cpu_percent(interval=1)
                ram = psutil.virtual_memory()
                info_parts = [
                    f"CPU: {cpu_percent}% usage",
                    f"RAM: {ram.percent}% used"
                ]
            
            info_string = ". ".join(info_parts)
            logger.info(f"System info gathered: {info_string}")
            return True, info_string
            
        except Exception as e:
            logger.error(f"System info error: {e}")
            return False, "I was unable to retrieve system information, Sir."
    
    def _handle_datetime(self, params: Dict) -> Tuple[bool, str]:
        """
        Return current date and time.
        
        Args:
            params: Not used
            
        Returns:
            (success, datetime_string)
        """
        now = datetime.datetime.now()
        
        # Format: "Monday, the 15th of January, 2025, at 3:47 PM"
        day_name = now.strftime("%A")
        
        # Add ordinal suffix to day (1st, 2nd, 3rd, etc.)
        day = now.day
        if 10 <= day % 100 <= 20:
            suffix = "th"
        else:
            suffix = {1: "st", 2: "nd", 3: "rd"}.get(day % 10, "th")
        
        month = now.strftime("%B")
        year = now.year
        time_str = now.strftime("%I:%M %p")  # 12-hour format
        
        datetime_string = (
            f"{day_name}, the {day}{suffix} of {month}, {year}, "
            f"at {time_str}"
        )
        
        return True, f"It is {datetime_string}, Sir"
    
    def _handle_web_search(self, params: Dict) -> Tuple[bool, str]:
        """
        Open a web search in the default browser.
        
        Args:
            params: {"query": "Python tutorials"}
            
        Returns:
            (success, message)
        """
        import webbrowser
        import urllib.parse
        
        query = params.get("query", "")
        
        if not query:
            return False, "No search query provided"
        
        # Use DuckDuckGo (privacy-focused, no API key needed)
        encoded_query = urllib.parse.quote(query)
        search_url = f"https://duckduckgo.com/?q={encoded_query}"
        
        webbrowser.open(search_url)
        logger.info(f"✓ Opened search for: {query}")
        
        return True, f"Opening a search for '{query}', Sir."
    
    def _handle_open_url(self, params: Dict) -> Tuple[bool, str]:
        """
        Open a specific URL directly in the default browser.

        Used for music playback, direct site navigation,
        and compound commands like "open YouTube Music and play X"

        Args:
            params: {
                "url":      "https://music.youtube.com/search?q=perfect",
                "app_name": "YouTube Music search for perfect"
            }

        Returns:
            (success, spoken_message)
        """
        import webbrowser

        url      = params.get("url", "")
        app_name = params.get("app_name", "the requested page")

        if not url:
            return False, "No URL provided, Sir."

        try:
            webbrowser.open(url)
            logger.info(f"✓ Opened URL: {url}")
            return True, f"Opening {app_name}, Sir."

        except Exception as e:
            logger.error(f"Failed to open URL {url}: {e}")
            return False, f"I was unable to open that, Sir."
    
    def _handle_volume(self, params: Dict) -> Tuple[bool, str]:
        """
        Control system volume.
        
        Args:
            params: {"action": "up"/"down"/"mute"}
            
        Returns:
            (success, message)
        """
        action = params.get("action", "")
        
        try:
            if action == "up":
                # Send volume up keypress
                subprocess.run([
                    "powershell", "-c",
                    "$wshell = New-Object -com wscript.shell; $wshell.SendKeys([char]175)"
                ], shell=True, capture_output=True)
                return True, "Increasing volume, Sir."
                
            elif action == "down":
                subprocess.run([
                    "powershell", "-c",
                    "$wshell = New-Object -com wscript.shell; $wshell.SendKeys([char]174)"
                ], shell=True, capture_output=True)
                return True, "Decreasing volume, Sir."
                
            elif action == "mute":
                subprocess.run([
                    "powershell", "-c",
                    "$wshell = New-Object -com wscript.shell; $wshell.SendKeys([char]173)"
                ], shell=True, capture_output=True)
                return True, "Audio muted, Sir."
            
            return False, "Unknown volume command"
            
        except Exception as e:
            logger.error(f"Volume control failed: {e}")
            return False, "Volume control failed, Sir."
    
    def _handle_conversation(self, params: Dict) -> Tuple[bool, str]:
        """Conversation intents don't need system execution."""
        return True, ""  # LLM response handles this
    
    def _handle_unknown(self, params: Dict) -> Tuple[bool, str]:
        """Handle unknown intents gracefully."""
        logger.warning(f"Unknown intent received with params: {params}")
        return False, "I'm not quite sure how to handle that request, Sir."