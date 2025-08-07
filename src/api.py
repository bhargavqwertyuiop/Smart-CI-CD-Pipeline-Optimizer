"""
REST API for Smart CI/CD Pipeline Optimizer

This module provides REST API endpoints for external integrations and
web dashboard communication.
"""

from flask import Flask, request, jsonify, Response
from flask_cors import CORS
import asyncio
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import os
import yaml
from functools import wraps
import time
from dataclasses import asdict
import threading
from concurrent.futures import ThreadPoolExecutor

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def async_route(func):
    """Decorator to handle async functions in Flask routes"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            return loop.run_until_complete(func(*args, **kwargs))
        finally:
            loop.close()
    return wrapper


class OptimizerAPI:
    """REST API for the Smart CI/CD Pipeline Optimizer"""
    
    def __init__(self, config_path: str = "config.yaml"):
        self.app = Flask(__name__)
        CORS(self.app)
        
        # Load configuration
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        
        # Initialize optimizer (will be set by main application)
        self.optimizer = None
        
        # API configuration
        self.api_config = self.config.get('api', {})
        self.host = self.api_config.get('host', '0.0.0.0')
        self.port = self.api_config.get('port', 5000)
        self.debug = self.api_config.get('debug', False)
        
        # Setup routes
        self._setup_routes()
        
        # Request statistics
        self.request_stats = {
            'total_requests': 0,
            'requests_by_endpoint': {},
            'average_response_time': 0.0,
            'errors': 0
        }
    
    def set_optimizer(self, optimizer):
        """Set the optimizer instance"""
        self.optimizer = optimizer
    
    def _setup_routes(self):
        """Setup all API routes"""
        
        # Middleware for request logging and stats
        @self.app.before_request
        def before_request():
            request.start_time = time.time()
            self.request_stats['total_requests'] += 1
            endpoint = request.endpoint or 'unknown'
            self.request_stats['requests_by_endpoint'][endpoint] = \
                self.request_stats['requests_by_endpoint'].get(endpoint, 0) + 1
        
        @self.app.after_request
        def after_request(response):
            duration = time.time() - request.start_time
            # Update average response time
            current_avg = self.request_stats['average_response_time']
            total_requests = self.request_stats['total_requests']
            self.request_stats['average_response_time'] = \
                ((current_avg * (total_requests - 1)) + duration) / total_requests
            
            if response.status_code >= 400:
                self.request_stats['errors'] += 1
            
            return response
        
        # Health check
        @self.app.route('/health', methods=['GET'])
        def health_check():
            """Health check endpoint"""
            return jsonify({
                'status': 'healthy',
                'timestamp': datetime.now().isoformat(),
                'version': '1.0.0',
                'optimizer_running': self.optimizer.is_running if self.optimizer else False
            })
        
        # API Info
        @self.app.route('/api/info', methods=['GET'])
        def api_info():
            """Get API information and statistics"""
            return jsonify({
                'api_version': '1.0.0',
                'endpoints': {
                    'health': '/health',
                    'optimization': '/api/optimize',
                    'analysis': '/api/analyze',
                    'status': '/api/status',
                    'recommendations': '/api/recommendations',
                    'scaling': '/api/scaling',
                    'metrics': '/api/metrics'
                },
                'statistics': self.request_stats,
                'configuration': {
                    'autoscaling_enabled': self.config.get('autoscaling', {}).get('enabled', False),
                    'ml_models_enabled': True,
                    'monitoring_enabled': self.config.get('monitoring', {}).get('prometheus', {}).get('enabled', False)
                }
            })
        
        # Build Optimization
        @self.app.route('/api/optimize', methods=['POST'])
        @async_route
        async def optimize_build():
            """Optimize a build request"""
            try:
                if not self.optimizer:
                    return jsonify({'error': 'Optimizer not initialized'}), 500
                
                build_data = request.get_json()
                if not build_data:
                    return jsonify({'error': 'No build data provided'}), 400
                
                # Validate required fields
                required_fields = ['repository', 'branch']
                for field in required_fields:
                    if field not in build_data:
                        return jsonify({'error': f'Missing required field: {field}'}), 400
                
                # Generate build ID if not provided
                if 'build_id' not in build_data:
                    build_data['build_id'] = f"api_build_{int(time.time())}"
                
                # Set defaults
                build_data.setdefault('test_count', 0)
                build_data.setdefault('file_changes', 0)
                build_data.setdefault('commit_count', 1)
                build_data.setdefault('dependencies_changed', False)
                build_data.setdefault('build_type', 'api')
                build_data.setdefault('start_time', datetime.now())
                
                plan = await self.optimizer.optimize_build_request(build_data)
                
                return jsonify({
                    'success': True,
                    'plan': asdict(plan),
                    'timestamp': datetime.now().isoformat()
                })
                
            except Exception as e:
                logger.error(f"Error optimizing build: {e}")
                return jsonify({'error': str(e)}), 500
        
        # Pipeline Analysis
        @self.app.route('/api/analyze', methods=['POST'])
        @self.app.route('/api/analyze/<repository>', methods=['GET'])
        @self.app.route('/api/analyze/<repository>/<branch>', methods=['GET'])
        @async_route
        async def analyze_pipeline(repository=None, branch=None):
            """Analyze a pipeline for optimization opportunities"""
            try:
                if not self.optimizer:
                    return jsonify({'error': 'Optimizer not initialized'}), 500
                
                if request.method == 'POST':
                    data = request.get_json()
                    repository = data.get('repository')
                    branch = data.get('branch', 'main')
                    days = data.get('days', 30)
                else:
                    branch = branch or 'main'
                    days = request.args.get('days', 30, type=int)
                
                if not repository:
                    return jsonify({'error': 'Repository not specified'}), 400
                
                analysis = await self.optimizer.get_pipeline_analysis(repository, branch)
                
                return jsonify({
                    'success': True,
                    'analysis': {
                        'pipeline_id': analysis.pipeline_id,
                        'repository': analysis.repository,
                        'branch': analysis.branch,
                        'overall_score': analysis.overall_score,
                        'current_performance': analysis.current_performance,
                        'bottlenecks': analysis.bottlenecks,
                        'recommendations': [asdict(rec) for rec in analysis.recommendations],
                        'potential_improvements': analysis.potential_improvements,
                        'analysis_timestamp': analysis.analysis_timestamp.isoformat()
                    },
                    'timestamp': datetime.now().isoformat()
                })
                
            except Exception as e:
                logger.error(f"Error analyzing pipeline: {e}")
                return jsonify({'error': str(e)}), 500
        
        # System Status
        @self.app.route('/api/status', methods=['GET'])
        @async_route
        async def get_status():
            """Get overall system status"""
            try:
                if not self.optimizer:
                    return jsonify({'error': 'Optimizer not initialized'}), 500
                
                status = await self.optimizer.get_optimization_status()
                
                return jsonify({
                    'success': True,
                    'status': status,
                    'timestamp': datetime.now().isoformat()
                })
                
            except Exception as e:
                logger.error(f"Error getting status: {e}")
                return jsonify({'error': str(e)}), 500
        
        # Recommendations Summary
        @self.app.route('/api/recommendations', methods=['GET'])
        @async_route
        async def get_recommendations():
            """Get summary of all recommendations"""
            try:
                if not self.optimizer:
                    return jsonify({'error': 'Optimizer not initialized'}), 500
                
                recommendations = await self.optimizer.get_recommendations_summary()
                
                return jsonify({
                    'success': True,
                    'recommendations': recommendations,
                    'timestamp': datetime.now().isoformat()
                })
                
            except Exception as e:
                logger.error(f"Error getting recommendations: {e}")
                return jsonify({'error': str(e)}), 500
        
        # Auto-scaling Management
        @self.app.route('/api/scaling/status', methods=['GET'])
        @async_route
        async def get_scaling_status():
            """Get auto-scaling status"""
            try:
                if not self.optimizer:
                    return jsonify({'error': 'Optimizer not initialized'}), 500
                
                status = await self.optimizer.autoscaler.get_scaling_status()
                
                return jsonify({
                    'success': True,
                    'scaling_status': status,
                    'timestamp': datetime.now().isoformat()
                })
                
            except Exception as e:
                logger.error(f"Error getting scaling status: {e}")
                return jsonify({'error': str(e)}), 500
        
        @self.app.route('/api/scaling/scale', methods=['POST'])
        @async_route
        async def manual_scale():
            """Manually scale a provider"""
            try:
                if not self.optimizer:
                    return jsonify({'error': 'Optimizer not initialized'}), 500
                
                data = request.get_json()
                provider = data.get('provider')
                target_count = data.get('target_count')
                
                if not provider or target_count is None:
                    return jsonify({'error': 'Provider and target_count required'}), 400
                
                success = await self.optimizer.autoscaler.manual_scale(provider, target_count)
                
                return jsonify({
                    'success': success,
                    'message': f'Scaling {provider} to {target_count}' if success else 'Scaling failed',
                    'timestamp': datetime.now().isoformat()
                })
                
            except Exception as e:
                logger.error(f"Error scaling: {e}")
                return jsonify({'error': str(e)}), 500
        
        # Metrics and Data
        @self.app.route('/api/metrics/summary', methods=['GET'])
        def get_metrics_summary():
            """Get metrics summary"""
            try:
                if not self.optimizer:
                    return jsonify({'error': 'Optimizer not initialized'}), 500
                
                days = request.args.get('days', 30, type=int)
                summary = self.optimizer.data_collector.get_recent_metrics(days)
                
                return jsonify({
                    'success': True,
                    'metrics': summary,
                    'period_days': days,
                    'timestamp': datetime.now().isoformat()
                })
                
            except Exception as e:
                logger.error(f"Error getting metrics: {e}")
                return jsonify({'error': str(e)}), 500
        
        @self.app.route('/api/metrics/collect', methods=['POST'])
        @async_route
        async def trigger_metrics_collection():
            """Trigger metrics collection for specified repositories"""
            try:
                if not self.optimizer:
                    return jsonify({'error': 'Optimizer not initialized'}), 500
                
                data = request.get_json()
                repositories = data.get('repositories', [])
                days = data.get('days', 7)
                
                if not repositories:
                    return jsonify({'error': 'No repositories specified'}), 400
                
                await self.optimizer.data_collector.collect_all_metrics(repositories, days)
                
                return jsonify({
                    'success': True,
                    'message': f'Metrics collection triggered for {len(repositories)} repositories',
                    'repositories': repositories,
                    'timestamp': datetime.now().isoformat()
                })
                
            except Exception as e:
                logger.error(f"Error triggering metrics collection: {e}")
                return jsonify({'error': str(e)}), 500
        
        # ML Models Management
        @self.app.route('/api/models/status', methods=['GET'])
        def get_model_status():
            """Get ML models status"""
            try:
                if not self.optimizer:
                    return jsonify({'error': 'Optimizer not initialized'}), 500
                
                status = self.optimizer.ml_manager.get_model_status()
                
                return jsonify({
                    'success': True,
                    'models': status,
                    'timestamp': datetime.now().isoformat()
                })
                
            except Exception as e:
                logger.error(f"Error getting model status: {e}")
                return jsonify({'error': str(e)}), 500
        
        @self.app.route('/api/models/retrain', methods=['POST'])
        def retrain_models():
            """Trigger model retraining"""
            try:
                if not self.optimizer:
                    return jsonify({'error': 'Optimizer not initialized'}), 500
                
                # Run retraining in background
                def retrain():
                    results = self.optimizer.ml_manager.train_all_models()
                    logger.info(f"Model retraining completed: {results}")
                
                thread = threading.Thread(target=retrain)
                thread.start()
                
                return jsonify({
                    'success': True,
                    'message': 'Model retraining started',
                    'timestamp': datetime.now().isoformat()
                })
                
            except Exception as e:
                logger.error(f"Error retraining models: {e}")
                return jsonify({'error': str(e)}), 500
        
        @self.app.route('/api/models/predict', methods=['POST'])
        def predict():
            """Make predictions using ML models"""
            try:
                if not self.optimizer:
                    return jsonify({'error': 'Optimizer not initialized'}), 500
                
                data = request.get_json()
                build_data = data.get('build_data', {})
                
                if not build_data:
                    return jsonify({'error': 'No build data provided'}), 400
                
                build_time = self.optimizer.ml_manager.predict_build_time(build_data)
                resources = self.optimizer.ml_manager.predict_resources(build_data)
                
                return jsonify({
                    'success': True,
                    'predictions': {
                        'build_time': build_time,
                        'resources': resources
                    },
                    'timestamp': datetime.now().isoformat()
                })
                
            except Exception as e:
                logger.error(f"Error making predictions: {e}")
                return jsonify({'error': str(e)}), 500
        
        # Configuration Management
        @self.app.route('/api/config', methods=['GET'])
        def get_config():
            """Get current configuration"""
            # Remove sensitive information
            safe_config = self.config.copy()
            integrations = safe_config.get('integrations', {})
            for platform in integrations:
                if 'token' in integrations[platform]:
                    integrations[platform]['token'] = '***'
                if 'password' in integrations[platform]:
                    integrations[platform]['password'] = '***'
            
            return jsonify({
                'success': True,
                'config': safe_config,
                'timestamp': datetime.now().isoformat()
            })
        
        @self.app.route('/api/config', methods=['POST'])
        def update_config():
            """Update configuration (partial updates supported)"""
            try:
                data = request.get_json()
                
                # Update configuration (in-memory only for this example)
                # In production, this would update the config file
                def update_dict(target, source):
                    for key, value in source.items():
                        if isinstance(value, dict) and key in target:
                            update_dict(target[key], value)
                        else:
                            target[key] = value
                
                update_dict(self.config, data)
                
                return jsonify({
                    'success': True,
                    'message': 'Configuration updated',
                    'timestamp': datetime.now().isoformat()
                })
                
            except Exception as e:
                logger.error(f"Error updating config: {e}")
                return jsonify({'error': str(e)}), 500
        
        # Webhook endpoints for CI/CD integrations
        @self.app.route('/webhooks/github', methods=['POST'])
        @async_route
        async def github_webhook():
            """Handle GitHub webhook events"""
            try:
                data = request.get_json()
                
                # Verify webhook signature (simplified)
                # In production, verify GitHub signature
                
                action = data.get('action')
                if action in ['opened', 'synchronize', 'reopened']:
                    # Pull request events
                    pr = data.get('pull_request', {})
                    repo = data.get('repository', {}).get('full_name')
                    
                    if repo:
                        # Trigger optimization analysis
                        build_data = {
                            'build_id': f"github_pr_{pr.get('number', 'unknown')}",
                            'repository': repo,
                            'branch': pr.get('head', {}).get('ref', 'main'),
                            'build_type': 'pull_request',
                            'commit_count': pr.get('commits', 1),
                            'file_changes': pr.get('changed_files', 0)
                        }
                        
                        plan = await self.optimizer.optimize_build_request(build_data)
                        
                        return jsonify({
                            'success': True,
                            'message': 'Webhook processed',
                            'optimization_applied': True,
                            'build_id': plan.build_id
                        })
                
                return jsonify({'success': True, 'message': 'Webhook received'})
                
            except Exception as e:
                logger.error(f"Error processing GitHub webhook: {e}")
                return jsonify({'error': str(e)}), 500
        
        @self.app.route('/webhooks/gitlab', methods=['POST'])
        @async_route
        async def gitlab_webhook():
            """Handle GitLab webhook events"""
            try:
                data = request.get_json()
                
                object_kind = data.get('object_kind')
                if object_kind == 'merge_request':
                    mr = data.get('object_attributes', {})
                    project = data.get('project', {})
                    
                    if mr.get('action') in ['open', 'update']:
                        build_data = {
                            'build_id': f"gitlab_mr_{mr.get('iid', 'unknown')}",
                            'repository': project.get('path_with_namespace'),
                            'branch': mr.get('source_branch', 'main'),
                            'build_type': 'merge_request'
                        }
                        
                        plan = await self.optimizer.optimize_build_request(build_data)
                        
                        return jsonify({
                            'success': True,
                            'message': 'GitLab webhook processed',
                            'optimization_applied': True,
                            'build_id': plan.build_id
                        })
                
                return jsonify({'success': True, 'message': 'GitLab webhook received'})
                
            except Exception as e:
                logger.error(f"Error processing GitLab webhook: {e}")
                return jsonify({'error': str(e)}), 500
        
        # Error handlers
        @self.app.errorhandler(404)
        def not_found(error):
            return jsonify({'error': 'Endpoint not found'}), 404
        
        @self.app.errorhandler(500)
        def internal_error(error):
            return jsonify({'error': 'Internal server error'}), 500
    
    def run(self, threaded=True):
        """Run the Flask application"""
        logger.info(f"Starting API server on {self.host}:{self.port}")
        self.app.run(
            host=self.host,
            port=self.port,
            debug=self.debug,
            threaded=threaded
        )


# Main entry point for testing
if __name__ == "__main__":
    # Create and run the API
    api = OptimizerAPI()
    
    # For testing without full optimizer
    class MockOptimizer:
        def __init__(self):
            self.is_running = True
        
        async def optimize_build_request(self, build_data):
            from .pipeline_optimizer import BuildOptimizationPlan
            return BuildOptimizationPlan(
                build_id=build_data.get('build_id', 'test'),
                predicted_duration=300,
                recommended_resources={'cpu': 1.0, 'memory': 1024},
                caching_strategy={'cache_dependencies': True},
                parallelization_plan={'parallel_jobs': 2},
                runner_allocation={'runner_type': 'standard'},
                estimated_savings={'time_savings_seconds': 60}
            )
        
        async def get_pipeline_analysis(self, repo, branch):
            from .pipeline_optimizer import PipelineAnalysis
            return PipelineAnalysis(
                pipeline_id=f"{repo}:{branch}",
                repository=repo,
                branch=branch,
                current_performance={'avg_duration': 600},
                bottlenecks=[],
                recommendations=[],
                overall_score=75.0,
                potential_improvements={},
                analysis_timestamp=datetime.now()
            )
    
    # Set mock optimizer for testing
    # api.set_optimizer(MockOptimizer())
    
    print("API endpoints:")
    print("- GET  /health")
    print("- GET  /api/info")
    print("- POST /api/optimize")
    print("- POST /api/analyze")
    print("- GET  /api/status")
    print("- GET  /api/recommendations")
    print("- GET  /api/scaling/status")
    print("- POST /api/scaling/scale")
    print("- GET  /api/metrics/summary")
    print("- POST /api/metrics/collect")
    print("- GET  /api/models/status")
    print("- POST /api/models/retrain")
    print("- POST /api/models/predict")
    print("- GET  /api/config")
    print("- POST /api/config")
    print("- POST /webhooks/github")
    print("- POST /webhooks/gitlab")
    
    api.run()