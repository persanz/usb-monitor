# USB Monitor

A project to monitor USB device connections/disconnections on macOS and Linux.

## Features
- Detect USB device insertions/removals
- Log device info (vendor, product, serial, etc.)
- Optional notifications
- Cross-platform (macOS / Linux)

## Project Structure
```
usb-monitor/
├── README.md
├── src/
│   ├── monitor.py          # Main monitoring script
│   ├── notify.py           # Notification handlers
│   └── utils.py            # Helper functions
├── config/
│   └── config.yaml         # Configuration
├── requirements.txt
└── run.sh                  # Launch script
```

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Run monitor
./run.sh
```

## Configuration

Edit `config/config.yaml`:
```yaml
monitor:
  interval: 2          # seconds between checks
  log_file: ./usb.log
  notify: true
  ignore:
    - "Apple Internal Keyboard"
    - "Apple T2 Controller"
```

## Platform Support

| Platform | Method |
|----------|--------|
| macOS    | `ioreg` / `system_profiler` |
| Linux    | `udev` / `lsusb` / `/sys/bus/usb` |

## License
MIT