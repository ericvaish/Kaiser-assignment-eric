#!/bin/bash
# OSRM Data Setup Script
# Run this script to download and preprocess OpenStreetMap data for routing

# Configuration - change these for your region
REGION="california"
DOWNLOAD_URL="https://download.geofabrik.de/north-america/us/${REGION}-latest.osm.pbf"
DATA_DIR="$(dirname "$0")"

echo "=== OSRM Data Setup ==="
echo "Region: ${REGION}"
echo "Data directory: ${DATA_DIR}"

# Step 1: Download OSM data
echo ""
echo "Step 1: Downloading OSM data..."
if [ ! -f "${DATA_DIR}/${REGION}-latest.osm.pbf" ]; then
    wget -O "${DATA_DIR}/${REGION}-latest.osm.pbf" "${DOWNLOAD_URL}"
else
    echo "Data file already exists, skipping download"
fi

# Step 2: Extract
echo ""
echo "Step 2: Extracting road network..."
docker run -t -v "${DATA_DIR}:/data" osrm/osrm-backend \
    osrm-extract -p /opt/car.lua /data/${REGION}-latest.osm.pbf

# Step 3: Partition
echo ""
echo "Step 3: Partitioning graph..."
docker run -t -v "${DATA_DIR}:/data" osrm/osrm-backend \
    osrm-partition /data/${REGION}-latest.osrm

# Step 4: Customize
echo ""
echo "Step 4: Customizing for routing..."
docker run -t -v "${DATA_DIR}:/data" osrm/osrm-backend \
    osrm-customize /data/${REGION}-latest.osrm

# Step 5: Create symlink for docker-compose
echo ""
echo "Step 5: Creating region.osrm symlink..."
cd "${DATA_DIR}"
ln -sf "${REGION}-latest.osrm" region.osrm
ln -sf "${REGION}-latest.osrm.cell_metrics" region.osrm.cell_metrics
ln -sf "${REGION}-latest.osrm.cells" region.osrm.cells
ln -sf "${REGION}-latest.osrm.datasource_names" region.osrm.datasource_names
ln -sf "${REGION}-latest.osrm.ebg" region.osrm.ebg
ln -sf "${REGION}-latest.osrm.ebg_nodes" region.osrm.ebg_nodes
ln -sf "${REGION}-latest.osrm.edges" region.osrm.edges
ln -sf "${REGION}-latest.osrm.enw" region.osrm.enw
ln -sf "${REGION}-latest.osrm.fileIndex" region.osrm.fileIndex
ln -sf "${REGION}-latest.osrm.geometry" region.osrm.geometry
ln -sf "${REGION}-latest.osrm.icd" region.osrm.icd
ln -sf "${REGION}-latest.osrm.maneuver_overrides" region.osrm.maneuver_overrides
ln -sf "${REGION}-latest.osrm.mldgr" region.osrm.mldgr
ln -sf "${REGION}-latest.osrm.names" region.osrm.names
ln -sf "${REGION}-latest.osrm.nbg_nodes" region.osrm.nbg_nodes
ln -sf "${REGION}-latest.osrm.partition" region.osrm.partition
ln -sf "${REGION}-latest.osrm.properties" region.osrm.properties
ln -sf "${REGION}-latest.osrm.ramIndex" region.osrm.ramIndex
ln -sf "${REGION}-latest.osrm.timestamp" region.osrm.timestamp
ln -sf "${REGION}-latest.osrm.tld" region.osrm.tld
ln -sf "${REGION}-latest.osrm.tls" region.osrm.tls
ln -sf "${REGION}-latest.osrm.turn_duration_penalties" region.osrm.turn_duration_penalties
ln -sf "${REGION}-latest.osrm.turn_penalties_index" region.osrm.turn_penalties_index
ln -sf "${REGION}-latest.osrm.turn_weight_penalties" region.osrm.turn_weight_penalties

echo ""
echo "=== Setup Complete ==="
echo "You can now start OSRM with: docker-compose --profile with-osrm up -d"
echo ""
echo "Test the routing service:"
echo "curl 'http://localhost:5000/route/v1/driving/-122.4194,37.7749;-122.4089,37.7851'"


