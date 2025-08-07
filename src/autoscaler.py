"""
Auto-scaling System for CI/CD Runners

This module provides intelligent auto-scaling capabilities for CI/CD runners
across different platforms including Kubernetes, AWS, GCP, and Azure.
"""

import asyncio
import logging
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
import yaml
import json
import os
from dataclasses import dataclass
from enum import Enum
import requests
from abc import ABC, abstractmethod

# Kubernetes client imports
try:
    from kubernetes import client, config, watch
    from kubernetes.client.rest import ApiException
    HAS_KUBERNETES = True
except ImportError:
    HAS_KUBERNETES = False
    logging.warning("Kubernetes client not available. Install with: pip install kubernetes")

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ScalingAction(Enum):
    """Scaling actions"""
    SCALE_UP = "scale_up"
    SCALE_DOWN = "scale_down"
    NO_ACTION = "no_action"


@dataclass
class RunnerMetrics:
    """Metrics for a runner instance"""
    runner_id: str
    cpu_usage: float  # Percentage
    memory_usage: float  # Percentage
    queue_length: int
    active_jobs: int
    last_activity: datetime
    runner_type: str
    provider: str


@dataclass
class ScalingDecision:
    """Decision for scaling action"""
    action: ScalingAction
    target_count: int
    current_count: int
    reason: str
    confidence: float
    estimated_cost_impact: Optional[float] = None


class ScalingProvider(ABC):
    """Abstract base class for scaling providers"""
    
    @abstractmethod
    async def get_current_capacity(self) -> int:
        """Get current number of runners"""
        pass
    
    @abstractmethod
    async def scale_to(self, target_count: int) -> bool:
        """Scale to target number of runners"""
        pass
    
    @abstractmethod
    async def get_runner_metrics(self) -> List[RunnerMetrics]:
        """Get metrics for all runners"""
        pass
    
    @abstractmethod
    async def get_queue_metrics(self) -> Dict[str, Any]:
        """Get queue metrics"""
        pass


class KubernetesScaler(ScalingProvider):
    """Kubernetes-based auto-scaler for CI/CD runners"""
    
    def __init__(self, config_dict: Dict[str, Any]):
        if not HAS_KUBERNETES:
            raise ImportError("Kubernetes client not available")
        
        self.namespace = config_dict.get('namespace', 'cicd-runners')
        self.deployment_name = config_dict.get('deployment_name', 'cicd-runner')
        self.min_replicas = config_dict.get('min_replicas', 1)
        self.max_replicas = config_dict.get('max_replicas', 10)
        
        # Initialize Kubernetes client
        try:
            config.load_incluster_config()
        except:
            config.load_kube_config()
        
        self.apps_v1 = client.AppsV1Api()
        self.core_v1 = client.CoreV1Api()
        self.metrics_client = None
        
        # Try to initialize metrics client
        try:
            from kubernetes.client import CustomObjectsApi
            self.metrics_client = CustomObjectsApi()
        except:
            logger.warning("Metrics API not available")
    
    async def get_current_capacity(self) -> int:
        """Get current number of runner replicas"""
        try:
            deployment = self.apps_v1.read_namespaced_deployment(
                name=self.deployment_name,
                namespace=self.namespace
            )
            return deployment.spec.replicas or 0
        except ApiException as e:
            logger.error(f"Error getting current capacity: {e}")
            return 0
    
    async def scale_to(self, target_count: int) -> bool:
        """Scale deployment to target replica count"""
        target_count = max(self.min_replicas, min(target_count, self.max_replicas))
        
        try:
            # Update deployment replicas
            body = {'spec': {'replicas': target_count}}
            self.apps_v1.patch_namespaced_deployment(
                name=self.deployment_name,
                namespace=self.namespace,
                body=body
            )
            
            logger.info(f"Scaled {self.deployment_name} to {target_count} replicas")
            return True
            
        except ApiException as e:
            logger.error(f"Error scaling deployment: {e}")
            return False
    
    async def get_runner_metrics(self) -> List[RunnerMetrics]:
        """Get metrics for all runner pods"""
        metrics = []
        
        try:
            # Get pods
            pods = self.core_v1.list_namespaced_pod(
                namespace=self.namespace,
                label_selector=f"app={self.deployment_name}"
            )
            
            for pod in pods.items:
                if pod.status.phase == 'Running':
                    runner_metrics = await self._get_pod_metrics(pod)
                    if runner_metrics:
                        metrics.append(runner_metrics)
        
        except ApiException as e:
            logger.error(f"Error getting runner metrics: {e}")
        
        return metrics
    
    async def _get_pod_metrics(self, pod) -> Optional[RunnerMetrics]:
        """Get metrics for a specific pod"""
        try:
            # Try to get metrics from metrics server
            cpu_usage = 0.0
            memory_usage = 0.0
            
            if self.metrics_client:
                try:
                    metrics = self.metrics_client.get_namespaced_custom_object(
                        group="metrics.k8s.io",
                        version="v1beta1",
                        namespace=self.namespace,
                        plural="pods",
                        name=pod.metadata.name
                    )
                    
                    # Parse CPU and memory usage
                    containers = metrics.get('containers', [])
                    if containers:
                        cpu_str = containers[0].get('usage', {}).get('cpu', '0')
                        memory_str = containers[0].get('usage', {}).get('memory', '0')
                        
                        # Convert CPU (e.g., "100m" -> 0.1 cores)
                        if cpu_str.endswith('m'):
                            cpu_usage = float(cpu_str[:-1]) / 1000
                        else:
                            cpu_usage = float(cpu_str)
                        
                        # Convert memory (e.g., "100Mi" -> MB)
                        if memory_str.endswith('Ki'):
                            memory_usage = float(memory_str[:-2]) / 1024
                        elif memory_str.endswith('Mi'):
                            memory_usage = float(memory_str[:-2])
                        elif memory_str.endswith('Gi'):
                            memory_usage = float(memory_str[:-2]) * 1024
                        
                except Exception as e:
                    logger.warning(f"Could not get pod metrics: {e}")
            
            return RunnerMetrics(
                runner_id=pod.metadata.name,
                cpu_usage=cpu_usage * 100,  # Convert to percentage
                memory_usage=memory_usage,
                queue_length=0,  # Would need to query job queue
                active_jobs=0,   # Would need to check running jobs
                last_activity=datetime.now(),
                runner_type="kubernetes",
                provider="kubernetes"
            )
            
        except Exception as e:
            logger.error(f"Error getting pod metrics for {pod.metadata.name}: {e}")
            return None
    
    async def get_queue_metrics(self) -> Dict[str, Any]:
        """Get queue metrics (simplified implementation)"""
        # In a real implementation, this would query your CI/CD system's queue
        return {
            'total_queued': 0,
            'avg_wait_time': 0,
            'pending_jobs': []
        }


class CloudScaler(ScalingProvider):
    """Generic cloud provider scaler (AWS/GCP/Azure)"""
    
    def __init__(self, provider: str, config_dict: Dict[str, Any]):
        self.provider = provider
        self.config = config_dict
        self.min_instances = config_dict.get('min_instances', 1)
        self.max_instances = config_dict.get('max_instances', 10)
        
        # Initialize provider-specific clients
        if provider == 'aws':
            self._init_aws_client()
        elif provider == 'gcp':
            self._init_gcp_client()
        elif provider == 'azure':
            self._init_azure_client()
        else:
            raise ValueError(f"Unsupported cloud provider: {provider}")
    
    def _init_aws_client(self):
        """Initialize AWS clients"""
        try:
            import boto3
            self.ec2 = boto3.client('ec2')
            self.autoscaling = boto3.client('autoscaling')
        except ImportError:
            logger.error("boto3 not available for AWS scaling")
    
    def _init_gcp_client(self):
        """Initialize GCP clients"""
        try:
            from google.cloud import compute_v1
            self.compute_client = compute_v1.InstancesClient()
        except ImportError:
            logger.error("google-cloud-compute not available for GCP scaling")
    
    def _init_azure_client(self):
        """Initialize Azure clients"""
        try:
            from azure.identity import DefaultAzureCredential
            from azure.mgmt.compute import ComputeManagementClient
            credential = DefaultAzureCredential()
            self.compute_client = ComputeManagementClient(
                credential, 
                self.config.get('subscription_id')
            )
        except ImportError:
            logger.error("azure-mgmt-compute not available for Azure scaling")
    
    async def get_current_capacity(self) -> int:
        """Get current number of instances"""
        if self.provider == 'aws':
            return await self._get_aws_capacity()
        elif self.provider == 'gcp':
            return await self._get_gcp_capacity()
        elif self.provider == 'azure':
            return await self._get_azure_capacity()
        return 0
    
    async def scale_to(self, target_count: int) -> bool:
        """Scale to target number of instances"""
        target_count = max(self.min_instances, min(target_count, self.max_instances))
        
        if self.provider == 'aws':
            return await self._scale_aws(target_count)
        elif self.provider == 'gcp':
            return await self._scale_gcp(target_count)
        elif self.provider == 'azure':
            return await self._scale_azure(target_count)
        return False
    
    async def get_runner_metrics(self) -> List[RunnerMetrics]:
        """Get metrics for all runner instances"""
        # Implementation would vary by provider
        return []
    
    async def get_queue_metrics(self) -> Dict[str, Any]:
        """Get queue metrics"""
        return {'total_queued': 0, 'avg_wait_time': 0}
    
    async def _get_aws_capacity(self) -> int:
        """Get current AWS Auto Scaling Group capacity"""
        try:
            asg_name = self.config.get('auto_scaling_group_name')
            response = self.autoscaling.describe_auto_scaling_groups(
                AutoScalingGroupNames=[asg_name]
            )
            
            if response['AutoScalingGroups']:
                return response['AutoScalingGroups'][0]['DesiredCapacity']
        except Exception as e:
            logger.error(f"Error getting AWS capacity: {e}")
        return 0
    
    async def _scale_aws(self, target_count: int) -> bool:
        """Scale AWS Auto Scaling Group"""
        try:
            asg_name = self.config.get('auto_scaling_group_name')
            self.autoscaling.set_desired_capacity(
                AutoScalingGroupName=asg_name,
                DesiredCapacity=target_count,
                HonorCooldown=True
            )
            logger.info(f"Scaled AWS ASG {asg_name} to {target_count} instances")
            return True
        except Exception as e:
            logger.error(f"Error scaling AWS ASG: {e}")
            return False
    
    async def _get_gcp_capacity(self) -> int:
        """Get current GCP instance group capacity"""
        # Implementation for GCP Managed Instance Groups
        return 0
    
    async def _scale_gcp(self, target_count: int) -> bool:
        """Scale GCP Managed Instance Group"""
        # Implementation for GCP scaling
        return False
    
    async def _get_azure_capacity(self) -> int:
        """Get current Azure VM Scale Set capacity"""
        # Implementation for Azure VM Scale Sets
        return 0
    
    async def _scale_azure(self, target_count: int) -> bool:
        """Scale Azure VM Scale Set"""
        # Implementation for Azure scaling
        return False


class ScalingDecisionEngine:
    """Intelligent scaling decision engine"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.scaling_config = config.get('autoscaling', {})
        self.scale_up_cooldown = self.scaling_config.get('scale_up_cooldown', 300)
        self.scale_down_cooldown = self.scaling_config.get('scale_down_cooldown', 900)
        self.target_cpu_utilization = self.scaling_config.get('target_cpu_utilization', 70)
        
        # Track last scaling actions
        self.last_scale_up = None
        self.last_scale_down = None
    
    async def make_scaling_decision(
        self, 
        current_metrics: List[RunnerMetrics],
        queue_metrics: Dict[str, Any],
        current_capacity: int,
        ml_predictions: Optional[Dict[str, Any]] = None
    ) -> ScalingDecision:
        """Make intelligent scaling decision based on metrics and ML predictions"""
        
        # Basic metrics analysis
        avg_cpu = sum(m.cpu_usage for m in current_metrics) / len(current_metrics) if current_metrics else 0
        avg_memory = sum(m.memory_usage for m in current_metrics) / len(current_metrics) if current_metrics else 0
        total_queue_length = queue_metrics.get('total_queued', 0)
        
        # Check cooldown periods
        now = datetime.now()
        if self.last_scale_up and (now - self.last_scale_up).total_seconds() < self.scale_up_cooldown:
            return ScalingDecision(
                action=ScalingAction.NO_ACTION,
                target_count=current_capacity,
                current_count=current_capacity,
                reason="Scale up cooldown active",
                confidence=1.0
            )
        
        if self.last_scale_down and (now - self.last_scale_down).total_seconds() < self.scale_down_cooldown:
            return ScalingDecision(
                action=ScalingAction.NO_ACTION,
                target_count=current_capacity,
                current_count=current_capacity,
                reason="Scale down cooldown active",
                confidence=1.0
            )
        
        # Calculate scaling factors
        cpu_factor = avg_cpu / self.target_cpu_utilization
        queue_factor = 1.0 + (total_queue_length * 0.1)  # Each queued job adds 10%
        
        # ML-enhanced decision making
        ml_factor = 1.0
        if ml_predictions:
            predicted_load = ml_predictions.get('predicted_build_time', 0)
            predicted_queue = ml_predictions.get('predicted_queue_length', 0)
            ml_factor = 1.0 + (predicted_load / 3600) + (predicted_queue * 0.05)
        
        # Combined scaling factor
        scaling_factor = max(cpu_factor, queue_factor, ml_factor)
        
        # Determine target capacity
        target_capacity = int(current_capacity * scaling_factor)
        target_capacity = max(1, min(target_capacity, 20))  # Reasonable bounds
        
        # Make decision
        if target_capacity > current_capacity:
            action = ScalingAction.SCALE_UP
            reason = self._get_scale_up_reason(avg_cpu, total_queue_length, ml_predictions)
            confidence = min(0.9, scaling_factor - 1.0)
            self.last_scale_up = now
            
        elif target_capacity < current_capacity:
            # Be more conservative about scaling down
            if avg_cpu < self.target_cpu_utilization * 0.5 and total_queue_length == 0:
                action = ScalingAction.SCALE_DOWN
                reason = f"Low resource utilization (CPU: {avg_cpu:.1f}%, Queue: {total_queue_length})"
                confidence = min(0.8, 1.0 - (avg_cpu / self.target_cpu_utilization))
                self.last_scale_down = now
            else:
                action = ScalingAction.NO_ACTION
                target_capacity = current_capacity
                reason = "Conservative scaling down"
                confidence = 0.3
        else:
            action = ScalingAction.NO_ACTION
            reason = "Optimal capacity"
            confidence = 0.9
        
        return ScalingDecision(
            action=action,
            target_count=target_capacity,
            current_count=current_capacity,
            reason=reason,
            confidence=confidence,
            estimated_cost_impact=self._estimate_cost_impact(current_capacity, target_capacity)
        )
    
    def _get_scale_up_reason(self, avg_cpu: float, queue_length: int, ml_predictions: Optional[Dict]) -> str:
        """Generate human-readable reason for scaling up"""
        reasons = []
        
        if avg_cpu > self.target_cpu_utilization:
            reasons.append(f"High CPU utilization ({avg_cpu:.1f}%)")
        
        if queue_length > 0:
            reasons.append(f"Queue backlog ({queue_length} jobs)")
        
        if ml_predictions and ml_predictions.get('predicted_queue_length', 0) > 5:
            reasons.append("ML predicts increased demand")
        
        return "; ".join(reasons) if reasons else "Proactive scaling"
    
    def _estimate_cost_impact(self, current: int, target: int) -> float:
        """Estimate cost impact of scaling decision"""
        # Simplified cost estimation (would use actual cloud pricing in production)
        cost_per_instance_hour = 0.10  # $0.10 per hour per instance
        hours_estimate = 1.0  # Assume 1 hour impact
        
        return (target - current) * cost_per_instance_hour * hours_estimate


class AutoScaler:
    """Main auto-scaling orchestrator"""
    
    def __init__(self, config_path: str = "config.yaml"):
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        
        self.scaling_providers = []
        self.decision_engine = ScalingDecisionEngine(self.config)
        self.is_running = False
        
        # Initialize ML model manager for predictions
        try:
            from .ml_models import ModelManager
            self.ml_manager = ModelManager(config_path)
        except ImportError:
            self.ml_manager = None
            logger.warning("ML models not available for enhanced scaling decisions")
        
        # Initialize scaling providers
        self._init_providers()
    
    def _init_providers(self):
        """Initialize scaling providers based on configuration"""
        autoscaling_config = self.config.get('autoscaling', {})
        providers = autoscaling_config.get('providers', {})
        
        # Kubernetes provider
        if providers.get('kubernetes', {}).get('enabled', False):
            try:
                k8s_scaler = KubernetesScaler(providers['kubernetes'])
                self.scaling_providers.append(('kubernetes', k8s_scaler))
                logger.info("Initialized Kubernetes scaler")
            except Exception as e:
                logger.error(f"Failed to initialize Kubernetes scaler: {e}")
        
        # AWS provider
        if providers.get('aws', {}).get('enabled', False):
            try:
                aws_scaler = CloudScaler('aws', providers['aws'])
                self.scaling_providers.append(('aws', aws_scaler))
                logger.info("Initialized AWS scaler")
            except Exception as e:
                logger.error(f"Failed to initialize AWS scaler: {e}")
        
        # GCP provider
        if providers.get('gcp', {}).get('enabled', False):
            try:
                gcp_scaler = CloudScaler('gcp', providers['gcp'])
                self.scaling_providers.append(('gcp', gcp_scaler))
                logger.info("Initialized GCP scaler")
            except Exception as e:
                logger.error(f"Failed to initialize GCP scaler: {e}")
    
    async def start_autoscaling(self, check_interval: int = 60):
        """Start the auto-scaling loop"""
        self.is_running = True
        logger.info(f"Starting auto-scaler with {len(self.scaling_providers)} providers")
        
        while self.is_running:
            try:
                await self._scaling_loop()
                await asyncio.sleep(check_interval)
            except Exception as e:
                logger.error(f"Error in scaling loop: {e}")
                await asyncio.sleep(30)  # Shorter retry interval on error
    
    def stop_autoscaling(self):
        """Stop the auto-scaling loop"""
        self.is_running = False
        logger.info("Stopping auto-scaler")
    
    async def _scaling_loop(self):
        """Main scaling decision and execution loop"""
        for provider_name, provider in self.scaling_providers:
            try:
                # Gather metrics
                current_capacity = await provider.get_current_capacity()
                runner_metrics = await provider.get_runner_metrics()
                queue_metrics = await provider.get_queue_metrics()
                
                # Get ML predictions if available
                ml_predictions = None
                if self.ml_manager:
                    try:
                        # Create a sample build data for prediction
                        sample_build = {
                            'test_count': 50,
                            'file_changes': 10,
                            'commit_count': 2,
                            'build_type': 'push',
                            'start_time': datetime.now()
                        }
                        
                        predicted_time = self.ml_manager.predict_build_time(sample_build)
                        ml_predictions = {
                            'predicted_build_time': predicted_time,
                            'predicted_queue_length': len(queue_metrics.get('pending_jobs', []))
                        }
                    except Exception as e:
                        logger.warning(f"Error getting ML predictions: {e}")
                
                # Make scaling decision
                decision = await self.decision_engine.make_scaling_decision(
                    runner_metrics, queue_metrics, current_capacity, ml_predictions
                )
                
                # Log decision
                logger.info(
                    f"[{provider_name}] Scaling decision: {decision.action.value} "
                    f"({decision.current_count} -> {decision.target_count}) "
                    f"Reason: {decision.reason} (Confidence: {decision.confidence:.2f})"
                )
                
                # Execute scaling action
                if decision.action != ScalingAction.NO_ACTION:
                    success = await provider.scale_to(decision.target_count)
                    if success:
                        logger.info(f"[{provider_name}] Successfully scaled to {decision.target_count}")
                    else:
                        logger.error(f"[{provider_name}] Failed to scale to {decision.target_count}")
                
            except Exception as e:
                logger.error(f"Error processing provider {provider_name}: {e}")
    
    async def get_scaling_status(self) -> Dict[str, Any]:
        """Get current scaling status across all providers"""
        status = {
            'is_running': self.is_running,
            'providers': {}
        }
        
        for provider_name, provider in self.scaling_providers:
            try:
                current_capacity = await provider.get_current_capacity()
                runner_metrics = await provider.get_runner_metrics()
                
                status['providers'][provider_name] = {
                    'current_capacity': current_capacity,
                    'active_runners': len(runner_metrics),
                    'avg_cpu_usage': sum(m.cpu_usage for m in runner_metrics) / len(runner_metrics) if runner_metrics else 0,
                    'avg_memory_usage': sum(m.memory_usage for m in runner_metrics) / len(runner_metrics) if runner_metrics else 0
                }
            except Exception as e:
                status['providers'][provider_name] = {'error': str(e)}
        
        return status
    
    async def manual_scale(self, provider_name: str, target_count: int) -> bool:
        """Manually scale a specific provider"""
        for name, provider in self.scaling_providers:
            if name == provider_name:
                logger.info(f"Manual scaling {provider_name} to {target_count}")
                return await provider.scale_to(target_count)
        
        logger.error(f"Provider {provider_name} not found")
        return False


# CLI interface for testing
if __name__ == "__main__":
    import asyncio
    
    async def main():
        # Initialize auto-scaler
        autoscaler = AutoScaler()
        
        # Get initial status
        status = await autoscaler.get_scaling_status()
        print(f"Initial status: {json.dumps(status, indent=2)}")
        
        # Start auto-scaling (would run continuously in production)
        # await autoscaler.start_autoscaling()
        
        # For demo, just show we can run the scaling loop once
        print("Running one scaling loop iteration...")
        await autoscaler._scaling_loop()
        
        print("Auto-scaler demo complete")
    
    asyncio.run(main())