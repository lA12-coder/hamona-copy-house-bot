from dataclasses import dataclass
@dataclass
class Service:
    name: str
    available: bool = True # manual toggle for now
    
    