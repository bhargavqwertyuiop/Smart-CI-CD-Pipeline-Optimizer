/**
 * Smart CI/CD Pipeline Optimizer Dashboard
 * JavaScript functionality for the web interface
 */

class OptimizerDashboard {
    constructor() {
        this.apiBaseUrl = 'http://localhost:5000';
        this.currentSection = 'dashboard';
        this.charts = {};
        this.refreshInterval = 30000; // 30 seconds
        
        this.init();
    }
    
    init() {
        this.setupNavigation();
        this.setupEventListeners();
        this.initializeCharts();
        this.loadDashboard();
        
        // Start auto-refresh
        setInterval(() => this.refreshCurrentSection(), this.refreshInterval);
    }
    
    setupNavigation() {
        const navItems = document.querySelectorAll('.nav-item');
        navItems.forEach(item => {
            item.addEventListener('click', (e) => {
                const section = e.currentTarget.dataset.section;
                this.navigateToSection(section);
            });
        });
    }
    
    navigateToSection(section) {
        // Update navigation
        document.querySelectorAll('.nav-item').forEach(item => {
            item.classList.remove('active');
        });
        document.querySelector(`[data-section="${section}"]`).classList.add('active');
        
        // Hide all sections
        document.querySelectorAll('[id$="-section"]').forEach(section => {
            section.classList.add('hidden');
        });
        
        // Show selected section
        document.getElementById(`${section}-section`).classList.remove('hidden');
        
        // Update page title
        const titles = {
            dashboard: 'Dashboard',
            pipelines: 'Pipeline Analysis',
            recommendations: 'Optimization Recommendations',
            scaling: 'Auto-scaling',
            models: 'ML Models',
            metrics: 'Metrics',
            config: 'Configuration'
        };
        document.getElementById('page-title').textContent = titles[section];
        
        this.currentSection = section;
        this.loadSectionData(section);
    }
    
    setupEventListeners() {
        // Refresh button
        document.getElementById('refresh-btn').addEventListener('click', () => {
            this.refreshCurrentSection();
        });
        
        // Pipeline analysis modal
        document.getElementById('analyze-pipeline-btn').addEventListener('click', () => {
            document.getElementById('analyze-modal').classList.remove('hidden');
        });
        
        document.getElementById('modal-cancel-btn').addEventListener('click', () => {
            document.getElementById('analyze-modal').classList.add('hidden');
        });
        
        document.getElementById('modal-analyze-btn').addEventListener('click', () => {
            this.analyzePipeline();
        });
        
        // Scaling
        document.getElementById('manual-scale-btn').addEventListener('click', () => {
            this.manualScale();
        });
        
        // Models
        document.getElementById('retrain-models-btn').addEventListener('click', () => {
            this.retrainModels();
        });
        
        document.getElementById('test-prediction-btn').addEventListener('click', () => {
            this.testPrediction();
        });
        
        // Metrics
        document.getElementById('collect-metrics-btn').addEventListener('click', () => {
            this.collectMetrics();
        });
        
        // Configuration
        document.getElementById('save-config-btn').addEventListener('click', () => {
            this.saveConfiguration();
        });
        
        document.getElementById('reload-config-btn').addEventListener('click', () => {
            this.loadConfiguration();
        });
        
        // Filters
        document.getElementById('priority-filter')?.addEventListener('change', () => {
            this.filterRecommendations();
        });
        
        document.getElementById('strategy-filter')?.addEventListener('change', () => {
            this.filterRecommendations();
        });
    }
    
    async loadDashboard() {
        try {
            await this.loadSystemStatus();
            await this.loadDashboardMetrics();
            await this.loadRecentActivity();
        } catch (error) {
            console.error('Error loading dashboard:', error);
            this.showNotification('Error loading dashboard data', 'error');
        }
    }
    
    async loadSystemStatus() {
        try {
            const response = await fetch(`${this.apiBaseUrl}/api/status`);
            const data = await response.json();
            
            if (data.success) {
                const status = data.status;
                const indicator = document.getElementById('system-status');
                
                if (status.engine_running) {
                    indicator.className = 'status-indicator status-green';
                } else {
                    indicator.className = 'status-indicator status-red';
                }
                
                // Update metrics
                document.getElementById('total-optimizations').textContent = 
                    status.statistics?.total_optimizations || 0;
                document.getElementById('time-saved').textContent = 
                    Math.round((status.statistics?.total_time_saved || 0) / 60);
                document.getElementById('cost-saved').textContent = 
                    (status.statistics?.total_cost_saved || 0).toFixed(2);
                
                // Update active runners
                let totalRunners = 0;
                if (status.scaling_status?.providers) {
                    Object.values(status.scaling_status.providers).forEach(provider => {
                        totalRunners += provider.current_capacity || 0;
                    });
                }
                document.getElementById('active-runners').textContent = totalRunners;
            }
        } catch (error) {
            console.error('Error loading system status:', error);
            document.getElementById('system-status').className = 'status-indicator status-red';
        }
    }
    
    async loadDashboardMetrics() {
        try {
            const response = await fetch(`${this.apiBaseUrl}/api/metrics/summary?days=7`);
            const data = await response.json();
            
            if (data.success && data.metrics) {
                this.updateBuildTimeChart(data.metrics);
                this.updateResourceChart();
            }
        } catch (error) {
            console.error('Error loading dashboard metrics:', error);
        }
    }
    
    async loadRecentActivity() {
        const activityContainer = document.getElementById('recent-activity');
        
        // Mock recent activity data (in production, this would come from the API)
        const activities = [
            {
                type: 'optimization',
                message: 'Optimized build for example/repo - saved 2.5 minutes',
                timestamp: new Date(Date.now() - 5 * 60 * 1000),
                icon: 'fa-rocket',
                color: 'text-green-600'
            },
            {
                type: 'scaling',
                message: 'Auto-scaled Kubernetes runners: 2 → 4',
                timestamp: new Date(Date.now() - 15 * 60 * 1000),
                icon: 'fa-expand-arrows-alt',
                color: 'text-blue-600'
            },
            {
                type: 'model',
                message: 'ML models retrained successfully',
                timestamp: new Date(Date.now() - 2 * 60 * 60 * 1000),
                icon: 'fa-brain',
                color: 'text-purple-600'
            }
        ];
        
        activityContainer.innerHTML = activities.map(activity => `
            <div class="flex items-center p-3 bg-gray-50 rounded-lg">
                <div class="flex-shrink-0">
                    <i class="fas ${activity.icon} ${activity.color} text-lg"></i>
                </div>
                <div class="ml-3 flex-1">
                    <p class="text-sm font-medium text-gray-900">${activity.message}</p>
                    <p class="text-xs text-gray-500">${this.formatTimeAgo(activity.timestamp)}</p>
                </div>
            </div>
        `).join('');
    }
    
    async loadSectionData(section) {
        switch (section) {
            case 'pipelines':
                await this.loadPipelines();
                break;
            case 'recommendations':
                await this.loadRecommendations();
                break;
            case 'scaling':
                await this.loadScalingStatus();
                break;
            case 'models':
                await this.loadModelsStatus();
                break;
            case 'metrics':
                await this.loadMetricsSection();
                break;
            case 'config':
                await this.loadConfiguration();
                break;
        }
    }
    
    async loadPipelines() {
        const pipelinesList = document.getElementById('pipelines-list');
        
        // Mock pipeline data
        const pipelines = [
            { repo: 'example/frontend', branch: 'main', score: 85, status: 'active' },
            { repo: 'example/backend', branch: 'main', score: 72, status: 'active' },
            { repo: 'example/mobile', branch: 'develop', score: 91, status: 'inactive' }
        ];
        
        pipelinesList.innerHTML = pipelines.map(pipeline => `
            <div class="pipeline-item p-4 border rounded-lg hover:bg-gray-50 cursor-pointer" 
                 data-repo="${pipeline.repo}" data-branch="${pipeline.branch}">
                <div class="flex justify-between items-center">
                    <div>
                        <h5 class="font-medium">${pipeline.repo}</h5>
                        <p class="text-sm text-gray-500">Branch: ${pipeline.branch}</p>
                    </div>
                    <div class="text-right">
                        <div class="text-2xl font-bold ${this.getScoreColor(pipeline.score)}">${pipeline.score}</div>
                        <div class="text-xs text-gray-500">Score</div>
                    </div>
                </div>
            </div>
        `).join('');
        
        // Add click listeners
        document.querySelectorAll('.pipeline-item').forEach(item => {
            item.addEventListener('click', (e) => {
                const repo = e.currentTarget.dataset.repo;
                const branch = e.currentTarget.dataset.branch;
                this.showPipelineDetails(repo, branch);
            });
        });
    }
    
    async loadRecommendations() {
        try {
            const response = await fetch(`${this.apiBaseUrl}/api/recommendations`);
            const data = await response.json();
            
            if (data.success) {
                this.displayRecommendations(data.recommendations.recommendations || []);
            }
        } catch (error) {
            console.error('Error loading recommendations:', error);
            this.showNotification('Error loading recommendations', 'error');
        }
    }
    
    displayRecommendations(recommendations) {
        const container = document.getElementById('recommendations-list');
        
        if (recommendations.length === 0) {
            container.innerHTML = '<p class="text-gray-500">No recommendations available</p>';
            return;
        }
        
        container.innerHTML = recommendations.map(rec => `
            <div class="card border-l-4 ${this.getRecommendationBorderColor(rec.priority)}">
                <div class="flex justify-between items-start">
                    <div class="flex-1">
                        <h4 class="font-semibold text-lg">${this.formatStrategy(rec.strategy)}</h4>
                        <p class="text-gray-600 mt-1">${rec.description || 'No description available'}</p>
                        <div class="mt-3 flex space-x-4 text-sm">
                            <span class="text-green-600">
                                <i class="fas fa-clock mr-1"></i>
                                ${Math.round(rec.time_savings / 60)} min saved
                            </span>
                            <span class="text-blue-600">
                                <i class="fas fa-dollar-sign mr-1"></i>
                                $${rec.cost_savings?.toFixed(2)} saved
                            </span>
                            <span class="text-purple-600">
                                <i class="fas fa-percent mr-1"></i>
                                ${Math.round(rec.confidence * 100)}% confidence
                            </span>
                        </div>
                    </div>
                    <div class="text-right">
                        <span class="px-2 py-1 text-xs rounded-full ${this.getPriorityBadgeColor(rec.priority)}">
                            Priority ${rec.priority}
                        </span>
                    </div>
                </div>
            </div>
        `).join('');
    }
    
    async loadScalingStatus() {
        try {
            const response = await fetch(`${this.apiBaseUrl}/api/scaling/status`);
            const data = await response.json();
            
            if (data.success) {
                this.displayScalingStatus(data.scaling_status);
            }
        } catch (error) {
            console.error('Error loading scaling status:', error);
            this.showNotification('Error loading scaling status', 'error');
        }
    }
    
    displayScalingStatus(status) {
        const container = document.getElementById('scaling-status');
        
        if (!status.providers || Object.keys(status.providers).length === 0) {
            container.innerHTML = '<p class="text-gray-500">No scaling providers configured</p>';
            return;
        }
        
        container.innerHTML = Object.entries(status.providers).map(([name, provider]) => `
            <div class="mb-4 p-4 border rounded-lg">
                <div class="flex justify-between items-center mb-2">
                    <h5 class="font-medium capitalize">${name}</h5>
                    <span class="px-2 py-1 text-xs rounded-full ${status.is_running ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'}">
                        ${status.is_running ? 'Active' : 'Inactive'}
                    </span>
                </div>
                <div class="grid grid-cols-2 gap-4 text-sm">
                    <div>
                        <span class="text-gray-500">Current Capacity:</span>
                        <span class="font-medium">${provider.current_capacity || 0}</span>
                    </div>
                    <div>
                        <span class="text-gray-500">Active Runners:</span>
                        <span class="font-medium">${provider.active_runners || 0}</span>
                    </div>
                    <div>
                        <span class="text-gray-500">Avg CPU:</span>
                        <span class="font-medium">${(provider.avg_cpu_usage || 0).toFixed(1)}%</span>
                    </div>
                    <div>
                        <span class="text-gray-500">Avg Memory:</span>
                        <span class="font-medium">${(provider.avg_memory_usage || 0).toFixed(1)}%</span>
                    </div>
                </div>
            </div>
        `).join('');
    }
    
    async loadModelsStatus() {
        try {
            const response = await fetch(`${this.apiBaseUrl}/api/models/status`);
            const data = await response.json();
            
            if (data.success) {
                this.displayModelsStatus(data.models);
            }
        } catch (error) {
            console.error('Error loading models status:', error);
            this.showNotification('Error loading models status', 'error');
        }
    }
    
    displayModelsStatus(models) {
        const container = document.getElementById('models-status');
        
        container.innerHTML = Object.entries(models).map(([name, model]) => `
            <div class="mb-4 p-4 border rounded-lg">
                <div class="flex justify-between items-center mb-2">
                    <h5 class="font-medium">${this.formatModelName(name)}</h5>
                    <span class="px-2 py-1 text-xs rounded-full ${model.trained ? 'bg-green-100 text-green-800' : 'bg-yellow-100 text-yellow-800'}">
                        ${model.trained ? 'Trained' : 'Not Trained'}
                    </span>
                </div>
                <p class="text-sm text-gray-600">Type: ${model.type}</p>
            </div>
        `).join('');
    }
    
    async loadMetricsSection() {
        try {
            const response = await fetch(`${this.apiBaseUrl}/api/metrics/summary?days=30`);
            const data = await response.json();
            
            if (data.success) {
                this.displayMetricsSummary(data.metrics);
            }
        } catch (error) {
            console.error('Error loading metrics:', error);
            this.showNotification('Error loading metrics', 'error');
        }
    }
    
    displayMetricsSummary(metrics) {
        const container = document.getElementById('metrics-summary');
        
        container.innerHTML = `
            <div class="space-y-3">
                <div class="flex justify-between">
                    <span class="text-gray-600">Total Builds:</span>
                    <span class="font-medium">${metrics.total_builds || 0}</span>
                </div>
                <div class="flex justify-between">
                    <span class="text-gray-600">Success Rate:</span>
                    <span class="font-medium">${((metrics.success_rate || 0) * 100).toFixed(1)}%</span>
                </div>
                <div class="flex justify-between">
                    <span class="text-gray-600">Avg Duration:</span>
                    <span class="font-medium">${Math.round((metrics.avg_duration || 0) / 60)} min</span>
                </div>
                <div class="flex justify-between">
                    <span class="text-gray-600">Successful Builds:</span>
                    <span class="font-medium">${metrics.successful_builds || 0}</span>
                </div>
            </div>
        `;
    }
    
    async loadConfiguration() {
        try {
            const response = await fetch(`${this.apiBaseUrl}/api/config`);
            const data = await response.json();
            
            if (data.success) {
                document.getElementById('config-text').value = JSON.stringify(data.config, null, 2);
            }
        } catch (error) {
            console.error('Error loading configuration:', error);
            this.showNotification('Error loading configuration', 'error');
        }
    }
    
    initializeCharts() {
        // Build Time Chart
        const buildTimeCtx = document.getElementById('build-time-chart').getContext('2d');
        this.charts.buildTime = new Chart(buildTimeCtx, {
            type: 'line',
            data: {
                labels: [],
                datasets: [{
                    label: 'Average Build Time (minutes)',
                    data: [],
                    borderColor: 'rgb(59, 130, 246)',
                    backgroundColor: 'rgba(59, 130, 246, 0.1)',
                    tension: 0.1
                }]
            },
            options: {
                responsive: true,
                scales: {
                    y: {
                        beginAtZero: true
                    }
                }
            }
        });
        
        // Resource Chart
        const resourceCtx = document.getElementById('resource-chart').getContext('2d');
        this.charts.resource = new Chart(resourceCtx, {
            type: 'doughnut',
            data: {
                labels: ['CPU Usage', 'Memory Usage', 'Available'],
                datasets: [{
                    data: [30, 40, 30],
                    backgroundColor: ['#ef4444', '#f59e0b', '#10b981']
                }]
            },
            options: {
                responsive: true
            }
        });
    }
    
    updateBuildTimeChart(metrics) {
        if (!this.charts.buildTime) return;
        
        // Mock time series data
        const labels = ['7 days ago', '6 days ago', '5 days ago', '4 days ago', '3 days ago', '2 days ago', '1 day ago'];
        const data = [8.5, 7.2, 6.8, 5.9, 6.1, 5.2, 4.8];
        
        this.charts.buildTime.data.labels = labels;
        this.charts.buildTime.data.datasets[0].data = data;
        this.charts.buildTime.update();
    }
    
    updateResourceChart() {
        if (!this.charts.resource) return;
        
        // Mock resource data
        this.charts.resource.data.datasets[0].data = [35, 45, 20];
        this.charts.resource.update();
    }
    
    async analyzePipeline() {
        const repository = document.getElementById('modal-repository').value;
        const branch = document.getElementById('modal-branch').value;
        const days = document.getElementById('modal-days').value;
        
        if (!repository) {
            this.showNotification('Please enter a repository name', 'error');
            return;
        }
        
        try {
            const response = await fetch(`${this.apiBaseUrl}/api/analyze`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ repository, branch, days: parseInt(days) })
            });
            
            const data = await response.json();
            
            if (data.success) {
                this.showNotification('Pipeline analysis completed', 'success');
                document.getElementById('analyze-modal').classList.add('hidden');
                this.loadPipelines();
            } else {
                this.showNotification(data.error || 'Analysis failed', 'error');
            }
        } catch (error) {
            console.error('Error analyzing pipeline:', error);
            this.showNotification('Error analyzing pipeline', 'error');
        }
    }
    
    async manualScale() {
        const provider = document.getElementById('scale-provider').value;
        const targetCount = parseInt(document.getElementById('scale-target').value);
        
        try {
            const response = await fetch(`${this.apiBaseUrl}/api/scaling/scale`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ provider, target_count: targetCount })
            });
            
            const data = await response.json();
            
            if (data.success) {
                this.showNotification('Scaling operation initiated', 'success');
                this.loadScalingStatus();
            } else {
                this.showNotification(data.error || 'Scaling failed', 'error');
            }
        } catch (error) {
            console.error('Error scaling:', error);
            this.showNotification('Error initiating scaling', 'error');
        }
    }
    
    async retrainModels() {
        try {
            const response = await fetch(`${this.apiBaseUrl}/api/models/retrain`, {
                method: 'POST'
            });
            
            const data = await response.json();
            
            if (data.success) {
                this.showNotification('Model retraining started', 'success');
            } else {
                this.showNotification(data.error || 'Retraining failed', 'error');
            }
        } catch (error) {
            console.error('Error retraining models:', error);
            this.showNotification('Error starting retraining', 'error');
        }
    }
    
    async testPrediction() {
        const buildData = document.getElementById('test-build-data').value;
        
        try {
            const parsedData = JSON.parse(buildData);
            
            const response = await fetch(`${this.apiBaseUrl}/api/models/predict`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ build_data: parsedData })
            });
            
            const data = await response.json();
            
            if (data.success) {
                document.getElementById('prediction-results').classList.remove('hidden');
                document.getElementById('prediction-output').innerHTML = `
                    <div class="space-y-2">
                        <div><strong>Predicted Build Time:</strong> ${Math.round(data.predictions.build_time / 60)} minutes</div>
                        <div><strong>Recommended CPU:</strong> ${data.predictions.resources.cpu} cores</div>
                        <div><strong>Recommended Memory:</strong> ${data.predictions.resources.memory} MB</div>
                    </div>
                `;
            } else {
                this.showNotification(data.error || 'Prediction failed', 'error');
            }
        } catch (error) {
            console.error('Error making prediction:', error);
            this.showNotification('Invalid JSON or prediction error', 'error');
        }
    }
    
    async collectMetrics() {
        const repoList = document.getElementById('repo-list').value;
        const days = parseInt(document.getElementById('collection-days').value);
        
        const repositories = repoList.split('\n').filter(repo => repo.trim());
        
        if (repositories.length === 0) {
            this.showNotification('Please enter at least one repository', 'error');
            return;
        }
        
        try {
            const response = await fetch(`${this.apiBaseUrl}/api/metrics/collect`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ repositories, days })
            });
            
            const data = await response.json();
            
            if (data.success) {
                this.showNotification('Metrics collection started', 'success');
            } else {
                this.showNotification(data.error || 'Collection failed', 'error');
            }
        } catch (error) {
            console.error('Error collecting metrics:', error);
            this.showNotification('Error starting metrics collection', 'error');
        }
    }
    
    async saveConfiguration() {
        const configText = document.getElementById('config-text').value;
        
        try {
            const config = JSON.parse(configText);
            
            const response = await fetch(`${this.apiBaseUrl}/api/config`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(config)
            });
            
            const data = await response.json();
            
            if (data.success) {
                this.showNotification('Configuration saved', 'success');
            } else {
                this.showNotification(data.error || 'Save failed', 'error');
            }
        } catch (error) {
            console.error('Error saving configuration:', error);
            this.showNotification('Invalid JSON or save error', 'error');
        }
    }
    
    refreshCurrentSection() {
        if (this.currentSection === 'dashboard') {
            this.loadDashboard();
        } else {
            this.loadSectionData(this.currentSection);
        }
    }
    
    showNotification(message, type = 'info') {
        const container = document.getElementById('notifications');
        const notification = document.createElement('div');
        
        const colors = {
            success: 'bg-green-500',
            error: 'bg-red-500',
            warning: 'bg-yellow-500',
            info: 'bg-blue-500'
        };
        
        notification.className = `${colors[type]} text-white px-4 py-2 rounded-lg shadow-lg`;
        notification.textContent = message;
        
        container.appendChild(notification);
        
        setTimeout(() => {
            notification.remove();
        }, 5000);
    }
    
    // Utility methods
    formatTimeAgo(date) {
        const diff = Date.now() - date.getTime();
        const minutes = Math.floor(diff / 60000);
        const hours = Math.floor(minutes / 60);
        
        if (hours > 0) {
            return `${hours} hour${hours > 1 ? 's' : ''} ago`;
        } else {
            return `${minutes} minute${minutes > 1 ? 's' : ''} ago`;
        }
    }
    
    getScoreColor(score) {
        if (score >= 80) return 'text-green-600';
        if (score >= 60) return 'text-yellow-600';
        return 'text-red-600';
    }
    
    getRecommendationBorderColor(priority) {
        if (priority >= 8) return 'border-red-500';
        if (priority >= 6) return 'border-yellow-500';
        return 'border-blue-500';
    }
    
    getPriorityBadgeColor(priority) {
        if (priority >= 8) return 'bg-red-100 text-red-800';
        if (priority >= 6) return 'bg-yellow-100 text-yellow-800';
        return 'bg-blue-100 text-blue-800';
    }
    
    formatStrategy(strategy) {
        return strategy.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());
    }
    
    formatModelName(name) {
        return name.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());
    }
    
    showPipelineDetails(repo, branch) {
        const detailsContainer = document.getElementById('pipeline-details');
        detailsContainer.innerHTML = `
            <div class="space-y-3">
                <h5 class="font-medium">${repo}</h5>
                <p class="text-sm text-gray-600">Branch: ${branch}</p>
                <div class="mt-4">
                    <button class="w-full bg-blue-500 text-white py-2 rounded-lg hover:bg-blue-600 text-sm">
                        View Full Analysis
                    </button>
                </div>
            </div>
        `;
    }
    
    filterRecommendations() {
        // Implementation for filtering recommendations
        // This would filter the displayed recommendations based on selected filters
        console.log('Filtering recommendations...');
    }
}

// Initialize dashboard when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    window.dashboard = new OptimizerDashboard();
});