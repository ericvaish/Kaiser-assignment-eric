import React, { useState, useEffect } from 'react';
import { MapContainer, TileLayer, Marker, Popup, Polyline } from 'react-leaflet';
import L from 'leaflet';
import { format } from 'date-fns';
import { api } from './services/api';

// Fix for default marker icons in React-Leaflet
delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png',
  iconUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png',
  shadowUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png',
});

// Custom marker icons
const createNumberedIcon = (number, isDepot = false) => {
  return L.divIcon({
    className: 'custom-marker',
    html: `<div class="marker-icon ${isDepot ? 'depot' : ''}">${isDepot ? '⌂' : number}</div>`,
    iconSize: [30, 30],
    iconAnchor: [15, 15],
  });
};

// Route colors for different providers
const ROUTE_COLORS = [
  '#2d5a4a', '#c17f59', '#8b7355', '#4a8c6f', 
  '#d4a853', '#6b5b95', '#88b04b', '#f7786b'
];

function App() {
  // State
  const [selectedDate, setSelectedDate] = useState(format(new Date(), 'yyyy-MM-dd'));
  const [schedule, setSchedule] = useState(null);
  const [providers, setProviders] = useState([]);
  const [selectedProvider, setSelectedProvider] = useState(null);
  const [loading, setLoading] = useState(false);
  const [optimizing, setOptimizing] = useState(false);

  // Map center (San Francisco Bay Area as default)
  const [mapCenter, setMapCenter] = useState([37.7749, -122.4194]);

  // Fetch providers on mount
  useEffect(() => {
    fetchProviders();
  }, []);

  // Fetch schedule when date changes
  useEffect(() => {
    fetchSchedule();
  }, [selectedDate]);

  const fetchProviders = async () => {
    try {
      const data = await api.getProviders();
      setProviders(data);
    } catch (error) {
      console.error('Failed to fetch providers:', error);
    }
  };

  const fetchSchedule = async () => {
    setLoading(true);
    try {
      const data = await api.getSchedule(selectedDate);
      setSchedule(data);
      
      // Center map on first provider's first stop
      if (data.routes && data.routes.length > 0) {
        const firstRoute = data.routes[0];
        if (firstRoute.stops && firstRoute.stops.length > 0) {
          // In real app, we'd get coordinates from the API
          // For demo, keeping default center
        }
      }
    } catch (error) {
      console.error('Failed to fetch schedule:', error);
      setSchedule({ routes: [], unassigned_count: 0, date: selectedDate });
    } finally {
      setLoading(false);
    }
  };

  const handleOptimize = async () => {
    setOptimizing(true);
    try {
      await api.generateSchedule(selectedDate);
      // Wait a bit for the optimization to complete
      setTimeout(() => {
        fetchSchedule();
        setOptimizing(false);
      }, 3000);
    } catch (error) {
      console.error('Failed to optimize:', error);
      setOptimizing(false);
    }
  };

  const getProviderRoute = () => {
    if (!schedule || !selectedProvider) return null;
    return schedule.routes.find(r => r.provider_id === selectedProvider);
  };

  const totalEncounters = schedule?.routes?.reduce((sum, r) => sum + r.total_encounters, 0) || 0;
  const activeProviders = schedule?.routes?.filter(r => r.total_encounters > 0).length || 0;

  return (
    <div className="app-container">
      {/* Header */}
      <header className="header">
        <h1>🏥 Healthcare Scheduler</h1>
        <nav className="header-nav">
          <a href="#" className="active">Schedule</a>
          <a href="#">Providers</a>
          <a href="#">Patients</a>
          <a href="#">Analytics</a>
        </nav>
      </header>

      {/* Main Content */}
      <main className="main-content">
        {/* Sidebar */}
        <aside className="sidebar">
          {/* Date Selection */}
          <div className="card">
            <div className="card-header">
              <h2>📅 Schedule Date</h2>
            </div>
            <div className="card-body">
              <div className="date-picker">
                <input
                  type="date"
                  value={selectedDate}
                  onChange={(e) => setSelectedDate(e.target.value)}
                />
                <button 
                  className="btn btn-primary" 
                  onClick={handleOptimize}
                  disabled={optimizing}
                >
                  {optimizing ? 'Optimizing...' : '⚡ Optimize'}
                </button>
              </div>
            </div>
          </div>

          {/* Metrics */}
          <div className="card">
            <div className="card-header">
              <h2>📊 Today's Metrics</h2>
            </div>
            <div className="card-body">
              <div className="metrics-grid">
                <div className="metric-card">
                  <div className="value">{totalEncounters}</div>
                  <div className="label">Total Encounters</div>
                </div>
                <div className="metric-card">
                  <div className="value">{activeProviders}</div>
                  <div className="label">Active Providers</div>
                </div>
                <div className="metric-card">
                  <div className="value">{schedule?.unassigned_count || 0}</div>
                  <div className="label">Unassigned</div>
                </div>
                <div className="metric-card">
                  <div className="value">
                    {activeProviders > 0 ? (totalEncounters / activeProviders).toFixed(1) : 0}
                  </div>
                  <div className="label">Avg per Provider</div>
                </div>
              </div>
            </div>
          </div>

          {/* Provider List */}
          <div className="card">
            <div className="card-header">
              <h2>👤 Providers</h2>
            </div>
            <div className="card-body">
              {loading ? (
                <div className="loading">Loading schedule</div>
              ) : (
                <div className="provider-list">
                  {schedule?.routes?.map((route, index) => (
                    <div
                      key={route.provider_id}
                      className={`provider-item ${selectedProvider === route.provider_id ? 'selected' : ''}`}
                      onClick={() => setSelectedProvider(
                        selectedProvider === route.provider_id ? null : route.provider_id
                      )}
                      style={{ borderLeftColor: ROUTE_COLORS[index % ROUTE_COLORS.length], borderLeftWidth: 3 }}
                    >
                      <div className="name">{route.provider_name}</div>
                      <div className="stats">
                        <span>{route.total_encounters} encounters</span>
                      </div>
                    </div>
                  ))}
                  {(!schedule?.routes || schedule.routes.length === 0) && (
                    <div className="empty-state">
                      <p>No routes scheduled</p>
                      <p>Click Optimize to generate schedule</p>
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>

          {/* Selected Provider Route */}
          {selectedProvider && (
            <div className="card">
              <div className="card-header">
                <h2>🗺️ Route Details</h2>
              </div>
              <div className="card-body">
                <div className="route-list">
                  {getProviderRoute()?.stops.map((stop, index) => (
                    <div key={stop.encounter_id} className="route-stop">
                      <div className="stop-order">{index + 1}</div>
                      <div className="stop-details">
                        <div className="time">{stop.scheduled_time || 'TBD'}</div>
                        <div className="patient-name">{stop.patient_name}</div>
                        <div className="encounter-type">{stop.encounter_type}</div>
                        <div className="duration">{stop.estimated_duration_mins} min</div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </aside>

        {/* Map */}
        <div className="map-container">
          <MapContainer
            center={mapCenter}
            zoom={11}
            style={{ height: '100%', width: '100%' }}
          >
            <TileLayer
              attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
              url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            />
            
            {/* Demo markers - in real app, coordinates come from API */}
            {schedule?.routes?.map((route, routeIndex) => {
              const color = ROUTE_COLORS[routeIndex % ROUTE_COLORS.length];
              
              // Generate demo coordinates around SF
              const baseCoords = [37.7749, -122.4194];
              const routeCoords = route.stops.map((stop, i) => [
                baseCoords[0] + (Math.random() - 0.5) * 0.1,
                baseCoords[1] + (Math.random() - 0.5) * 0.1
              ]);

              return (
                <React.Fragment key={route.provider_id}>
                  {/* Route line */}
                  {routeCoords.length > 1 && (
                    <Polyline
                      positions={routeCoords}
                      color={color}
                      weight={3}
                      opacity={selectedProvider && selectedProvider !== route.provider_id ? 0.3 : 0.8}
                    />
                  )}
                  
                  {/* Stop markers */}
                  {route.stops.map((stop, stopIndex) => (
                    <Marker
                      key={stop.encounter_id}
                      position={routeCoords[stopIndex]}
                      icon={createNumberedIcon(stopIndex + 1)}
                      opacity={selectedProvider && selectedProvider !== route.provider_id ? 0.4 : 1}
                    >
                      <Popup>
                        <strong>{stop.patient_name}</strong><br />
                        {stop.encounter_type}<br />
                        Time: {stop.scheduled_time || 'TBD'}<br />
                        Duration: {stop.estimated_duration_mins} min<br />
                        Provider: {route.provider_name}
                      </Popup>
                    </Marker>
                  ))}
                </React.Fragment>
              );
            })}
          </MapContainer>
        </div>
      </main>
    </div>
  );
}

export default App;


