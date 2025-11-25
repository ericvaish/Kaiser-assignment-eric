/**
 * API service for Healthcare Scheduler
 */

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1';

class ApiService {
  async request(endpoint, options = {}) {
    const url = `${API_BASE}${endpoint}`;
    const config = {
      headers: {
        'Content-Type': 'application/json',
        ...options.headers,
      },
      ...options,
    };

    try {
      const response = await fetch(url, config);
      
      if (!response.ok) {
        const error = await response.json().catch(() => ({}));
        throw new Error(error.detail || `HTTP ${response.status}`);
      }
      
      return response.json();
    } catch (error) {
      console.error(`API Error [${endpoint}]:`, error);
      throw error;
    }
  }

  // Providers
  async getProviders() {
    return this.request('/providers');
  }

  async getProvider(id) {
    return this.request(`/providers/${id}`);
  }

  async getProviderRoute(providerId, date) {
    return this.request(`/providers/${providerId}/route/${date}`);
  }

  // Patients
  async getPatients() {
    return this.request('/patients');
  }

  async createPatient(patient) {
    return this.request('/patients', {
      method: 'POST',
      body: JSON.stringify(patient),
    });
  }

  // Encounters
  async getEncounter(id) {
    return this.request(`/encounters/${id}`);
  }

  async createEncounter(encounter) {
    return this.request('/encounters', {
      method: 'POST',
      body: JSON.stringify(encounter),
    });
  }

  // Scheduling
  async getSchedule(date) {
    return this.request(`/schedules/${date}`);
  }

  async generateSchedule(date, providerIds = null) {
    return this.request('/schedules/generate', {
      method: 'POST',
      body: JSON.stringify({
        date,
        provider_ids: providerIds,
      }),
    });
  }

  // Events
  async reportCancellation(encounterId, reason = null) {
    return this.request('/events/cancellation', {
      method: 'POST',
      body: JSON.stringify({
        encounter_id: encounterId,
        reason,
      }),
    });
  }

  async submitNewRequest(patientId, encounterTypeId, preferredDate) {
    return this.request('/events/new-request', {
      method: 'POST',
      body: JSON.stringify({
        patient_id: patientId,
        encounter_type_id: encounterTypeId,
        preferred_date: preferredDate,
      }),
    });
  }

  // Analytics
  async getUtilization(date) {
    return this.request(`/analytics/utilization/${date}`);
  }

  // Predictions
  async getCancellationPrediction(encounterId) {
    return this.request(`/predictions/cancellation/${encounterId}`);
  }

  // Encounter Types
  async getEncounterTypes() {
    return this.request('/encounter-types');
  }
}

export const api = new ApiService();


