"""Structured logging for SonicCert Coach."""
import logging
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

class StructuredLogger:
    """Structured logger with JSON output for production monitoring"""
    
    def __init__(self, name="soniccert", log_file=None, level="INFO"):
        self.logger = logging.getLogger(name)
        self.logger.setLevel(getattr(logging, level))
        self.name = name
        
        if not self.logger.handlers:
            formatter = logging.Formatter('%(message)s')

            # Console: only warnings and above (keeps interactive output clean)
            console_handler = logging.StreamHandler()
            console_handler.setFormatter(formatter)
            console_handler.setLevel(logging.WARNING)
            self.logger.addHandler(console_handler)

            # File: full detail for debugging
            if log_file:
                Path(log_file).parent.mkdir(parents=True, exist_ok=True)
                file_handler = logging.FileHandler(log_file)
                file_handler.setFormatter(formatter)
                file_handler.setLevel(getattr(logging, level))
                self.logger.addHandler(file_handler)

    def _log(self, level: int, event: str, extra_fields: Optional[Dict[str, Any]] = None):
        """Log with structured JSON format"""
        log_entry = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": logging.getLevelName(level),
            "logger": self.name,
            "event": event,
        }
        
        if extra_fields:
            log_entry.update(extra_fields)
        
        self.logger.log(level, json.dumps(log_entry))

    def info(self, event: str, **kwargs):
        """Log info level"""
        self._log(logging.INFO, event, kwargs if kwargs else None)

    def error(self, event: str, **kwargs):
        """Log error level"""
        self._log(logging.ERROR, event, kwargs if kwargs else None)

    def warning(self, event: str, **kwargs):
        """Log warning level"""
        self._log(logging.WARNING, event, kwargs if kwargs else None)

    def debug(self, event: str, **kwargs):
        """Log debug level"""
        self._log(logging.DEBUG, event, kwargs if kwargs else None)

    def critical(self, event: str, **kwargs):
        """Log critical level"""
        self._log(logging.CRITICAL, event, kwargs if kwargs else None)

def get_logger(name: str = "soniccert", level: str = "INFO") -> StructuredLogger:
    """
    Get a structured logger instance
    
    Args:
        name: Logger name (usually module name)
        level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
    
    Returns:
        StructuredLogger instance
    """
    log_dir = Path.home() / ".soniccerts" / "logs"
    log_file = log_dir / f"{name}.log"
    return StructuredLogger(name, log_file, level)
