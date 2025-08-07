"""
Machine Learning Models for CI/CD Pipeline Optimization

This module contains ML models for predicting build times, resource requirements,
and optimizing CI/CD pipeline performance.
"""

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.model_selection import train_test_split, cross_val_score, GridSearchCV
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
import joblib
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional, Any
import os
import yaml
from dataclasses import dataclass
import sqlite3

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class ModelMetrics:
    """Data class for storing model performance metrics"""
    mae: float  # Mean Absolute Error
    mse: float  # Mean Squared Error
    rmse: float  # Root Mean Squared Error
    r2: float   # R-squared score
    model_name: str
    training_time: float
    prediction_time: float


class FeatureEngineer:
    """Feature engineering for CI/CD build data"""
    
    def __init__(self):
        self.scalers = {}
        self.encoders = {}
        self.feature_names = []
    
    def engineer_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Engineer features from raw build data"""
        df = df.copy()
        
        # Time-based features
        df['start_time'] = pd.to_datetime(df['start_time'])
        df['hour'] = df['start_time'].dt.hour
        df['day_of_week'] = df['start_time'].dt.dayofweek
        df['month'] = df['start_time'].dt.month
        df['is_weekend'] = df['day_of_week'].isin([5, 6]).astype(int)
        
        # Build complexity features
        df['test_failure_rate'] = df['test_failures'] / (df['test_count'] + 1)  # +1 to avoid division by zero
        df['files_per_commit'] = df['file_changes'] / (df['commit_count'] + 1)
        df['complexity_score'] = (
            df['file_changes'] * 0.3 + 
            df['test_count'] * 0.4 + 
            df['parallel_jobs'] * 0.3
        )
        
        # Historical features (requires grouping)
        df = self._add_historical_features(df)
        
        # Categorical encoding
        categorical_columns = ['status', 'build_type', 'runner_type', 'repository', 'branch']
        for col in categorical_columns:
            if col in df.columns:
                if col not in self.encoders:
                    self.encoders[col] = LabelEncoder()
                    df[f'{col}_encoded'] = self.encoders[col].fit_transform(df[col].astype(str))
                else:
                    # Handle unseen categories
                    unique_values = set(df[col].astype(str))
                    known_values = set(self.encoders[col].classes_)
                    new_values = unique_values - known_values
                    
                    if new_values:
                        # Add new categories to encoder
                        all_values = list(known_values) + list(new_values)
                        self.encoders[col].classes_ = np.array(all_values)
                    
                    df[f'{col}_encoded'] = self.encoders[col].transform(df[col].astype(str))
        
        # Binary features
        df['dependencies_changed_int'] = df['dependencies_changed'].astype(int)
        
        # Interaction features
        df['test_complexity'] = df['test_count'] * df['file_changes']
        df['resource_efficiency'] = df['parallel_jobs'] / (df['duration'] + 1)
        
        return df
    
    def _add_historical_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add historical features based on repository and branch"""
        df = df.sort_values('start_time')
        
        # Rolling averages (last 5 builds)
        for col in ['duration', 'test_count', 'file_changes']:
            if col in df.columns:
                df[f'{col}_rolling_mean'] = (
                    df.groupby('repository')[col]
                    .rolling(window=5, min_periods=1)
                    .mean()
                    .reset_index(0, drop=True)
                )
        
        # Build frequency features
        df['builds_last_week'] = (
            df.groupby('repository')['start_time']
            .rolling('7D', on='start_time')
            .count()
            .reset_index(0, drop=True)
        )
        
        return df
    
    def prepare_features(self, df: pd.DataFrame, target_column: str = 'duration') -> Tuple[pd.DataFrame, pd.Series]:
        """Prepare features for model training"""
        df_engineered = self.engineer_features(df)
        
        # Select relevant features
        feature_columns = [
            'test_count', 'test_failures', 'commit_count', 'file_changes',
            'hour', 'day_of_week', 'month', 'is_weekend',
            'test_failure_rate', 'files_per_commit', 'complexity_score',
            'dependencies_changed_int', 'parallel_jobs',
            'test_complexity', 'resource_efficiency',
            'duration_rolling_mean', 'test_count_rolling_mean', 'file_changes_rolling_mean',
            'builds_last_week'
        ]
        
        # Add encoded categorical features
        encoded_features = [col for col in df_engineered.columns if col.endswith('_encoded')]
        feature_columns.extend(encoded_features)
        
        # Filter existing columns
        available_features = [col for col in feature_columns if col in df_engineered.columns]
        
        X = df_engineered[available_features]
        y = df_engineered[target_column]
        
        # Handle missing values
        X = X.fillna(0)
        
        # Scale features
        if 'features' not in self.scalers:
            self.scalers['features'] = StandardScaler()
            X_scaled = pd.DataFrame(
                self.scalers['features'].fit_transform(X),
                columns=X.columns,
                index=X.index
            )
        else:
            X_scaled = pd.DataFrame(
                self.scalers['features'].transform(X),
                columns=X.columns,
                index=X.index
            )
        
        self.feature_names = list(X.columns)
        return X_scaled, y


class BuildTimePredictor:
    """ML model for predicting build times"""
    
    def __init__(self, model_type: str = 'random_forest'):
        self.model_type = model_type
        self.model = None
        self.feature_engineer = FeatureEngineer()
        self.is_trained = False
        
        # Initialize model based on type
        self._init_model()
    
    def _init_model(self):
        """Initialize the ML model based on specified type"""
        if self.model_type == 'random_forest':
            self.model = RandomForestRegressor(
                n_estimators=100,
                max_depth=15,
                min_samples_split=5,
                min_samples_leaf=2,
                random_state=42,
                n_jobs=-1
            )
        elif self.model_type == 'gradient_boosting':
            self.model = GradientBoostingRegressor(
                n_estimators=100,
                max_depth=6,
                learning_rate=0.1,
                random_state=42
            )
        elif self.model_type == 'neural_network':
            self.model = MLPRegressor(
                hidden_layer_sizes=(100, 50, 25),
                activation='relu',
                solver='adam',
                alpha=0.01,
                max_iter=1000,
                random_state=42
            )
        elif self.model_type == 'linear_regression':
            self.model = Ridge(alpha=1.0)
        else:
            raise ValueError(f"Unsupported model type: {self.model_type}")
    
    def train(self, df: pd.DataFrame) -> ModelMetrics:
        """Train the model on historical build data"""
        start_time = datetime.now()
        
        # Prepare features
        X, y = self.feature_engineer.prepare_features(df, 'duration')
        
        # Split data
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42
        )
        
        # Train model
        self.model.fit(X_train, y_train)
        self.is_trained = True
        
        training_time = (datetime.now() - start_time).total_seconds()
        
        # Evaluate model
        start_pred_time = datetime.now()
        y_pred = self.model.predict(X_test)
        prediction_time = (datetime.now() - start_pred_time).total_seconds()
        
        # Calculate metrics
        metrics = ModelMetrics(
            mae=mean_absolute_error(y_test, y_pred),
            mse=mean_squared_error(y_test, y_pred),
            rmse=np.sqrt(mean_squared_error(y_test, y_pred)),
            r2=r2_score(y_test, y_pred),
            model_name=self.model_type,
            training_time=training_time,
            prediction_time=prediction_time
        )
        
        logger.info(f"Model trained successfully. R² Score: {metrics.r2:.4f}")
        return metrics
    
    def predict(self, build_data: Dict[str, Any]) -> float:
        """Predict build time for new build"""
        if not self.is_trained:
            raise ValueError("Model must be trained before making predictions")
        
        # Convert to DataFrame
        df = pd.DataFrame([build_data])
        
        # Prepare features
        X, _ = self.feature_engineer.prepare_features(df)
        
        # Make prediction
        prediction = self.model.predict(X)[0]
        return max(0, prediction)  # Ensure non-negative prediction
    
    def get_feature_importance(self) -> Dict[str, float]:
        """Get feature importance scores"""
        if not self.is_trained:
            raise ValueError("Model must be trained first")
        
        if hasattr(self.model, 'feature_importances_'):
            importance_scores = self.model.feature_importances_
            return dict(zip(self.feature_engineer.feature_names, importance_scores))
        else:
            return {}
    
    def save_model(self, filepath: str):
        """Save trained model to file"""
        if not self.is_trained:
            raise ValueError("Model must be trained before saving")
        
        model_data = {
            'model': self.model,
            'feature_engineer': self.feature_engineer,
            'model_type': self.model_type,
            'is_trained': self.is_trained
        }
        joblib.dump(model_data, filepath)
        logger.info(f"Model saved to {filepath}")
    
    def load_model(self, filepath: str):
        """Load trained model from file"""
        model_data = joblib.load(filepath)
        self.model = model_data['model']
        self.feature_engineer = model_data['feature_engineer']
        self.model_type = model_data['model_type']
        self.is_trained = model_data['is_trained']
        logger.info(f"Model loaded from {filepath}")


class ResourceOptimizer:
    """ML model for optimizing resource allocation"""
    
    def __init__(self):
        self.cpu_model = LinearRegression()
        self.memory_model = LinearRegression()
        self.feature_engineer = FeatureEngineer()
        self.is_trained = False
    
    def train(self, df: pd.DataFrame) -> Dict[str, ModelMetrics]:
        """Train resource optimization models"""
        # Filter data with resource usage information
        df_resources = df.dropna(subset=['cpu_usage', 'memory_usage'])
        
        if len(df_resources) < 10:
            logger.warning("Insufficient resource usage data for training")
            return {}
        
        # Prepare features
        X, _ = self.feature_engineer.prepare_features(df_resources)
        
        metrics = {}
        
        # Train CPU usage model
        if 'cpu_usage' in df_resources.columns:
            y_cpu = df_resources['cpu_usage']
            X_train, X_test, y_train, y_test = train_test_split(X, y_cpu, test_size=0.2, random_state=42)
            
            self.cpu_model.fit(X_train, y_train)
            y_pred = self.cpu_model.predict(X_test)
            
            metrics['cpu'] = ModelMetrics(
                mae=mean_absolute_error(y_test, y_pred),
                mse=mean_squared_error(y_test, y_pred),
                rmse=np.sqrt(mean_squared_error(y_test, y_pred)),
                r2=r2_score(y_test, y_pred),
                model_name='cpu_optimizer',
                training_time=0,
                prediction_time=0
            )
        
        # Train memory usage model
        if 'memory_usage' in df_resources.columns:
            y_memory = df_resources['memory_usage']
            X_train, X_test, y_train, y_test = train_test_split(X, y_memory, test_size=0.2, random_state=42)
            
            self.memory_model.fit(X_train, y_train)
            y_pred = self.memory_model.predict(X_test)
            
            metrics['memory'] = ModelMetrics(
                mae=mean_absolute_error(y_test, y_pred),
                mse=mean_squared_error(y_test, y_pred),
                rmse=np.sqrt(mean_squared_error(y_test, y_pred)),
                r2=r2_score(y_test, y_pred),
                model_name='memory_optimizer',
                training_time=0,
                prediction_time=0
            )
        
        self.is_trained = True
        return metrics
    
    def predict_resources(self, build_data: Dict[str, Any]) -> Dict[str, float]:
        """Predict optimal resource allocation"""
        if not self.is_trained:
            raise ValueError("Model must be trained before making predictions")
        
        df = pd.DataFrame([build_data])
        X, _ = self.feature_engineer.prepare_features(df)
        
        predictions = {}
        try:
            predictions['cpu'] = max(0.1, self.cpu_model.predict(X)[0])
            predictions['memory'] = max(128, self.memory_model.predict(X)[0])  # Minimum 128MB
        except Exception as e:
            logger.error(f"Error predicting resources: {e}")
            # Fallback defaults
            predictions = {'cpu': 1.0, 'memory': 1024}
        
        return predictions


class ModelManager:
    """Manages multiple ML models and their lifecycle"""
    
    def __init__(self, config_path: str = "config.yaml"):
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        
        self.models = {}
        self.model_configs = self.config.get('ml', {}).get('models', {})
        self.model_dir = "models"
        
        # Create model directory
        os.makedirs(self.model_dir, exist_ok=True)
        
        # Initialize models
        self._init_models()
    
    def _init_models(self):
        """Initialize models based on configuration"""
        # Build time prediction model
        build_config = self.model_configs.get('build_time_prediction', {})
        model_type = build_config.get('type', 'random_forest')
        self.models['build_time'] = BuildTimePredictor(model_type)
        
        # Resource optimization model
        self.models['resource_optimizer'] = ResourceOptimizer()
    
    def train_all_models(self) -> Dict[str, Any]:
        """Train all models with latest data"""
        # Get training data
        df = self._get_training_data()
        
        if df.empty:
            logger.warning("No training data available")
            return {}
        
        results = {}
        
        # Train build time prediction model
        try:
            build_metrics = self.models['build_time'].train(df)
            results['build_time'] = build_metrics
            
            # Save model
            model_path = os.path.join(self.model_dir, 'build_time_model.joblib')
            self.models['build_time'].save_model(model_path)
            
        except Exception as e:
            logger.error(f"Error training build time model: {e}")
        
        # Train resource optimization model
        try:
            resource_metrics = self.models['resource_optimizer'].train(df)
            results['resource_optimizer'] = resource_metrics
        except Exception as e:
            logger.error(f"Error training resource optimization model: {e}")
        
        return results
    
    def _get_training_data(self) -> pd.DataFrame:
        """Get training data from database"""
        try:
            conn = sqlite3.connect("cicd_optimizer.db")
            
            # Get recent builds with sufficient data
            query = """
                SELECT * FROM builds 
                WHERE duration IS NOT NULL 
                AND created_at > datetime('now', '-90 days')
                ORDER BY created_at DESC
            """
            
            df = pd.read_sql_query(query, conn)
            conn.close()
            
            return df
            
        except Exception as e:
            logger.error(f"Error getting training data: {e}")
            return pd.DataFrame()
    
    def predict_build_time(self, build_data: Dict[str, Any]) -> float:
        """Predict build time for new build"""
        try:
            return self.models['build_time'].predict(build_data)
        except Exception as e:
            logger.error(f"Error predicting build time: {e}")
            return 300  # Default 5 minutes
    
    def predict_resources(self, build_data: Dict[str, Any]) -> Dict[str, float]:
        """Predict optimal resources for build"""
        try:
            return self.models['resource_optimizer'].predict_resources(build_data)
        except Exception as e:
            logger.error(f"Error predicting resources: {e}")
            return {'cpu': 1.0, 'memory': 1024}
    
    def get_model_status(self) -> Dict[str, Any]:
        """Get status of all models"""
        status = {}
        
        for name, model in self.models.items():
            status[name] = {
                'trained': getattr(model, 'is_trained', False),
                'type': getattr(model, 'model_type', type(model).__name__)
            }
        
        return status
    
    def retrain_if_needed(self):
        """Retrain models if they're stale"""
        retrain_interval = self.model_configs.get('build_time_prediction', {}).get('retrain_interval', 24)
        
        # Check if we need to retrain (simplified - would check last training time in production)
        model_path = os.path.join(self.model_dir, 'build_time_model.joblib')
        
        if os.path.exists(model_path):
            last_modified = datetime.fromtimestamp(os.path.getmtime(model_path))
            if (datetime.now() - last_modified).total_seconds() > retrain_interval * 3600:
                logger.info("Retraining models due to age")
                self.train_all_models()
        else:
            logger.info("Training models for the first time")
            self.train_all_models()


# CLI interface for testing
if __name__ == "__main__":
    # Example usage
    manager = ModelManager()
    
    # Train models
    print("Training models...")
    results = manager.train_all_models()
    print(f"Training results: {results}")
    
    # Example prediction
    build_data = {
        'test_count': 50,
        'test_failures': 2,
        'commit_count': 3,
        'file_changes': 15,
        'dependencies_changed': False,
        'parallel_jobs': 2,
        'repository': 'example/repo',
        'branch': 'main',
        'build_type': 'push',
        'runner_type': 'github-hosted',
        'start_time': datetime.now()
    }
    
    predicted_time = manager.predict_build_time(build_data)
    predicted_resources = manager.predict_resources(build_data)
    
    print(f"Predicted build time: {predicted_time:.1f} seconds")
    print(f"Predicted resources: {predicted_resources}")
    
    # Model status
    status = manager.get_model_status()
    print(f"Model status: {status}")