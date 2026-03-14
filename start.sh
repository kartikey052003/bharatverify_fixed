#!/bin/bash
# ─────────────────────────────────────────────────────────────────────────────
# BharatVerify — One-command startup script
# Run this from the project root:  bash start.sh
# ─────────────────────────────────────────────────────────────────────────────

set -e

CYAN="\033[0;36m"
GREEN="\033[0;32m"
YELLOW="\033[1;33m"
RED="\033[0;31m"
NC="\033[0m"

echo -e "${CYAN}"
echo "  ██████╗ ██╗  ██╗ █████╗ ██████╗  █████╗ ████████╗"
echo "  ██╔══██╗██║  ██║██╔══██╗██╔══██╗██╔══██╗╚══██╔══╝"
echo "  ██████╔╝███████║███████║██████╔╝███████║   ██║   "
echo "  ██╔══██╗██╔══██║██╔══██║██╔══██╗██╔══██║   ██║   "
echo "  ██████╔╝██║  ██║██║  ██║██║  ██║██║  ██║   ██║   "
echo "  ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═╝   ╚═╝   "
echo -e "${NC}"
echo -e "${GREEN}  Intelligent Document Processing — Apuni Sarkar${NC}"
echo ""

# ── Check prerequisites ───────────────────────────────────────────────────────
check_cmd() {
  if ! command -v "$1" &>/dev/null; then
    echo -e "${RED}✗ '$1' not found. Please install it first.${NC}"
    exit 1
  fi
}

check_cmd python3
check_cmd pip
check_cmd node
check_cmd npm

echo -e "${CYAN}[1/4]${NC} Setting up Python backend..."

# Create venv if not exists
if [ ! -d "venv" ]; then
  python3 -m venv venv
fi
source venv/bin/activate 2>/dev/null || source venv/Scripts/activate 2>/dev/null

pip install -q -r requirements.txt

# Copy .env if not exists
if [ ! -f ".env" ]; then
  cp .env.example .env
  echo -e "${YELLOW}  → .env created from .env.example (blockchain in offline mode)${NC}"
fi

# Create uploads dir
mkdir -p uploads

echo -e "${CYAN}[2/4]${NC} Setting up React frontend..."
cd frontend
npm install --silent
cd ..

echo -e "${CYAN}[3/4]${NC} Starting backend on http://localhost:8000 ..."
cd backend
uvicorn main:app --reload --port 8000 --host 0.0.0.0 &
BACKEND_PID=$!
cd ..

# Wait for backend to be ready
echo -n "  Waiting for backend"
for i in {1..20}; do
  sleep 1
  echo -n "."
  if curl -sf http://localhost:8000/api/health > /dev/null 2>&1; then
    echo -e " ${GREEN}ready!${NC}"
    break
  fi
done

echo -e "${CYAN}[4/4]${NC} Starting frontend on http://localhost:5173 ..."
cd frontend
npm run dev &
FRONTEND_PID=$!
cd ..

echo ""
echo -e "${GREEN}────────────────────────────────────────────────────${NC}"
echo -e "${GREEN}  ✓ BharatVerify is running!${NC}"
echo ""
echo -e "  Citizen Portal  →  ${CYAN}http://localhost:5173${NC}"
echo -e "  Officer Review  →  ${CYAN}http://localhost:5173${NC}  (Officer Review tab)"
echo -e "  API Docs        →  ${CYAN}http://localhost:8000/api/docs${NC}"
echo ""
echo -e "${YELLOW}  Blockchain: offline mode (full pipeline still works)${NC}"
echo -e "${YELLOW}  To enable blockchain: see README.md → Terminal 1 & 2${NC}"
echo -e "${GREEN}────────────────────────────────────────────────────${NC}"
echo ""
echo "  Press Ctrl+C to stop all services."
echo ""

# Graceful shutdown
trap "echo ''; echo 'Stopping...'; kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; exit 0" INT TERM

wait
