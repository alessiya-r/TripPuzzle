from datetime import time


def to_minutes(t: time) -> int:
    return t.hour * 60 + t.minute


def minutes_to_str(m: int) -> str:
    hours = m // 60    
    minutes = m % 60  
    return f"{hours:02d}:{minutes:02d}"
