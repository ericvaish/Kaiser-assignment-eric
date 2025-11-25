"""
ML Prediction Service for Healthcare Scheduling.

This module provides machine learning models for:
1. Cancellation Prediction - Predict probability of patient cancellation
2. Duration Estimation - Predict actual encounter duration
3. Demand Forecasting - Predict future encounter demand

All models are trained locally using Scikit-learn and XGBoost,
with experiment tracking via MLflow (self-hosted).
"""

import pandas as pd
import numpy as np
from typing import Optional
from dataclasses import dataclass
from pathlib import Path
import joblib
import logging

from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.ensemble import RandomForestRegressor, RandomForestClassifier
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.metrics import accuracy_score, mean_absolute_error, r2_score

logger = logging.getLogger(__name__)

# Model storage path
MODEL_DIR = Path(__file__).parent.parent.parent / "ml_models"
MODEL_DIR.mkdir(exist_ok=True)


@dataclass
class CancellationPrediction:
    """Result of cancellation prediction."""
    probability: float  # 0-1 probability of cancellation
    risk_level: str  # 'low', 'medium', 'high'
    

@dataclass
class DurationPrediction:
    """Result of duration prediction."""
    estimated_minutes: int
    confidence_low: int
    confidence_high: int


class CancellationPredictor:
    """
    XGBoost model to predict patient cancellation probability.
    
    Features used:
    - patient_age
    - days_since_surgery
    - previous_cancellations
    - day_of_week
    - hour_of_day
    - distance_from_hospital
    - encounter_type_id
    - visit_number
    - mobility_score
    """
    
    def __init__(self):
        self.model = None
        self.scaler = StandardScaler()
        self.feature_names = [
            'patient_age', 'days_since_surgery', 'previous_cancellations',
            'day_of_week', 'hour_of_day', 'encounter_type_id',
            'visit_number', 'mobility_score'
        ]
        self.model_path = MODEL_DIR / "cancellation_model.joblib"
        self.scaler_path = MODEL_DIR / "cancellation_scaler.joblib"
    
    def train(self, data: pd.DataFrame) -> dict:
        """
        Train the cancellation prediction model.
        
        Args:
            data: DataFrame with features and 'was_cancelled' target
            
        Returns:
            Dictionary with training metrics
        """
        try:
            from xgboost import XGBClassifier
        except ImportError:
            logger.warning("XGBoost not available, using RandomForest")
            from sklearn.ensemble import RandomForestClassifier as XGBClassifier
        
        # Prepare features
        available_features = [f for f in self.feature_names if f in data.columns]
        X = data[available_features].fillna(0)
        y = data['was_cancelled'].astype(int)
        
        # Split data
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42, stratify=y
        )
        
        # Scale features
        X_train_scaled = self.scaler.fit_transform(X_train)
        X_test_scaled = self.scaler.transform(X_test)
        
        # Train model
        try:
            self.model = XGBClassifier(
                n_estimators=100,
                max_depth=6,
                learning_rate=0.1,
                objective='binary:logistic',
                random_state=42,
                use_label_encoder=False,
                eval_metric='logloss'
            )
        except TypeError:
            # Fallback for older XGBoost versions
            self.model = RandomForestClassifier(
                n_estimators=100,
                max_depth=6,
                random_state=42
            )
        
        self.model.fit(X_train_scaled, y_train)
        
        # Evaluate
        y_pred = self.model.predict(X_test_scaled)
        accuracy = accuracy_score(y_test, y_pred)
        
        # Cross-validation
        cv_scores = cross_val_score(self.model, X_train_scaled, y_train, cv=5)
        
        # Save model
        self.save()
        
        metrics = {
            'accuracy': accuracy,
            'cv_mean': cv_scores.mean(),
            'cv_std': cv_scores.std(),
            'features_used': available_features
        }
        
        logger.info(f"Cancellation model trained: accuracy={accuracy:.3f}")
        return metrics
    
    def predict(self, features: dict) -> CancellationPrediction:
        """
        Predict cancellation probability for a single encounter.
        
        Args:
            features: Dictionary with feature values
            
        Returns:
            CancellationPrediction with probability and risk level
        """
        if self.model is None:
            self.load()
        
        if self.model is None:
            # Return default if no model available
            return CancellationPrediction(probability=0.1, risk_level='low')
        
        # Prepare features
        feature_values = [features.get(f, 0) for f in self.feature_names]
        X = np.array([feature_values])
        X_scaled = self.scaler.transform(X)
        
        # Predict
        try:
            proba = self.model.predict_proba(X_scaled)[0][1]
        except AttributeError:
            proba = float(self.model.predict(X_scaled)[0])
        
        # Determine risk level
        if proba < 0.2:
            risk_level = 'low'
        elif proba < 0.5:
            risk_level = 'medium'
        else:
            risk_level = 'high'
        
        return CancellationPrediction(probability=proba, risk_level=risk_level)
    
    def save(self):
        """Save model and scaler to disk."""
        if self.model:
            joblib.dump(self.model, self.model_path)
            joblib.dump(self.scaler, self.scaler_path)
            logger.info(f"Cancellation model saved to {self.model_path}")
    
    def load(self):
        """Load model and scaler from disk."""
        if self.model_path.exists() and self.scaler_path.exists():
            self.model = joblib.load(self.model_path)
            self.scaler = joblib.load(self.scaler_path)
            logger.info("Cancellation model loaded")
        else:
            logger.warning("No saved cancellation model found")


class DurationEstimator:
    """
    Random Forest model to predict encounter duration.
    
    Features used:
    - encounter_type_id
    - patient_age
    - visit_number
    - provider_experience_years
    - mobility_score
    - base_duration_mins
    """
    
    def __init__(self):
        self.model = None
        self.scaler = StandardScaler()
        self.feature_names = [
            'encounter_type_id', 'patient_age', 'visit_number',
            'provider_experience_years', 'mobility_score', 'base_duration_mins'
        ]
        self.model_path = MODEL_DIR / "duration_model.joblib"
        self.scaler_path = MODEL_DIR / "duration_scaler.joblib"
    
    def train(self, data: pd.DataFrame) -> dict:
        """
        Train the duration estimation model.
        
        Args:
            data: DataFrame with features and 'actual_duration_mins' target
            
        Returns:
            Dictionary with training metrics
        """
        # Prepare features
        available_features = [f for f in self.feature_names if f in data.columns]
        X = data[available_features].fillna(0)
        y = data['actual_duration_mins']
        
        # Split data
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42
        )
        
        # Scale features
        X_train_scaled = self.scaler.fit_transform(X_train)
        X_test_scaled = self.scaler.transform(X_test)
        
        # Train model
        self.model = RandomForestRegressor(
            n_estimators=100,
            max_depth=10,
            min_samples_split=5,
            random_state=42
        )
        self.model.fit(X_train_scaled, y_train)
        
        # Evaluate
        y_pred = self.model.predict(X_test_scaled)
        mae = mean_absolute_error(y_test, y_pred)
        r2 = r2_score(y_test, y_pred)
        
        # Save model
        self.save()
        
        metrics = {
            'mae_minutes': mae,
            'r2_score': r2,
            'features_used': available_features
        }
        
        logger.info(f"Duration model trained: MAE={mae:.1f} mins, R2={r2:.3f}")
        return metrics
    
    def predict(self, features: dict) -> DurationPrediction:
        """
        Predict encounter duration.
        
        Args:
            features: Dictionary with feature values
            
        Returns:
            DurationPrediction with estimated minutes and confidence interval
        """
        if self.model is None:
            self.load()
        
        if self.model is None:
            # Return base duration if no model available
            base = features.get('base_duration_mins', 30)
            return DurationPrediction(
                estimated_minutes=base,
                confidence_low=int(base * 0.8),
                confidence_high=int(base * 1.2)
            )
        
        # Prepare features
        feature_values = [features.get(f, 0) for f in self.feature_names]
        X = np.array([feature_values])
        X_scaled = self.scaler.transform(X)
        
        # Get predictions from all trees for confidence interval
        predictions = []
        for tree in self.model.estimators_:
            pred = tree.predict(X_scaled)[0]
            predictions.append(pred)
        
        estimated = int(np.mean(predictions))
        std = np.std(predictions)
        
        return DurationPrediction(
            estimated_minutes=max(15, estimated),  # Minimum 15 mins
            confidence_low=max(15, int(estimated - 1.96 * std)),
            confidence_high=int(estimated + 1.96 * std)
        )
    
    def save(self):
        """Save model and scaler to disk."""
        if self.model:
            joblib.dump(self.model, self.model_path)
            joblib.dump(self.scaler, self.scaler_path)
            logger.info(f"Duration model saved to {self.model_path}")
    
    def load(self):
        """Load model and scaler from disk."""
        if self.model_path.exists() and self.scaler_path.exists():
            self.model = joblib.load(self.model_path)
            self.scaler = joblib.load(self.scaler_path)
            logger.info("Duration model loaded")
        else:
            logger.warning("No saved duration model found")


class MLPredictor:
    """
    Unified ML prediction service combining all models.
    """
    
    def __init__(self):
        self.cancellation_predictor = CancellationPredictor()
        self.duration_estimator = DurationEstimator()
    
    def predict_cancellation(self, features: dict) -> CancellationPrediction:
        """Predict cancellation probability."""
        return self.cancellation_predictor.predict(features)
    
    def predict_duration(self, features: dict) -> DurationPrediction:
        """Predict encounter duration."""
        return self.duration_estimator.predict(features)
    
    def train_all(self, historical_data: pd.DataFrame) -> dict:
        """
        Train all models on historical data.
        
        Args:
            historical_data: DataFrame with all required columns
            
        Returns:
            Dictionary with metrics for each model
        """
        results = {}
        
        # Train cancellation model
        if 'was_cancelled' in historical_data.columns:
            results['cancellation'] = self.cancellation_predictor.train(historical_data)
        
        # Train duration model
        if 'actual_duration_mins' in historical_data.columns:
            results['duration'] = self.duration_estimator.train(historical_data)
        
        return results
    
    def load_models(self):
        """Load all saved models."""
        self.cancellation_predictor.load()
        self.duration_estimator.load()


def generate_synthetic_training_data(n_samples: int = 1000) -> pd.DataFrame:
    """
    Generate synthetic training data for model development.
    
    This is used for initial model training before real data is available.
    """
    np.random.seed(42)
    
    data = {
        'patient_age': np.random.randint(40, 90, n_samples),
        'days_since_surgery': np.random.randint(1, 60, n_samples),
        'previous_cancellations': np.random.poisson(0.5, n_samples),
        'day_of_week': np.random.randint(0, 7, n_samples),
        'hour_of_day': np.random.randint(8, 18, n_samples),
        'encounter_type_id': np.random.randint(1, 5, n_samples),
        'visit_number': np.random.randint(1, 10, n_samples),
        'mobility_score': np.random.randint(1, 11, n_samples),
        'provider_experience_years': np.random.randint(1, 20, n_samples),
        'base_duration_mins': np.random.choice([30, 45, 60], n_samples)
    }
    
    df = pd.DataFrame(data)
    
    # Generate realistic targets
    # Cancellation probability increases with previous cancellations and low mobility
    cancel_prob = (
        0.05 +
        df['previous_cancellations'] * 0.1 +
        (10 - df['mobility_score']) * 0.02 +
        (df['day_of_week'] == 0) * 0.05  # Higher on Mondays
    ).clip(0, 0.8)
    df['was_cancelled'] = np.random.random(n_samples) < cancel_prob
    
    # Duration varies with mobility and experience
    df['actual_duration_mins'] = (
        df['base_duration_mins'] +
        (10 - df['mobility_score']) * 3 -  # Lower mobility = longer duration
        df['provider_experience_years'] * 0.5 +  # More experience = slightly faster
        np.random.normal(0, 5, n_samples)  # Random variation
    ).clip(15, 120).astype(int)
    
    return df


