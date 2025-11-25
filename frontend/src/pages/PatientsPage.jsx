import React, { useState, useEffect } from 'react';
import { api } from '../services/api';

function PatientsPage() {
  const [patients, setPatients] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState('');

  useEffect(() => {
    fetchPatients();
  }, []);

  const fetchPatients = async () => {
    try {
      const data = await api.getPatients();
      setPatients(data);
    } catch (error) {
      console.error('Failed to fetch patients:', error);
    } finally {
      setLoading(false);
    }
  };

  const filteredPatients = patients.filter(patient =>
    patient.name?.toLowerCase().includes(searchTerm.toLowerCase()) ||
    patient.mrn?.toLowerCase().includes(searchTerm.toLowerCase())
  );

  return (
    <div className="page-content">
      <div className="page-header">
        <h1>🏥 Patients</h1>
        <p className="page-subtitle">View and manage patient records</p>
      </div>

      <div className="search-bar">
        <input
          type="text"
          placeholder="Search by name or MRN..."
          value={searchTerm}
          onChange={(e) => setSearchTerm(e.target.value)}
          className="search-input"
        />
      </div>

      {loading ? (
        <div className="loading">Loading patients</div>
      ) : (
        <div className="data-grid">
          {filteredPatients.length === 0 ? (
            <div className="empty-state">
              <p>{searchTerm ? 'No patients match your search' : 'No patients found'}</p>
            </div>
          ) : (
            filteredPatients.map((patient) => (
              <div key={patient.id} className="data-card">
                <div className="data-card-header">
                  <h3>{patient.name}</h3>
                  <span className="mrn-badge">MRN: {patient.mrn}</span>
                </div>
                <div className="data-card-body">
                  {patient.address && (
                    <div className="info-row">
                      <span className="info-label">Address:</span>
                      <span className="info-value">{patient.address}</span>
                    </div>
                  )}
                  {patient.location && (
                    <div className="info-row">
                      <span className="info-label">Location:</span>
                      <span className="info-value">
                        {patient.location.lat?.toFixed(4)}, {patient.location.lng?.toFixed(4)}
                      </span>
                    </div>
                  )}
                  <div className="info-row">
                    <span className="info-label">Priority:</span>
                    <span className={`priority-badge priority-${patient.priority_score > 7 ? 'high' : patient.priority_score > 4 ? 'medium' : 'low'}`}>
                      {patient.priority_score > 7 ? 'High' : patient.priority_score > 4 ? 'Medium' : 'Low'}
                    </span>
                  </div>
                </div>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}

export default PatientsPage;

