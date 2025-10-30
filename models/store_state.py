from dataclasses import dataclass, field
from typing import Optional, Dict,List,Set
from models.service import Service
from models.product import Product


@dataclass
class StoreState:
    open: bool = True
    services: Dict[str, Service] = field(default_factory=dict)
    open_reminder_waitlist: Set[str] = field(default_factory=set)
    products: Dict[str, Product] = field(default_factory=dict)
    
    