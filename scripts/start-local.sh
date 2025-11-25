#!/bin/bash
# Local development startup script

set -e

echo "=== Healthcare Scheduler Local Development ==="
echo ""

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    echo "Error: Docker is not running. Please start Docker first."
    exit 1
fi

# Start infrastructure services
echo "1. Starting infrastructure services (PostgreSQL, Redis, MLflow)..."
docker-compose up -d postgres redis mlflow

# Wait for services to be healthy
echo ""
echo "2. Waiting for services to be ready..."
sleep 5

# Check if database is ready
until docker-compose exec -T postgres pg_isready -U admin -d scheduler > /dev/null 2>&1; do
    echo "   Waiting for PostgreSQL..."
    sleep 2
done
echo "   ✓ PostgreSQL is ready"

# Check if Redis is ready
until docker-compose exec -T redis redis-cli ping > /dev/null 2>&1; do
    echo "   Waiting for Redis..."
    sleep 2
done
echo "   ✓ Redis is ready"

# Start backend
echo ""
echo "3. Starting backend services..."
docker-compose up -d backend celery-worker

# Wait for backend
echo ""
echo "4. Waiting for backend to be ready..."
sleep 5

# Seed database with demo data
echo ""
echo "5. Seeding database with demo data..."
docker-compose exec -T backend python -m app.seed_data || echo "   (Seed skipped - data may already exist)"

# Start frontend
echo ""
echo "6. Starting frontend..."
docker-compose up -d frontend

echo ""
echo "=== All Services Started ==="
echo ""
echo "Service URLs:"
echo "  - Frontend:     http://localhost:3000"
echo "  - Backend API:  http://localhost:8000"
echo "  - API Docs:     http://localhost:8000/docs"
echo "  - MLflow:       http://localhost:5001"
echo ""
echo "To view logs: docker-compose logs -f"
echo "To stop all:  docker-compose down"
echo ""
echo "Note: OSRM routing service is optional."
echo "      Run './osrm-data/setup.sh' first, then:"
echo "      docker-compose --profile with-osrm up -d osrm"


