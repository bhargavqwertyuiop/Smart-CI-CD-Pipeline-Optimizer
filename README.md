# Smart CI/CD Pipeline Optimizer

An intelligent CI/CD pipeline optimization system that uses machine learning to analyze build/test times, automatically scale runners based on workload, and provide optimization recommendations.

## 🚀 Features

- **ML-Powered Build Time Prediction**: Uses machine learning models to predict build times and resource requirements
- **Intelligent Auto-scaling**: Automatically scales CI/CD runners based on workload across Kubernetes, AWS, GCP, and Azure
- **Pipeline Analysis**: Comprehensive analysis of pipeline performance with bottleneck identification
- **Optimization Recommendations**: Actionable recommendations for improving pipeline efficiency
- **Multi-Platform Support**: Integrates with GitHub Actions, GitLab CI, Jenkins, and more
- **Real-time Dashboard**: Beautiful web interface for monitoring and configuration
- **REST API**: Complete API for external integrations and automation
- **Cost Optimization**: Tracks and optimizes cloud resource costs

## 🏗️ Architecture

The system consists of several key components:

- **Data Collector**: Gathers metrics from various CI/CD platforms
- **ML Models**: Predict build times and optimize resource allocation
- **Auto-scaler**: Intelligently scales runners based on demand
- **Pipeline Optimizer**: Main orchestration engine
- **Web Dashboard**: User interface for monitoring and configuration
- **REST API**: External integration endpoints

## 📋 Prerequisites

- Python 3.8+
- Redis (for caching and queuing)
- SQLite/PostgreSQL (for data storage)
- Kubernetes cluster (optional, for auto-scaling)
- CI/CD platform access tokens

## 🔧 Installation

1. **Clone the repository**:
   ```bash
   git clone https://github.com/your-org/smart-cicd-optimizer.git
   cd smart-cicd-optimizer
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure the system**:
   ```bash
   cp config.yaml.example config.yaml
   # Edit config.yaml with your settings
   ```

4. **Set up environment variables**:
   ```bash
   export GITHUB_TOKEN="your_github_token"
   export GITLAB_TOKEN="your_gitlab_token"
   export KUBECONFIG="path/to/kubeconfig"
   ```

## 🚀 Quick Start

### 1. Basic Setup

```bash
# Start the optimizer
python main.py

# Or with custom configuration
python main.py --config custom-config.yaml
```

### 2. Health Check

```bash
# Verify all components are working
python main.py --health-check
```

### 3. Test Mode

```bash
# Run basic functionality tests
python main.py --test-mode
```

### 4. Access the Dashboard

Open your browser and navigate to `http://localhost:5000` to access the web dashboard.

## 📖 Configuration

### Basic Configuration

The main configuration is in `config.yaml`:

```yaml
# Database Configuration
database:
  type: "sqlite"
  name: "cicd_optimizer.db"

# CI/CD Platform Integrations
integrations:
  github:
    enabled: true
    token: "${GITHUB_TOKEN}"
  
  gitlab:
    enabled: false
    url: "${GITLAB_URL}"
    token: "${GITLAB_TOKEN}"

# Auto-scaling Configuration
autoscaling:
  enabled: true
  providers:
    kubernetes:
      min_replicas: 1
      max_replicas: 10
      target_cpu_utilization: 70

# ML Model Configuration
ml:
  models:
    build_time_prediction:
      type: "random_forest"
      retrain_interval: 24  # hours
```

### Environment Variables

Set these environment variables for secure credential management:

- `GITHUB_TOKEN`: GitHub personal access token
- `GITLAB_TOKEN`: GitLab personal access token
- `JENKINS_TOKEN`: Jenkins API token
- `KUBECONFIG`: Path to Kubernetes configuration
- `DB_PASSWORD`: Database password (if using PostgreSQL)
- `REDIS_PASSWORD`: Redis password

## 🔌 API Usage

### Build Optimization

```bash
curl -X POST http://localhost:5000/api/optimize \
  -H "Content-Type: application/json" \
  -d '{
    "repository": "owner/repo",
    "branch": "main",
    "test_count": 50,
    "file_changes": 10,
    "build_type": "pull_request"
  }'
```

### Pipeline Analysis

```bash
curl -X POST http://localhost:5000/api/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "repository": "owner/repo",
    "branch": "main",
    "days": 30
  }'
```

### System Status

```bash
curl http://localhost:5000/api/status
```

### Auto-scaling Control

```bash
curl -X POST http://localhost:5000/api/scaling/scale \
  -H "Content-Type: application/json" \
  -d '{
    "provider": "kubernetes",
    "target_count": 5
  }'
```

## 🤖 Machine Learning Models

### Build Time Prediction

The system uses various ML algorithms to predict build times:

- **Random Forest**: Default model for build time prediction
- **Gradient Boosting**: Alternative for complex patterns
- **Neural Networks**: For advanced feature interactions

Features used:
- Test count and historical failure rates
- File changes and commit count
- Dependencies changes
- Time of day and day of week
- Historical build patterns

### Resource Optimization

Predicts optimal resource allocation:
- CPU requirements based on build complexity
- Memory usage patterns
- Runner type recommendations

## 📊 Dashboard Features

### Overview Dashboard
- Real-time system metrics
- Build time trends
- Resource utilization charts
- Recent optimization activities

### Pipeline Analysis
- Pipeline performance scores
- Bottleneck identification
- Historical trend analysis
- Optimization recommendations

### Auto-scaling Management
- Current scaling status
- Manual scaling controls
- Resource utilization monitoring
- Cost tracking

### ML Model Management
- Model training status
- Performance metrics
- Prediction testing
- Model retraining controls

## 🔧 Deployment

### Docker Deployment

1. **Build the image**:
   ```bash
   docker build -t smart-cicd-optimizer .
   ```

2. **Run the container**:
   ```bash
   docker run -d \
     -p 5000:5000 \
     -v $(pwd)/config.yaml:/app/config.yaml \
     -e GITHUB_TOKEN=$GITHUB_TOKEN \
     smart-cicd-optimizer
   ```

### Kubernetes Deployment

1. **Apply the manifests**:
   ```bash
   kubectl apply -f deployment/kubernetes/
   ```

2. **Configure secrets**:
   ```bash
   kubectl create secret generic optimizer-secrets \
     --from-literal=github-token=$GITHUB_TOKEN \
     --from-literal=gitlab-token=$GITLAB_TOKEN
   ```

### Production Considerations

- Use PostgreSQL for production database
- Set up Redis cluster for high availability
- Configure proper logging and monitoring
- Use load balancers for the API
- Set up backup procedures for data

## 🔗 Integrations

### GitHub Actions

Add webhook to your repository:

```yaml
# .github/workflows/optimize.yml
name: Optimize Build
on: [pull_request]

jobs:
  optimize:
    runs-on: ubuntu-latest
    steps:
    - name: Request Optimization
      run: |
        curl -X POST ${{ secrets.OPTIMIZER_URL }}/api/optimize \
          -H "Content-Type: application/json" \
          -d '{
            "repository": "${{ github.repository }}",
            "branch": "${{ github.head_ref }}",
            "build_type": "pull_request"
          }'
```

### GitLab CI

```yaml
# .gitlab-ci.yml
optimize:
  stage: pre-build
  script:
    - |
      curl -X POST $OPTIMIZER_URL/api/optimize \
        -H "Content-Type: application/json" \
        -d '{
          "repository": "'$CI_PROJECT_PATH'",
          "branch": "'$CI_COMMIT_REF_NAME'",
          "build_type": "merge_request"
        }'
```

### Jenkins

```groovy
// Jenkinsfile
pipeline {
    agent any
    stages {
        stage('Optimize') {
            steps {
                script {
                    def response = httpRequest(
                        url: "${env.OPTIMIZER_URL}/api/optimize",
                        httpMode: 'POST',
                        contentType: 'APPLICATION_JSON',
                        requestBody: """
                        {
                            "repository": "${env.JOB_NAME}",
                            "branch": "${env.BRANCH_NAME}",
                            "build_type": "jenkins"
                        }
                        """
                    )
                    echo "Optimization plan: ${response.content}"
                }
            }
        }
    }
}
```

## 📈 Monitoring and Alerts

### Prometheus Metrics

The system exposes metrics for Prometheus monitoring:

- `optimizer_build_optimizations_total`: Total optimizations performed
- `optimizer_time_saved_seconds`: Total time saved
- `optimizer_cost_saved_dollars`: Total cost saved
- `optimizer_active_runners`: Current number of active runners
- `optimizer_model_prediction_accuracy`: ML model accuracy

### Grafana Dashboard

Import the provided Grafana dashboard template from `monitoring/grafana-dashboard.json`.

### Alerting

Set up alerts for:
- High build failure rates
- Excessive build queue lengths
- Model prediction accuracy degradation
- Resource utilization spikes

## 🧪 Testing

### Unit Tests

```bash
pytest tests/unit/
```

### Integration Tests

```bash
pytest tests/integration/
```

### Load Testing

```bash
# Test API endpoints
locust -f tests/load/api_load_test.py
```

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

### Development Setup

```bash
# Install development dependencies
pip install -r requirements-dev.txt

# Run pre-commit hooks
pre-commit install

# Run tests
make test

# Run linting
make lint
```

## 📝 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 📞 Support

- **Documentation**: [Wiki](https://github.com/your-org/smart-cicd-optimizer/wiki)
- **Issues**: [GitHub Issues](https://github.com/your-org/smart-cicd-optimizer/issues)
- **Discussions**: [GitHub Discussions](https://github.com/your-org/smart-cicd-optimizer/discussions)

## 🙏 Acknowledgments

- TensorFlow and scikit-learn communities for ML frameworks
- Kubernetes community for container orchestration
- Flask community for the web framework
- Chart.js for dashboard visualizations

## 📊 Roadmap

- [ ] Advanced ML models (LSTM, Transformers)
- [ ] More cloud provider integrations
- [ ] Advanced caching strategies
- [ ] Multi-region deployment support
- [ ] Cost optimization algorithms
- [ ] Integration with more CI/CD platforms
- [ ] Advanced security features
- [ ] Performance analytics and insights