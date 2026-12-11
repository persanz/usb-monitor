"""
Configuration for USB Monitor
"""

import os
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Optional
import yaml


@dataclass
class MonitorConfig:
    interval: int = 2
    log_file: str = "./logs/usb.log"
    notify: bool = True
    ignore: List[str] = field(default_factory=list)


@dataclass
class Config:
    monitor: MonitorConfig = field(default_factory=MonitorConfig)
    
    @classmethod
    def load(cls, config_path: Optional[str] = None) -> 'Config':
        if config_path is None:
            config_path = Path(__file__).parent / "config.yaml"
        
        if Path(config_path).exists():
            with open(config_path) as f:
                data = yaml.safe_load(f) or {}
            return cls(
                monitor=MonitorConfig(**data.get('monitor', {}))
            )
        return cls()
    
    def save(self, config_path: Optional[str] = None):
        if config_path is None:
            config_path = Path(__file__).parent / "config.yaml"
        
        data = {
            'monitor': {
                'interval': self.monitor.interval,
                'log_file': self.monitor.log_file,
                'notify': self.monitor.notify,
                'ignore': self.monitor.ignore
            }
        }
        
        Path(config_path).parent.mkdir(parents=True, exist_ok=True)
        with open(config_path, 'w') as f:
            yaml.dump(data, f, default_flow_style=False)


if __name__ == "__main__":
    # Generate default config
    config = Config()
    config.save()
    print(f"Default config saved to {Path(__file__).parent / 'config.yaml'}")