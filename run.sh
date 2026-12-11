#!/usr/bin/env bash
# USB Monitor - Run script

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

echo "🔌 USB Monitor"
echo "=============="

# Check Python
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 not found"
    exit 1
fi

echo "✅ Python: $(python3 --version)"

# Create logs directory
mkdir -p "$PROJECT_ROOT/logs"

# Install dependencies if needed
if [ -f "$PROJECT_ROOT/requirements.txt" ]; then
    echo "📦 Installing dependencies..."
    pip install -q -r "$PROJECT_ROOT/requirements.txt"
fi

# Generate default config if not exists
CONFIG_FILE="$PROJECT_ROOT/config/config.yaml"
if [ ! -f "$CONFIG_FILE" ]; then
    echo "⚙️  Generating default config..."
    python3 -c "
import sys
sys.path.insert(0, '$PROJECT_ROOT/config')
from config import Config
config = Config()
config.save('$CONFIG_FILE')
print(f'Config saved to $CONFIG_FILE')
"
fi

echo "🚀 Starting USB Monitor..."
echo "   Config: $CONFIG_FILE"
echo "   Logs: $PROJECT_ROOT/logs/usb.log"
echo ""
echo "Press Ctrl+C to stop"
echo ""

# Run monitor
cd "$PROJECT_ROOT"
exec python3 -m src.monitor