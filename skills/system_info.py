# skills/system_info.py
# ============================================================
# SYSTEM INFO SKILL
# Example of a complete, working skill implementation
# ============================================================

import psutil
import platform
import datetime
from typing import Dict, Tuple

from skills.base_skill import BaseSkill


class SystemInfoSkill(BaseSkill):
    """
    Provides detailed system information.
    
    This is a good example skill to study before creating your own.
    """
    
    @property
    def name(self) -> str:
        return "SystemInfo"
    
    @property
    def description(self) -> str:
        return "Reports CPU, RAM, disk usage, and other system metrics"
    
    def get_trigger_phrases(self) -> list:
        return [
            "system status", "system info", "system report",
            "how is the system", "system performance",
            "cpu usage", "ram usage", "memory usage",
            "disk space", "disk usage", "storage",
            "battery level", "battery status",
            "computer specs"
        ]
    
    def execute(self, user_text: str, params: Dict) -> Tuple[bool, str]:
        """
        Generate a comprehensive system status report.
        
        Args:
            user_text: The user's command
            params: Not used for this skill
            
        Returns:
            (success, formatted_report)
        """
        try:
            report_parts = []
            
            # CPU Information
            cpu_percent = psutil.cpu_percent(interval=1)
            cpu_count = psutil.cpu_count()
            try:
                cpu_freq = psutil.cpu_freq()
                freq_info = f" running at {cpu_freq.current:.0f}MHz" if cpu_freq else ""
            except Exception:
                freq_info = ""
            
            report_parts.append(
                f"CPU utilization is at {cpu_percent} percent "
                f"across {cpu_count} cores{freq_info}"
            )
            
            # Memory Information
            ram = psutil.virtual_memory()
            used_gb = ram.used / (1024 ** 3)
            total_gb = ram.total / (1024 ** 3)
            report_parts.append(
                f"Memory usage is at {ram.percent} percent, "
                f"with {used_gb:.1f} gigabytes used of {total_gb:.1f} total"
            )
            
            # Disk Information
            try:
                disk = psutil.disk_usage('C:\\')
                free_gb = disk.free / (1024 ** 3)
                total_disk_gb = disk.total / (1024 ** 3)
                report_parts.append(
                    f"The system drive has {free_gb:.1f} gigabytes free "
                    f"of {total_disk_gb:.1f} total"
                )
            except Exception:
                pass
            
            # Battery (if available)
            try:
                battery = psutil.sensors_battery()
                if battery:
                    charging = "charging" if battery.power_plugged else "discharging"
                    report_parts.append(
                        f"Battery is at {battery.percent:.0f} percent and {charging}"
                    )
            except Exception:
                pass
            
            # Compile the report
            if len(report_parts) == 0:
                return False, "Unable to gather system information, Sir."
            
            report = ". ".join(report_parts) + "."
            return True, report
            
        except Exception as e:
            return False, f"System diagnostics encountered an error, Sir: {str(e)}"