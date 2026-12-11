#!/usr/bin/env python3
"""
USB Device Monitor
Cross-platform USB device connection/disconnection monitor.
Supports macOS (ioreg) and Linux (lsusb/udev).
"""

import sys
import time
import json
import subprocess
import platform
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Set, Optional
from dataclasses import dataclass, asdict
from threading import Thread, Event

# Add parent to path for config import
sys.path.insert(0, str(Path(__file__).parent.parent))
from config.config import Config


@dataclass
class USBDevice:
    """Represents a USB device."""
    bus: str
    device: str
    vendor_id: str
    product_id: str
    vendor_name: str = ""
    product_name: str = ""
    serial: str = ""
    speed: str = ""
    manufacturer: str = ""
    
    @property
    def unique_id(self) -> str:
        return f"{self.bus}:{self.device}:{self.vendor_id}:{self.product_id}"
    
    def to_dict(self) -> dict:
        return asdict(self)
    
    def __str__(self) -> str:
        return f"{self.vendor_name} {self.product_name} ({self.vendor_id}:{self.product_id})"


class USBMonitor:
    """Monitor USB device connections."""
    
    def __init__(self, config: Config):
        self.config = config
        self.logger = self._setup_logger()
        self.running = False
        self.stop_event = Event()
        self.known_devices: Dict[str, USBDevice] = {}
        self.callbacks: List[callable] = []
    
    def _setup_logger(self) -> logging.Logger:
        logger = logging.getLogger("usb_monitor")
        logger.setLevel(logging.INFO)
        
        # Console handler
        ch = logging.StreamHandler()
        ch.setLevel(logging.INFO)
        
        # File handler
        log_file = Path(self.config.monitor.log_file)
        log_file.parent.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(log_file)
        fh.setLevel(logging.INFO)
        
        # Formatter
        formatter = logging.Formatter(
            '%(asctime)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        ch.setFormatter(formatter)
        fh.setFormatter(formatter)
        
        logger.addHandler(ch)
        logger.addHandler(fh)
        logger.propagate = False
        
        return logger
    
    def add_callback(self, callback: callable):
        """Add a callback for device events."""
        self.callbacks.append(callback)
    
    def _notify(self, event: str, device: USBDevice):
        """Notify all callbacks of device event."""
        for cb in self.callbacks:
            try:
                cb(event, device)
            except Exception as e:
                self.logger.error(f"Callback error: {e}")
    
    def get_usb_devices(self) -> List[USBDevice]:
        """Get currently connected USB devices."""
        system = platform.system().lower()
        
        if system == "darwin":
            return self._get_macos_devices()
        elif system == "linux":
            return self._get_linux_devices()
        else:
            self.logger.warning(f"Unsupported platform: {system}")
            return []
    
    def _get_macos_devices(self) -> List[USBDevice]:
        """Get USB devices on macOS using ioreg."""
        devices = []
        try:
            # Use ioreg to get USB device tree
            result = subprocess.run(
                ["ioreg", "-p", "IOUSB", "-l", "-w", "0"],
                capture_output=True, text=True, timeout=10
            )
            
            if result.returncode != 0:
                self.logger.error(f"ioreg failed: {result.stderr}")
                return devices
            
            # Parse ioreg output
            lines = result.stdout.split('\n')
            current_device = {}
            
            for line in lines:
                line = line.strip()
                
                # New device entry
                if 'USB@' in line or 'USB2@' in line or 'USB3@' in line:
                    if current_device:
                        devices.append(self._parse_macos_device(current_device))
                    current_device = {'raw': line}
                
                # Parse key-value pairs
                if '=' in line and not line.startswith('+-'):
                    key, value = line.split('=', 1)
                    key = key.strip().strip('"')
                    value = value.strip().strip('"').rstrip(',')
                    current_device[key] = value
            
            # Don't forget last device
            if current_device:
                devices.append(self._parse_macos_device(current_device))
                
        except subprocess.TimeoutExpired:
            self.logger.error("ioreg timeout")
        except Exception as e:
            self.logger.error(f"macOS USB detection error: {e}")
        
        return devices
    
    def _parse_macos_device(self, data: dict) -> USBDevice:
        """Parse macOS device data into USBDevice."""
        return USBDevice(
            bus=data.get('location-id', data.get('location', 'unknown')),
            device=data.get('@', 'unknown'),
            vendor_id=data.get('idVendor', data.get('VendorID', 'unknown')),
            product_id=data.get('idProduct', data.get('ProductID', 'unknown')),
            vendor_name=data.get('USB Vendor Name', data.get('Manufacturer', '')),
            product_name=data.get('USB Product Name', data.get('Product', '')),
            serial=data.get('USB Serial Number', data.get('SerialNumber', '')),
            speed=data.get('Speed', ''),
            manufacturer=data.get('Manufacturer', '')
        )
    
    def _get_linux_devices(self) -> List[USBDevice]:
        """Get USB devices on Linux using lsusb."""
        devices = []
        try:
            # Use lsusb with verbose output
            result = subprocess.run(
                ["lsusb", "-v"],
                capture_output=True, text=True, timeout=10
            )
            
            if result.returncode != 0:
                # Fallback to simple lsusb
                result = subprocess.run(
                    ["lsusb"],
                    capture_output=True, text=True, timeout=5
                )
            
            if result.returncode == 0:
                devices = self._parse_linux_lsusb(result.stdout)
                
        except subprocess.TimeoutExpired:
            self.logger.error("lsusb timeout")
        except Exception as e:
            self.logger.error(f"Linux USB detection error: {e}")
        
        return devices
    
    def _parse_linux_lsusb(self, output: str) -> List[USBDevice]:
        """Parse lsusb output."""
        devices = []
        current = {}
        
        for line in output.split('\n'):
            line = line.strip()
            
            if not line:
                if current:
                    devices.append(self._parse_linux_device(current))
                    current = {}
                continue
            
            if line.startswith('Bus '):
                if current:
                    devices.append(self._parse_linux_device(current))
                parts = line.split()
                current['bus'] = parts[1]
                current['device'] = parts[3].rstrip(':')
            elif ':' in line and not line.startswith(' '):
                key, value = line.split(':', 1)
                current[key.strip()] = value.strip()
            elif line.startswith('  '):
                # Continuation
                key, value = line.strip().split(':', 1)
                current[key.strip()] = value.strip()
        
        if current:
            devices.append(self._parse_linux_device(current))
        
        return devices
    
    def _parse_linux_device(self, data: dict) -> USBDevice:
        """Parse Linux device data."""
        return USBDevice(
            bus=data.get('bus', 'unknown'),
            device=data.get('device', 'unknown'),
            vendor_id=data.get('idVendor', 'unknown').lstrip('0x'),
            product_id=data.get('idProduct', 'unknown').lstrip('0x'),
            vendor_name=data.get('Manufacturer', ''),
            product_name=data.get('Product', ''),
            serial=data.get('iSerial', ''),
            speed=data.get('Speed', ''),
            manufacturer=data.get('Manufacturer', '')
        )
    
    def check_changes(self) -> tuple[List[USBDevice], List[USBDevice]]:
        """Check for device changes. Returns (connected, disconnected)."""
        current_devices = {d.unique_id: d for d in self.get_usb_devices()}
        current_ids = set(current_devices.keys())
        known_ids = set(self.known_devices.keys())
        
        connected_ids = current_ids - known_ids
        disconnected_ids = known_ids - current_ids
        
        connected = [current_devices[id] for id in connected_ids]
        disconnected = [self.known_devices[id] for id in disconnected_ids]
        
        # Update known devices
        self.known_devices = current_devices
        
        return connected, disconnected
    
    def run(self):
        """Main monitoring loop."""
        self.running = True
        self.logger.info("USB Monitor started")
        
        # Initial scan
        self.known_devices = {d.unique_id: d for d in self.get_usb_devices()}
        self.logger.info(f"Initial scan: {len(self.known_devices)} devices found")
        
        for device in self.known_devices.values():
            self.logger.info(f"  Connected: {device}")
        
        while not self.stop_event.is_set():
            try:
                connected, disconnected = self.check_changes()
                
                for device in connected:
                    self.logger.info(f"USB CONNECTED: {device}")
                    self._notify("connected", device)
                
                for device in disconnected:
                    self.logger.info(f"USB DISCONNECTED: {device}")
                    self._notify("disconnected", device)
                
                # Wait for next check
                self.stop_event.wait(self.config.monitor.interval)
                
            except Exception as e:
                self.logger.error(f"Monitor loop error: {e}")
                time.sleep(self.config.monitor.interval)
        
        self.running = False
        self.logger.info("USB Monitor stopped")
    
    def start(self):
        """Start monitor in background thread."""
        if self.running:
            return
        self.stop_event.clear()
        self.thread = Thread(target=self.run, daemon=True)
        self.thread.start()
    
    def stop(self):
        """Stop monitor."""
        self.stop_event.set()
        if hasattr(self, 'thread'):
            self.thread.join(timeout=5)


def main():
    """Main entry point."""
    config = Config.load()
    monitor = USBMonitor(config)
    
    # Add notification callback
    def notify(event: str, device: USBDevice):
        if config.monitor.notify:
            # Could integrate with notify-send, osascript, etc.
            pass
    
    monitor.add_callback(notify)
    
    try:
        monitor.run()
    except KeyboardInterrupt:
        monitor.stop()
        print("\nMonitor stopped by user")


if __name__ == "__main__":
    main()