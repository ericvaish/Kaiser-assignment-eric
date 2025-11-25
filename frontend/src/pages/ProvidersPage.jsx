import React, { useState, useEffect } from 'react';
import { api } from '../services/api';

function ProvidersPage() {
  const [providers, setProviders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedProvider, setSelectedProvider] = useState(null);

  useEffect(() => {
    fetchProviders();
  }, []);

  const fetchProviders = async () => {
    try {
      const data = await api.getProviders();
      setProviders(data);
    } catch (error) {
      console.error('Failed to fetch providers:', error);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="page-content">
      <div className="page-header">
        <h1>👤 Providers</h1>
        <p className="page-subtitle">Manage healthcare providers and their availability</p>
      </div>

      {loading ? (
        <div className="loading">Loading providers</div>
      ) : (
        <div className="data-grid">
          {providers.length === 0 ? (
            <div className="empty-state">
              <p>No providers found</p>
              <p>Add providers to start scheduling</p>
            </div>
          ) : (
            providers.map((provider) => (
              <div
                key={provider.id}
                className={`data-card ${selectedProvider === provider.id ? 'selected' : ''}`}
                onClick={() => setSelectedProvider(selectedProvider === provider.id ? null : provider.id)}
              >
                <div className="data-card-header">
                  <h3>{provider.name}</h3>
                  <span className={`status-badge ${provider.is_active ? 'scheduled' : 'cancelled'}`}>
                    {provider.is_active ? 'Active' : 'Inactive'}
                  </span>
                </div>
                <div className="data-card-body">
                  <div className="info-row">
                    <span className="info-label">Max Daily Hours:</span>
                    <span className="info-value">{provider.max_daily_hours || 8}h</span>
                  </div>
                  <div className="info-row">
                    <span className="info-label">Skills:</span>
                    <div className="skills">
                      {provider.skills?.map((skill, i) => (
                        <span key={i} className="skill-badge">{skill}</span>
                      )) || <span className="info-value">General</span>}
                    </div>
                  </div>
                  {provider.home_location && (
                    <div className="info-row">
                      <span className="info-label">Home Base:</span>
                      <span className="info-value">
                        {provider.home_location.lat?.toFixed(4)}, {provider.home_location.lng?.toFixed(4)}
                      </span>
                    </div>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}

export default ProvidersPage;

