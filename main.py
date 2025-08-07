#!/usr/bin/env python3
"""
Smart CI/CD Pipeline Optimizer - Main Application

This is the main entry point for the Smart CI/CD Pipeline Optimizer.
It orchestrates all components including data collection, ML models,
auto-scaling, and the web dashboard.
"""

import asyncio
import logging
import os
import signal
import sys
import threading
import time
from pathlib import Path

# Add src directory to path
sys.path.insert(0, str(Path(__file__).parent / 'src'))

from src.pipeline_optimizer import SmartPipelineOptimizer
from src.api import OptimizerAPI

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/optimizer.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class OptimizerApplication:
    """Main application class for the Smart CI/CD Pipeline Optimizer"""
    
    def __init__(self, config_path: str = "config.yaml"):
        self.config_path = config_path
        self.optimizer = None
        self.api = None
        self.running = False
        
        # Create logs directory
        os.makedirs('logs', exist_ok=True)
        
        # Setup signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals gracefully"""
        logger.info(f"Received signal {signum}, initiating graceful shutdown...")
        self.stop()
    
    async def start(self):
        """Start the optimizer application"""
        try:
            logger.info("Starting Smart CI/CD Pipeline Optimizer...")
            
            # Initialize components
            await self._initialize_components()
            
            # Start the optimization engine
            logger.info("Starting optimization engine...")
            self.running = True
            
            # Start API server in a separate thread
            api_thread = threading.Thread(target=self._start_api_server)
            api_thread.daemon = True
            api_thread.start()
            
            # Start the main optimization engine
            await self.optimizer.start_optimization_engine()
            
        except Exception as e:
            logger.error(f"Error starting application: {e}")
            raise
    
    async def _initialize_components(self):
        """Initialize all application components"""
        try:
            # Initialize the main optimizer
            logger.info("Initializing pipeline optimizer...")
            self.optimizer = SmartPipelineOptimizer(self.config_path)
            
            # Initialize the API
            logger.info("Initializing API server...")
            self.api = OptimizerAPI(self.config_path)
            self.api.set_optimizer(self.optimizer)
            
            logger.info("All components initialized successfully")
            
        except Exception as e:
            logger.error(f"Error initializing components: {e}")
            raise
    
    def _start_api_server(self):
        """Start the API server in a separate thread"""
        try:
            logger.info("Starting API server...")
            self.api.run(threaded=True)
        except Exception as e:
            logger.error(f"Error starting API server: {e}")
    
    def stop(self):
        """Stop the optimizer application"""
        if self.running:
            logger.info("Stopping Smart CI/CD Pipeline Optimizer...")
            self.running = False
            
            if self.optimizer:
                self.optimizer.stop_optimization_engine()
            
            logger.info("Application stopped")
            sys.exit(0)
    
    async def health_check(self):
        """Perform a health check of all components"""
        health_status = {
            'optimizer': False,
            'api': False,
            'database': False,
            'models': False
        }
        
        try:
            # Check optimizer
            if self.optimizer and self.optimizer.is_running:
                health_status['optimizer'] = True
            
            # Check API
            if self.api:
                health_status['api'] = True
            
            # Check database (simplified)
            try:
                from src.data_collector import DatabaseManager
                db = DatabaseManager()
                # Try a simple query
                builds = db.get_recent_builds(1)
                health_status['database'] = True
            except Exception:
                pass
            
            # Check models
            if self.optimizer and self.optimizer.ml_manager:
                model_status = self.optimizer.ml_manager.get_model_status()
                health_status['models'] = any(
                    status.get('trained', False) 
                    for status in model_status.values()
                )
            
        except Exception as e:
            logger.error(f"Error during health check: {e}")
        
        return health_status


async def main():
    """Main function"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Smart CI/CD Pipeline Optimizer')
    parser.add_argument('--config', default='config.yaml', help='Configuration file path')
    parser.add_argument('--health-check', action='store_true', help='Perform health check and exit')
    parser.add_argument('--test-mode', action='store_true', help='Run in test mode (limited functionality)')
    
    args = parser.parse_args()
    
    # Create application instance
    app = OptimizerApplication(args.config)
    
    if args.health_check:
        # Perform health check
        logger.info("Performing health check...")
        await app._initialize_components()
        health = await app.health_check()
        
        print("Health Check Results:")
        for component, status in health.items():
            status_text = "✓ Healthy" if status else "✗ Unhealthy"
            print(f"  {component.title()}: {status_text}")
        
        # Exit with appropriate code
        all_healthy = all(health.values())
        sys.exit(0 if all_healthy else 1)
    
    if args.test_mode:
        logger.info("Running in test mode...")
        # Initialize components only
        await app._initialize_components()
        
        # Run some basic tests
        print("Test Mode - Basic Operations:")
        
        # Test optimization
        test_build = {
            'build_id': 'test_123',
            'repository': 'test/repo',
            'branch': 'main',
            'test_count': 50,
            'file_changes': 10,
            'build_type': 'test'
        }
        
        try:
            plan = await app.optimizer.optimize_build_request(test_build)
            print(f"✓ Build optimization test passed - predicted duration: {plan.predicted_duration:.1f}s")
        except Exception as e:
            print(f"✗ Build optimization test failed: {e}")
        
        # Test pipeline analysis
        try:
            analysis = await app.optimizer.get_pipeline_analysis('test/repo')
            print(f"✓ Pipeline analysis test passed - score: {analysis.overall_score:.1f}")
        except Exception as e:
            print(f"✗ Pipeline analysis test failed: {e}")
        
        # Test status
        try:
            status = await app.optimizer.get_optimization_status()
            print(f"✓ Status check test passed - engine running: {status['engine_running']}")
        except Exception as e:
            print(f"✗ Status check test failed: {e}")
        
        print("Test mode completed")
        return
    
    # Normal startup
    try:
        await app.start()
    except KeyboardInterrupt:
        logger.info("Received keyboard interrupt")
        app.stop()
    except Exception as e:
        logger.error(f"Application error: {e}")
        app.stop()
        sys.exit(1)


if __name__ == "__main__":
    # Create event loop and run
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Shutting down...")
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        sys.exit(1)