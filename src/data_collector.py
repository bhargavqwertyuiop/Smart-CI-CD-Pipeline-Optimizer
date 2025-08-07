"""
Data Collection Module for CI/CD Pipeline Metrics

This module collects build and test metrics from various CI/CD platforms
including GitHub Actions, GitLab CI, Jenkins, and others.
"""

import asyncio
import logging
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import json
import sqlite3
import requests
from dataclasses import dataclass, asdict
import os
from github import Github
import yaml

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class BuildMetrics:
    """Data class for storing build metrics"""
    build_id: str
    repository: str
    branch: str
    commit_sha: str
    start_time: datetime
    end_time: Optional[datetime]
    duration: Optional[int]  # seconds
    status: str  # success, failure, cancelled, running
    test_count: int
    test_failures: int
    commit_count: int
    file_changes: int
    dependencies_changed: bool
    cpu_usage: Optional[float]
    memory_usage: Optional[float]  # MB
    build_type: str  # pull_request, push, scheduled
    runner_type: str
    parallel_jobs: int
    cache_hit_rate: Optional[float]
    artifact_size: Optional[int]  # bytes
    created_at: datetime


@dataclass
class TestMetrics:
    """Data class for storing test metrics"""
    test_id: str
    build_id: str
    test_name: str
    test_suite: str
    duration: float  # seconds
    status: str  # passed, failed, skipped
    error_message: Optional[str]
    coverage_percentage: Optional[float]
    created_at: datetime


class DatabaseManager:
    """Manages database operations for metrics storage"""
    
    def __init__(self, db_path: str = "cicd_optimizer.db"):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Initialize database with required tables"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Create builds table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS builds (
                build_id TEXT PRIMARY KEY,
                repository TEXT NOT NULL,
                branch TEXT NOT NULL,
                commit_sha TEXT NOT NULL,
                start_time TIMESTAMP NOT NULL,
                end_time TIMESTAMP,
                duration INTEGER,
                status TEXT NOT NULL,
                test_count INTEGER DEFAULT 0,
                test_failures INTEGER DEFAULT 0,
                commit_count INTEGER DEFAULT 0,
                file_changes INTEGER DEFAULT 0,
                dependencies_changed BOOLEAN DEFAULT FALSE,
                cpu_usage REAL,
                memory_usage REAL,
                build_type TEXT,
                runner_type TEXT,
                parallel_jobs INTEGER DEFAULT 1,
                cache_hit_rate REAL,
                artifact_size INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Create tests table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS tests (
                test_id TEXT PRIMARY KEY,
                build_id TEXT NOT NULL,
                test_name TEXT NOT NULL,
                test_suite TEXT,
                duration REAL NOT NULL,
                status TEXT NOT NULL,
                error_message TEXT,
                coverage_percentage REAL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (build_id) REFERENCES builds (build_id)
            )
        """)
        
        # Create indexes for better query performance
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_builds_repository ON builds(repository)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_builds_status ON builds(status)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_builds_created_at ON builds(created_at)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_tests_build_id ON tests(build_id)")
        
        conn.commit()
        conn.close()
    
    def insert_build_metrics(self, metrics: BuildMetrics):
        """Insert build metrics into database"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT OR REPLACE INTO builds VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            metrics.build_id, metrics.repository, metrics.branch, metrics.commit_sha,
            metrics.start_time, metrics.end_time, metrics.duration, metrics.status,
            metrics.test_count, metrics.test_failures, metrics.commit_count,
            metrics.file_changes, metrics.dependencies_changed, metrics.cpu_usage,
            metrics.memory_usage, metrics.build_type, metrics.runner_type,
            metrics.parallel_jobs, metrics.cache_hit_rate, metrics.artifact_size,
            metrics.created_at
        ))
        
        conn.commit()
        conn.close()
    
    def insert_test_metrics(self, metrics: TestMetrics):
        """Insert test metrics into database"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT OR REPLACE INTO tests VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            metrics.test_id, metrics.build_id, metrics.test_name, metrics.test_suite,
            metrics.duration, metrics.status, metrics.error_message,
            metrics.coverage_percentage, metrics.created_at
        ))
        
        conn.commit()
        conn.close()
    
    def get_recent_builds(self, days: int = 30) -> List[Dict]:
        """Get recent build metrics"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT * FROM builds 
            WHERE created_at > datetime('now', '-{} days')
            ORDER BY created_at DESC
        """.format(days))
        
        columns = [desc[0] for desc in cursor.description]
        results = [dict(zip(columns, row)) for row in cursor.fetchall()]
        
        conn.close()
        return results


class GitHubCollector:
    """Collects metrics from GitHub Actions"""
    
    def __init__(self, token: str):
        self.github = Github(token)
        self.db = DatabaseManager()
    
    async def collect_repository_metrics(self, repo_name: str, days: int = 7):
        """Collect metrics for a specific repository"""
        try:
            repo = self.github.get_repo(repo_name)
            since = datetime.now() - timedelta(days=days)
            
            # Get workflow runs
            runs = repo.get_workflow_runs(created=f">={since.isoformat()}")
            
            for run in runs:
                await self._process_workflow_run(repo, run)
                
        except Exception as e:
            logger.error(f"Error collecting GitHub metrics for {repo_name}: {e}")
    
    async def _process_workflow_run(self, repo, run):
        """Process a single workflow run"""
        try:
            # Calculate commit count and file changes
            commit_count = 0
            file_changes = 0
            dependencies_changed = False
            
            if run.head_commit:
                commit = repo.get_commit(run.head_commit.sha)
                file_changes = len(commit.files) if commit.files else 0
                
                # Check if dependencies changed
                for file in commit.files or []:
                    if file.filename in ['package.json', 'requirements.txt', 'Cargo.toml', 'go.mod']:
                        dependencies_changed = True
                        break
            
            # Get test results from jobs
            jobs = list(run.get_jobs())
            test_count = 0
            test_failures = 0
            
            for job in jobs:
                # Parse job logs for test information (simplified)
                if 'test' in job.name.lower():
                    test_count += 1
                    if job.conclusion == 'failure':
                        test_failures += 1
            
            # Calculate duration
            duration = None
            if run.updated_at and run.created_at:
                duration = int((run.updated_at - run.created_at).total_seconds())
            
            # Create build metrics
            build_metrics = BuildMetrics(
                build_id=f"github_{run.id}",
                repository=repo.full_name,
                branch=run.head_branch or "unknown",
                commit_sha=run.head_sha,
                start_time=run.created_at,
                end_time=run.updated_at,
                duration=duration,
                status=run.conclusion or run.status,
                test_count=test_count,
                test_failures=test_failures,
                commit_count=commit_count,
                file_changes=file_changes,
                dependencies_changed=dependencies_changed,
                cpu_usage=None,  # GitHub doesn't provide this directly
                memory_usage=None,
                build_type=run.event,
                runner_type="github-hosted",
                parallel_jobs=len(jobs),
                cache_hit_rate=None,
                artifact_size=None,
                created_at=datetime.now()
            )
            
            self.db.insert_build_metrics(build_metrics)
            
            # Process individual test metrics
            for i, job in enumerate(jobs):
                if 'test' in job.name.lower():
                    test_metrics = TestMetrics(
                        test_id=f"github_{run.id}_{job.id}",
                        build_id=f"github_{run.id}",
                        test_name=job.name,
                        test_suite=run.name,
                        duration=(job.completed_at - job.started_at).total_seconds() if job.completed_at and job.started_at else 0,
                        status=job.conclusion or "running",
                        error_message=None,
                        coverage_percentage=None,
                        created_at=datetime.now()
                    )
                    self.db.insert_test_metrics(test_metrics)
            
            logger.info(f"Processed GitHub workflow run {run.id} for {repo.full_name}")
            
        except Exception as e:
            logger.error(f"Error processing workflow run {run.id}: {e}")


class GitLabCollector:
    """Collects metrics from GitLab CI"""
    
    def __init__(self, url: str, token: str):
        self.url = url.rstrip('/')
        self.token = token
        self.headers = {"PRIVATE-TOKEN": token}
        self.db = DatabaseManager()
    
    async def collect_project_metrics(self, project_id: str, days: int = 7):
        """Collect metrics for a specific GitLab project"""
        try:
            since = (datetime.now() - timedelta(days=days)).isoformat()
            
            # Get pipelines
            response = requests.get(
                f"{self.url}/api/v4/projects/{project_id}/pipelines",
                headers=self.headers,
                params={"updated_after": since}
            )
            response.raise_for_status()
            
            pipelines = response.json()
            
            for pipeline in pipelines:
                await self._process_pipeline(project_id, pipeline)
                
        except Exception as e:
            logger.error(f"Error collecting GitLab metrics for project {project_id}: {e}")
    
    async def _process_pipeline(self, project_id: str, pipeline: Dict):
        """Process a single GitLab pipeline"""
        try:
            # Get pipeline details
            response = requests.get(
                f"{self.url}/api/v4/projects/{project_id}/pipelines/{pipeline['id']}",
                headers=self.headers
            )
            response.raise_for_status()
            pipeline_details = response.json()
            
            # Get jobs for this pipeline
            response = requests.get(
                f"{self.url}/api/v4/projects/{project_id}/pipelines/{pipeline['id']}/jobs",
                headers=self.headers
            )
            response.raise_for_status()
            jobs = response.json()
            
            # Calculate metrics
            test_count = sum(1 for job in jobs if 'test' in job['name'].lower())
            test_failures = sum(1 for job in jobs if 'test' in job['name'].lower() and job['status'] == 'failed')
            
            # Calculate duration
            duration = None
            if pipeline_details.get('finished_at') and pipeline_details.get('started_at'):
                start = datetime.fromisoformat(pipeline_details['started_at'].replace('Z', '+00:00'))
                end = datetime.fromisoformat(pipeline_details['finished_at'].replace('Z', '+00:00'))
                duration = int((end - start).total_seconds())
            
            # Create build metrics
            build_metrics = BuildMetrics(
                build_id=f"gitlab_{pipeline['id']}",
                repository=f"project_{project_id}",
                branch=pipeline['ref'],
                commit_sha=pipeline['sha'],
                start_time=datetime.fromisoformat(pipeline_details['created_at'].replace('Z', '+00:00')),
                end_time=datetime.fromisoformat(pipeline_details['finished_at'].replace('Z', '+00:00')) if pipeline_details.get('finished_at') else None,
                duration=duration,
                status=pipeline['status'],
                test_count=test_count,
                test_failures=test_failures,
                commit_count=0,  # Would need additional API call
                file_changes=0,  # Would need additional API call
                dependencies_changed=False,
                cpu_usage=None,
                memory_usage=None,
                build_type=pipeline['source'],
                runner_type="gitlab-runner",
                parallel_jobs=len(jobs),
                cache_hit_rate=None,
                artifact_size=None,
                created_at=datetime.now()
            )
            
            self.db.insert_build_metrics(build_metrics)
            logger.info(f"Processed GitLab pipeline {pipeline['id']} for project {project_id}")
            
        except Exception as e:
            logger.error(f"Error processing GitLab pipeline {pipeline['id']}: {e}")


class MetricsCollector:
    """Main metrics collector that orchestrates data collection from all sources"""
    
    def __init__(self, config_path: str = "config.yaml"):
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        
        self.collectors = []
        self._init_collectors()
    
    def _init_collectors(self):
        """Initialize collectors based on configuration"""
        integrations = self.config.get('integrations', {})
        
        # GitHub collector
        if integrations.get('github', {}).get('enabled'):
            github_token = os.getenv('GITHUB_TOKEN') or integrations['github'].get('token')
            if github_token:
                self.collectors.append(('github', GitHubCollector(github_token)))
        
        # GitLab collector
        if integrations.get('gitlab', {}).get('enabled'):
            gitlab_token = os.getenv('GITLAB_TOKEN') or integrations['gitlab'].get('token')
            gitlab_url = os.getenv('GITLAB_URL') or integrations['gitlab'].get('url')
            if gitlab_token and gitlab_url:
                self.collectors.append(('gitlab', GitLabCollector(gitlab_url, gitlab_token)))
    
    async def collect_all_metrics(self, repositories: List[str], days: int = 7):
        """Collect metrics from all configured sources"""
        tasks = []
        
        for platform, collector in self.collectors:
            for repo in repositories:
                if platform == 'github':
                    tasks.append(collector.collect_repository_metrics(repo, days))
                elif platform == 'gitlab':
                    # Assuming repo is project_id for GitLab
                    tasks.append(collector.collect_project_metrics(repo, days))
        
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
    
    def get_recent_metrics(self, days: int = 30) -> Dict[str, Any]:
        """Get recent metrics summary"""
        db = DatabaseManager()
        builds = db.get_recent_builds(days)
        
        if not builds:
            return {"total_builds": 0, "avg_duration": 0, "success_rate": 0}
        
        total_builds = len(builds)
        successful_builds = len([b for b in builds if b['status'] == 'success'])
        avg_duration = sum(b['duration'] or 0 for b in builds) / total_builds if total_builds > 0 else 0
        
        return {
            "total_builds": total_builds,
            "successful_builds": successful_builds,
            "success_rate": successful_builds / total_builds if total_builds > 0 else 0,
            "avg_duration": avg_duration,
            "builds_by_status": {
                status: len([b for b in builds if b['status'] == status])
                for status in set(b['status'] for b in builds)
            }
        }


# CLI interface for testing
if __name__ == "__main__":
    import asyncio
    
    async def main():
        collector = MetricsCollector()
        
        # Example repositories (replace with actual repos)
        repositories = ["octocat/Hello-World"]  # For GitHub
        
        print("Starting metrics collection...")
        await collector.collect_all_metrics(repositories, days=7)
        
        print("Getting recent metrics summary...")
        summary = collector.get_recent_metrics(days=7)
        print(json.dumps(summary, indent=2))
    
    asyncio.run(main())