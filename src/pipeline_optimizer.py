"""
Main Pipeline Optimization Engine

This module orchestrates all components of the Smart CI/CD Pipeline Optimizer,
providing intelligent optimization strategies and recommendations.
"""

import asyncio
import logging
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, asdict
from enum import Enum
import yaml
import schedule
import time
from concurrent.futures import ThreadPoolExecutor

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class OptimizationStrategy(Enum):
    """Available optimization strategies"""
    PARALLEL_EXECUTION = "parallel_execution"
    INTELLIGENT_CACHING = "intelligent_caching"
    RESOURCE_OPTIMIZATION = "resource_optimization"
    INTELLIGENT_SCHEDULING = "intelligent_scheduling"
    TEST_PARALLELIZATION = "test_parallelization"
    DEPENDENCY_OPTIMIZATION = "dependency_optimization"


@dataclass
class OptimizationRecommendation:
    """Recommendation for pipeline optimization"""
    strategy: OptimizationStrategy
    description: str
    estimated_time_savings: float  # seconds
    estimated_cost_savings: float  # dollars
    confidence: float  # 0.0 to 1.0
    implementation_effort: str  # low, medium, high
    priority: int  # 1-10, higher is more important
    specific_actions: List[str]
    metrics_before: Dict[str, Any]
    metrics_after: Dict[str, Any]


@dataclass
class PipelineAnalysis:
    """Analysis result for a pipeline"""
    pipeline_id: str
    repository: str
    branch: str
    current_performance: Dict[str, Any]
    bottlenecks: List[Dict[str, Any]]
    recommendations: List[OptimizationRecommendation]
    overall_score: float  # 0-100, higher is better
    potential_improvements: Dict[str, float]
    analysis_timestamp: datetime


@dataclass
class BuildOptimizationPlan:
    """Optimization plan for a specific build"""
    build_id: str
    predicted_duration: float
    recommended_resources: Dict[str, Any]
    caching_strategy: Dict[str, Any]
    parallelization_plan: Dict[str, Any]
    runner_allocation: Dict[str, Any]
    estimated_savings: Dict[str, float]


class PipelineAnalyzer:
    """Analyzes pipeline performance and identifies optimization opportunities"""
    
    def __init__(self, ml_manager, data_collector):
        self.ml_manager = ml_manager
        self.data_collector = data_collector
        
    async def analyze_pipeline(self, repository: str, branch: str = "main", days: int = 30) -> PipelineAnalysis:
        """Perform comprehensive pipeline analysis"""
        logger.info(f"Analyzing pipeline for {repository}:{branch}")
        
        # Get historical data
        builds = await self._get_pipeline_builds(repository, branch, days)
        
        if not builds:
            logger.warning(f"No build data found for {repository}:{branch}")
            return self._create_empty_analysis(repository, branch)
        
        # Analyze current performance
        current_performance = await self._analyze_current_performance(builds)
        
        # Identify bottlenecks
        bottlenecks = await self._identify_bottlenecks(builds)
        
        # Generate recommendations
        recommendations = await self._generate_recommendations(builds, current_performance, bottlenecks)
        
        # Calculate overall score
        overall_score = self._calculate_pipeline_score(current_performance, recommendations)
        
        # Calculate potential improvements
        potential_improvements = self._calculate_potential_improvements(recommendations)
        
        return PipelineAnalysis(
            pipeline_id=f"{repository}:{branch}",
            repository=repository,
            branch=branch,
            current_performance=current_performance,
            bottlenecks=bottlenecks,
            recommendations=recommendations,
            overall_score=overall_score,
            potential_improvements=potential_improvements,
            analysis_timestamp=datetime.now()
        )
    
    async def _get_pipeline_builds(self, repository: str, branch: str, days: int) -> List[Dict]:
        """Get build data for the specified pipeline"""
        try:
            # Use the data collector to get recent builds
            builds = self.data_collector.get_recent_builds(days)
            
            # Filter by repository and branch
            filtered_builds = [
                build for build in builds 
                if build.get('repository') == repository and build.get('branch') == branch
            ]
            
            return filtered_builds
        except Exception as e:
            logger.error(f"Error getting pipeline builds: {e}")
            return []
    
    async def _analyze_current_performance(self, builds: List[Dict]) -> Dict[str, Any]:
        """Analyze current pipeline performance metrics"""
        if not builds:
            return {}
        
        durations = [b['duration'] for b in builds if b.get('duration')]
        success_rate = len([b for b in builds if b.get('status') == 'success']) / len(builds)
        
        test_counts = [b['test_count'] for b in builds if b.get('test_count')]
        failure_rates = [b['test_failures'] / max(b['test_count'], 1) for b in builds if b.get('test_count')]
        
        return {
            'avg_duration': sum(durations) / len(durations) if durations else 0,
            'min_duration': min(durations) if durations else 0,
            'max_duration': max(durations) if durations else 0,
            'success_rate': success_rate,
            'total_builds': len(builds),
            'avg_test_count': sum(test_counts) / len(test_counts) if test_counts else 0,
            'avg_test_failure_rate': sum(failure_rates) / len(failure_rates) if failure_rates else 0,
            'build_frequency': len(builds) / 30,  # builds per day
            'cache_utilization': 0.0,  # Would need cache metrics
            'resource_efficiency': 0.0  # Would need resource metrics
        }
    
    async def _identify_bottlenecks(self, builds: List[Dict]) -> List[Dict[str, Any]]:
        """Identify performance bottlenecks in the pipeline"""
        bottlenecks = []
        
        if not builds:
            return bottlenecks
        
        durations = [b['duration'] for b in builds if b.get('duration')]
        if durations:
            avg_duration = sum(durations) / len(durations)
            max_duration = max(durations)
            
            # Long build times
            if avg_duration > 1800:  # 30 minutes
                bottlenecks.append({
                    'type': 'long_build_times',
                    'severity': 'high' if avg_duration > 3600 else 'medium',
                    'description': f'Average build time is {avg_duration/60:.1f} minutes',
                    'impact': 'Developer productivity and deployment speed',
                    'suggested_fix': 'Implement parallel execution and caching'
                })
        
        # High test failure rate
        failure_rates = [b['test_failures'] / max(b['test_count'], 1) for b in builds if b.get('test_count')]
        if failure_rates:
            avg_failure_rate = sum(failure_rates) / len(failure_rates)
            if avg_failure_rate > 0.1:  # 10% failure rate
                bottlenecks.append({
                    'type': 'high_test_failure_rate',
                    'severity': 'high' if avg_failure_rate > 0.2 else 'medium',
                    'description': f'Test failure rate is {avg_failure_rate*100:.1f}%',
                    'impact': 'Build reliability and developer confidence',
                    'suggested_fix': 'Improve test stability and add retry mechanisms'
                })
        
        # Inconsistent build times
        if durations and len(durations) > 5:
            duration_variance = sum((d - sum(durations)/len(durations))**2 for d in durations) / len(durations)
            if duration_variance > 900:  # High variance
                bottlenecks.append({
                    'type': 'inconsistent_build_times',
                    'severity': 'medium',
                    'description': 'Build times are highly variable',
                    'impact': 'Unpredictable deployment schedules',
                    'suggested_fix': 'Standardize build environment and optimize resource allocation'
                })
        
        # Low success rate
        success_rate = len([b for b in builds if b.get('status') == 'success']) / len(builds)
        if success_rate < 0.8:  # 80% success rate
            bottlenecks.append({
                'type': 'low_success_rate',
                'severity': 'high',
                'description': f'Success rate is only {success_rate*100:.1f}%',
                'impact': 'Development velocity and team morale',
                'suggested_fix': 'Investigate and fix common failure causes'
            })
        
        return bottlenecks
    
    async def _generate_recommendations(
        self, 
        builds: List[Dict], 
        performance: Dict[str, Any], 
        bottlenecks: List[Dict]
    ) -> List[OptimizationRecommendation]:
        """Generate optimization recommendations based on analysis"""
        recommendations = []
        
        avg_duration = performance.get('avg_duration', 0)
        success_rate = performance.get('success_rate', 1.0)
        
        # Parallel execution recommendation
        if avg_duration > 600:  # 10 minutes
            recommendations.append(OptimizationRecommendation(
                strategy=OptimizationStrategy.PARALLEL_EXECUTION,
                description="Implement parallel job execution to reduce build times",
                estimated_time_savings=avg_duration * 0.4,  # 40% reduction
                estimated_cost_savings=5.0,  # per build
                confidence=0.8,
                implementation_effort="medium",
                priority=8,
                specific_actions=[
                    "Split tests into parallel jobs",
                    "Run linting and building in parallel",
                    "Use matrix builds for multiple environments"
                ],
                metrics_before={"avg_duration": avg_duration},
                metrics_after={"avg_duration": avg_duration * 0.6}
            ))
        
        # Intelligent caching recommendation
        if avg_duration > 300:  # 5 minutes
            recommendations.append(OptimizationRecommendation(
                strategy=OptimizationStrategy.INTELLIGENT_CACHING,
                description="Implement smart caching for dependencies and build artifacts",
                estimated_time_savings=avg_duration * 0.3,  # 30% reduction
                estimated_cost_savings=3.0,
                confidence=0.9,
                implementation_effort="low",
                priority=9,
                specific_actions=[
                    "Cache package dependencies",
                    "Cache build artifacts between stages",
                    "Implement incremental builds",
                    "Use Docker layer caching"
                ],
                metrics_before={"avg_duration": avg_duration},
                metrics_after={"avg_duration": avg_duration * 0.7}
            ))
        
        # Resource optimization recommendation
        if len(builds) > 10:
            recommendations.append(OptimizationRecommendation(
                strategy=OptimizationStrategy.RESOURCE_OPTIMIZATION,
                description="Optimize resource allocation based on build requirements",
                estimated_time_savings=avg_duration * 0.15,  # 15% reduction
                estimated_cost_savings=8.0,
                confidence=0.7,
                implementation_effort="medium",
                priority=6,
                specific_actions=[
                    "Use ML-predicted resource requirements",
                    "Implement dynamic resource scaling",
                    "Optimize runner selection"
                ],
                metrics_before={"resource_efficiency": 0.6},
                metrics_after={"resource_efficiency": 0.85}
            ))
        
        # Test parallelization for large test suites
        avg_test_count = performance.get('avg_test_count', 0)
        if avg_test_count > 100:
            recommendations.append(OptimizationRecommendation(
                strategy=OptimizationStrategy.TEST_PARALLELIZATION,
                description="Parallelize test execution across multiple runners",
                estimated_time_savings=avg_duration * 0.5,  # 50% reduction in test time
                estimated_cost_savings=4.0,
                confidence=0.85,
                implementation_effort="medium",
                priority=7,
                specific_actions=[
                    "Split tests by type (unit, integration, e2e)",
                    "Use test sharding",
                    "Implement smart test selection"
                ],
                metrics_before={"test_duration": avg_duration * 0.7},
                metrics_after={"test_duration": avg_duration * 0.35}
            ))
        
        # Intelligent scheduling for busy repositories
        build_frequency = performance.get('build_frequency', 0)
        if build_frequency > 10:  # More than 10 builds per day
            recommendations.append(OptimizationRecommendation(
                strategy=OptimizationStrategy.INTELLIGENT_SCHEDULING,
                description="Implement intelligent build scheduling and batching",
                estimated_time_savings=300,  # 5 minutes saved per build
                estimated_cost_savings=2.0,
                confidence=0.75,
                implementation_effort="high",
                priority=5,
                specific_actions=[
                    "Batch similar builds",
                    "Prioritize critical branches",
                    "Implement build queuing optimization"
                ],
                metrics_before={"queue_wait_time": 180},
                metrics_after={"queue_wait_time": 60}
            ))
        
        # Sort recommendations by priority
        recommendations.sort(key=lambda x: x.priority, reverse=True)
        
        return recommendations
    
    def _calculate_pipeline_score(self, performance: Dict[str, Any], recommendations: List) -> float:
        """Calculate overall pipeline efficiency score (0-100)"""
        score = 100.0
        
        # Deduct points for performance issues
        avg_duration = performance.get('avg_duration', 0)
        if avg_duration > 1800:  # 30 minutes
            score -= 30
        elif avg_duration > 900:  # 15 minutes
            score -= 15
        elif avg_duration > 300:  # 5 minutes
            score -= 5
        
        success_rate = performance.get('success_rate', 1.0)
        score -= (1.0 - success_rate) * 50  # Deduct up to 50 points for low success rate
        
        # Deduct points for high-priority recommendations
        for rec in recommendations:
            if rec.priority >= 8:
                score -= 10
            elif rec.priority >= 6:
                score -= 5
        
        return max(0.0, score)
    
    def _calculate_potential_improvements(self, recommendations: List) -> Dict[str, float]:
        """Calculate potential improvements from implementing recommendations"""
        total_time_savings = sum(rec.estimated_time_savings for rec in recommendations)
        total_cost_savings = sum(rec.estimated_cost_savings for rec in recommendations)
        
        return {
            'time_savings_seconds': total_time_savings,
            'time_savings_percentage': min(70.0, total_time_savings / 1800 * 100),  # Cap at 70%
            'cost_savings_dollars': total_cost_savings,
            'max_achievable_score': min(100.0, 
                sum(rec.priority for rec in recommendations if rec.confidence > 0.7) * 2
            )
        }
    
    def _create_empty_analysis(self, repository: str, branch: str) -> PipelineAnalysis:
        """Create empty analysis when no data is available"""
        return PipelineAnalysis(
            pipeline_id=f"{repository}:{branch}",
            repository=repository,
            branch=branch,
            current_performance={},
            bottlenecks=[],
            recommendations=[],
            overall_score=50.0,  # Neutral score
            potential_improvements={},
            analysis_timestamp=datetime.now()
        )


class BuildOptimizer:
    """Optimizes individual builds in real-time"""
    
    def __init__(self, ml_manager, autoscaler):
        self.ml_manager = ml_manager
        self.autoscaler = autoscaler
    
    async def optimize_build(self, build_data: Dict[str, Any]) -> BuildOptimizationPlan:
        """Create optimization plan for a specific build"""
        logger.info(f"Optimizing build {build_data.get('build_id', 'unknown')}")
        
        # Predict build duration
        predicted_duration = self.ml_manager.predict_build_time(build_data)
        
        # Get recommended resources
        recommended_resources = self.ml_manager.predict_resources(build_data)
        
        # Create caching strategy
        caching_strategy = self._create_caching_strategy(build_data)
        
        # Create parallelization plan
        parallelization_plan = self._create_parallelization_plan(build_data)
        
        # Get runner allocation
        runner_allocation = await self._get_runner_allocation(build_data, recommended_resources)
        
        # Estimate savings
        estimated_savings = self._estimate_optimization_savings(
            build_data, predicted_duration, recommended_resources
        )
        
        return BuildOptimizationPlan(
            build_id=build_data.get('build_id', f"build_{int(time.time())}"),
            predicted_duration=predicted_duration,
            recommended_resources=recommended_resources,
            caching_strategy=caching_strategy,
            parallelization_plan=parallelization_plan,
            runner_allocation=runner_allocation,
            estimated_savings=estimated_savings
        )
    
    def _create_caching_strategy(self, build_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create intelligent caching strategy"""
        strategy = {
            'cache_dependencies': True,
            'cache_build_artifacts': True,
            'cache_test_results': False,  # Usually not cached
            'cache_docker_layers': True,
            'estimated_cache_hit_rate': 0.7
        }
        
        # Adjust based on build characteristics
        if build_data.get('dependencies_changed'):
            strategy['estimated_cache_hit_rate'] = 0.3
        
        if build_data.get('file_changes', 0) > 50:
            strategy['cache_build_artifacts'] = False
            strategy['estimated_cache_hit_rate'] *= 0.8
        
        return strategy
    
    def _create_parallelization_plan(self, build_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create parallelization plan for the build"""
        test_count = build_data.get('test_count', 0)
        file_changes = build_data.get('file_changes', 0)
        
        # Calculate optimal parallel jobs
        optimal_parallel_jobs = min(4, max(1, test_count // 25))
        
        if file_changes > 100:
            optimal_parallel_jobs = min(optimal_parallel_jobs, 2)
        
        return {
            'parallel_jobs': optimal_parallel_jobs,
            'test_sharding': test_count > 50,
            'build_stages': ['lint', 'test', 'build', 'deploy'] if test_count > 0 else ['build', 'deploy'],
            'parallel_stages': ['lint', 'test'] if test_count > 20 else [],
            'estimated_speedup': min(optimal_parallel_jobs * 0.7, 2.5)
        }
    
    async def _get_runner_allocation(self, build_data: Dict[str, Any], resources: Dict[str, Any]) -> Dict[str, Any]:
        """Get optimal runner allocation"""
        # Get current scaling status
        scaling_status = await self.autoscaler.get_scaling_status()
        
        # Select best available runner type
        cpu_requirement = resources.get('cpu', 1.0)
        memory_requirement = resources.get('memory', 1024)
        
        runner_type = 'standard'
        if cpu_requirement > 2.0 or memory_requirement > 2048:
            runner_type = 'large'
        elif cpu_requirement < 0.5 and memory_requirement < 512:
            runner_type = 'small'
        
        return {
            'runner_type': runner_type,
            'cpu_allocation': cpu_requirement,
            'memory_allocation': memory_requirement,
            'estimated_cost': self._estimate_runner_cost(runner_type, build_data.get('duration', 300)),
            'availability': 'high'  # Would check actual availability
        }
    
    def _estimate_runner_cost(self, runner_type: str, duration: float) -> float:
        """Estimate cost for runner usage"""
        cost_per_minute = {
            'small': 0.02,
            'standard': 0.05,
            'large': 0.10
        }
        
        return cost_per_minute.get(runner_type, 0.05) * (duration / 60)
    
    def _estimate_optimization_savings(
        self, 
        build_data: Dict[str, Any], 
        predicted_duration: float, 
        resources: Dict[str, Any]
    ) -> Dict[str, float]:
        """Estimate savings from optimization"""
        baseline_duration = build_data.get('duration', predicted_duration * 1.5)
        time_savings = max(0, baseline_duration - predicted_duration)
        
        baseline_cost = self._estimate_runner_cost('standard', baseline_duration)
        optimized_cost = self._estimate_runner_cost('standard', predicted_duration)
        cost_savings = max(0, baseline_cost - optimized_cost)
        
        return {
            'time_savings_seconds': time_savings,
            'time_savings_percentage': (time_savings / baseline_duration) * 100 if baseline_duration > 0 else 0,
            'cost_savings_dollars': cost_savings,
            'efficiency_improvement': min(50.0, time_savings / 60 * 2)  # 2% per minute saved
        }


class SmartPipelineOptimizer:
    """Main orchestrator for the Smart CI/CD Pipeline Optimizer"""
    
    def __init__(self, config_path: str = "config.yaml"):
        self.config_path = config_path
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        
        # Initialize components
        self._init_components()
        
        # Optimization state
        self.is_running = False
        self.optimization_tasks = {}
        
        # Statistics
        self.stats = {
            'total_optimizations': 0,
            'total_time_saved': 0,
            'total_cost_saved': 0.0,
            'last_optimization': None
        }
    
    def _init_components(self):
        """Initialize all optimizer components"""
        try:
            # Import and initialize components
            from .data_collector import MetricsCollector
            from .ml_models import ModelManager
            from .autoscaler import AutoScaler
            
            self.data_collector = MetricsCollector(self.config_path)
            self.ml_manager = ModelManager(self.config_path)
            self.autoscaler = AutoScaler(self.config_path)
            
            # Initialize analyzers and optimizers
            self.pipeline_analyzer = PipelineAnalyzer(self.ml_manager, self.data_collector)
            self.build_optimizer = BuildOptimizer(self.ml_manager, self.autoscaler)
            
            logger.info("All optimizer components initialized successfully")
            
        except Exception as e:
            logger.error(f"Error initializing components: {e}")
            raise
    
    async def start_optimization_engine(self):
        """Start the main optimization engine"""
        self.is_running = True
        logger.info("Starting Smart CI/CD Pipeline Optimizer")
        
        # Start background tasks
        tasks = [
            asyncio.create_task(self._continuous_optimization_loop()),
            asyncio.create_task(self._model_retraining_loop()),
            asyncio.create_task(self._metrics_collection_loop()),
            asyncio.create_task(self.autoscaler.start_autoscaling())
        ]
        
        try:
            await asyncio.gather(*tasks)
        except Exception as e:
            logger.error(f"Error in optimization engine: {e}")
        finally:
            self.is_running = False
    
    def stop_optimization_engine(self):
        """Stop the optimization engine"""
        self.is_running = False
        self.autoscaler.stop_autoscaling()
        logger.info("Stopped Smart CI/CD Pipeline Optimizer")
    
    async def _continuous_optimization_loop(self):
        """Continuous optimization loop"""
        while self.is_running:
            try:
                await self._perform_optimization_cycle()
                await asyncio.sleep(300)  # 5 minute intervals
            except Exception as e:
                logger.error(f"Error in optimization loop: {e}")
                await asyncio.sleep(60)
    
    async def _model_retraining_loop(self):
        """Periodic model retraining"""
        while self.is_running:
            try:
                self.ml_manager.retrain_if_needed()
                await asyncio.sleep(3600)  # Check every hour
            except Exception as e:
                logger.error(f"Error in model retraining: {e}")
                await asyncio.sleep(600)
    
    async def _metrics_collection_loop(self):
        """Periodic metrics collection"""
        while self.is_running:
            try:
                # Get repositories from config or discovery
                repositories = self.config.get('monitored_repositories', ['octocat/Hello-World'])
                await self.data_collector.collect_all_metrics(repositories, days=1)
                await asyncio.sleep(1800)  # 30 minute intervals
            except Exception as e:
                logger.error(f"Error in metrics collection: {e}")
                await asyncio.sleep(600)
    
    async def _perform_optimization_cycle(self):
        """Perform one optimization cycle"""
        logger.info("Performing optimization cycle")
        
        # Get monitored repositories
        repositories = self.config.get('monitored_repositories', [])
        
        for repo in repositories:
            try:
                # Analyze pipeline
                analysis = await self.pipeline_analyzer.analyze_pipeline(repo)
                
                # Store analysis results
                self.optimization_tasks[repo] = {
                    'last_analysis': analysis,
                    'last_analyzed': datetime.now(),
                    'optimization_applied': False
                }
                
                # Apply automatic optimizations if enabled
                if self.config.get('optimization', {}).get('auto_apply', False):
                    await self._apply_automatic_optimizations(analysis)
                
            except Exception as e:
                logger.error(f"Error optimizing repository {repo}: {e}")
    
    async def _apply_automatic_optimizations(self, analysis: PipelineAnalysis):
        """Apply automatic optimizations based on analysis"""
        for recommendation in analysis.recommendations:
            if recommendation.confidence > 0.8 and recommendation.implementation_effort == 'low':
                logger.info(f"Auto-applying optimization: {recommendation.strategy.value}")
                # Implementation would depend on CI/CD platform
                # This is a placeholder for actual optimization application
    
    async def optimize_build_request(self, build_data: Dict[str, Any]) -> BuildOptimizationPlan:
        """Optimize a specific build request"""
        try:
            plan = await self.build_optimizer.optimize_build(build_data)
            
            # Update statistics
            self.stats['total_optimizations'] += 1
            self.stats['total_time_saved'] += plan.estimated_savings.get('time_savings_seconds', 0)
            self.stats['total_cost_saved'] += plan.estimated_savings.get('cost_savings_dollars', 0)
            self.stats['last_optimization'] = datetime.now()
            
            logger.info(f"Generated optimization plan for build {plan.build_id}")
            return plan
            
        except Exception as e:
            logger.error(f"Error optimizing build: {e}")
            raise
    
    async def get_pipeline_analysis(self, repository: str, branch: str = "main") -> PipelineAnalysis:
        """Get analysis for a specific pipeline"""
        return await self.pipeline_analyzer.analyze_pipeline(repository, branch)
    
    async def get_optimization_status(self) -> Dict[str, Any]:
        """Get current optimization status"""
        scaling_status = await self.autoscaler.get_scaling_status()
        model_status = self.ml_manager.get_model_status()
        
        return {
            'engine_running': self.is_running,
            'scaling_status': scaling_status,
            'model_status': model_status,
            'statistics': self.stats,
            'active_optimizations': len(self.optimization_tasks),
            'last_cycle': max(
                [task.get('last_analyzed') for task in self.optimization_tasks.values()],
                default=None
            )
        }
    
    async def get_recommendations_summary(self) -> Dict[str, Any]:
        """Get summary of all current recommendations"""
        all_recommendations = []
        total_savings = {'time': 0, 'cost': 0}
        
        for repo, task in self.optimization_tasks.items():
            if 'last_analysis' in task:
                analysis = task['last_analysis']
                for rec in analysis.recommendations:
                    all_recommendations.append({
                        'repository': repo,
                        'strategy': rec.strategy.value,
                        'priority': rec.priority,
                        'time_savings': rec.estimated_time_savings,
                        'cost_savings': rec.estimated_cost_savings,
                        'confidence': rec.confidence
                    })
                    total_savings['time'] += rec.estimated_time_savings
                    total_savings['cost'] += rec.estimated_cost_savings
        
        # Sort by priority
        all_recommendations.sort(key=lambda x: x['priority'], reverse=True)
        
        return {
            'total_recommendations': len(all_recommendations),
            'high_priority_count': len([r for r in all_recommendations if r['priority'] >= 8]),
            'total_potential_savings': total_savings,
            'recommendations': all_recommendations[:10],  # Top 10
            'summary_by_strategy': self._summarize_by_strategy(all_recommendations)
        }
    
    def _summarize_by_strategy(self, recommendations: List[Dict]) -> Dict[str, Any]:
        """Summarize recommendations by strategy"""
        summary = {}
        
        for rec in recommendations:
            strategy = rec['strategy']
            if strategy not in summary:
                summary[strategy] = {
                    'count': 0,
                    'total_time_savings': 0,
                    'total_cost_savings': 0,
                    'avg_confidence': 0
                }
            
            summary[strategy]['count'] += 1
            summary[strategy]['total_time_savings'] += rec['time_savings']
            summary[strategy]['total_cost_savings'] += rec['cost_savings']
            summary[strategy]['avg_confidence'] += rec['confidence']
        
        # Calculate averages
        for strategy in summary:
            count = summary[strategy]['count']
            summary[strategy]['avg_confidence'] /= count
        
        return summary


# CLI interface for testing
if __name__ == "__main__":
    import asyncio
    
    async def main():
        # Initialize optimizer
        optimizer = SmartPipelineOptimizer()
        
        # Example build optimization
        build_data = {
            'build_id': 'test_build_123',
            'repository': 'example/repo',
            'branch': 'main',
            'test_count': 150,
            'file_changes': 25,
            'commit_count': 3,
            'dependencies_changed': False,
            'build_type': 'push'
        }
        
        print("Optimizing example build...")
        plan = await optimizer.optimize_build_request(build_data)
        print(f"Optimization plan: {asdict(plan)}")
        
        # Example pipeline analysis
        print("Analyzing example pipeline...")
        analysis = await optimizer.get_pipeline_analysis('example/repo')
        print(f"Pipeline score: {analysis.overall_score}")
        print(f"Recommendations: {len(analysis.recommendations)}")
        
        # Get status
        status = await optimizer.get_optimization_status()
        print(f"Optimizer status: {json.dumps(status, indent=2, default=str)}")
    
    asyncio.run(main())