pipeline {
    agent any

    options {
        disableConcurrentBuilds()
    }

    environment {
        COMPOSE_PROJECT_NAME = 'sentinels-jenkins-ci'
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Python checks') {
            steps {
                sh '''
                    set -eu
                    python3 -m venv .venv
                    . .venv/bin/activate
                    python -m pip install --upgrade pip
                    python -m pip install -r service/requirements-dev.txt
                    python -m compileall -q service tests
                    python -m pytest -q
                '''
            }
        }

        stage('Build and smoke test') {
            steps {
                withCredentials([
                    string(credentialsId: 'sentinels-demo-token', variable: 'DEMO_TOKEN'),
                    string(credentialsId: 'sentinels-grafana-admin-password', variable: 'GRAFANA_ADMIN_PASSWORD')
                ]) {
                    sh '''
                        set -eu

                        docker compose config --quiet
                        docker compose up --detach --build

                        wait_for_url() {
                            url="$1"
                            attempts=30
                            while [ "$attempts" -gt 0 ]; do
                                if curl --fail --silent --show-error "$url" >/dev/null; then
                                    return 0
                                fi
                                attempts=$((attempts - 1))
                                sleep 2
                            done
                            echo "Timed out waiting for $url"
                            return 1
                        }

                        wait_for_url http://localhost:8000/healthz
                        wait_for_url http://localhost:8000/readyz
                        wait_for_url http://localhost:9090/-/ready
                        wait_for_url http://localhost:3000/api/health

                        curl --fail --silent http://localhost:8000/metrics | grep -q 'sentinel_demo_build_info'
                        curl --fail --silent http://localhost:9090/api/v1/targets | grep -q '"health":"up"'

                        docker compose ps
                    '''
                }
            }
        }
    }

    post {
        always {
            withCredentials([
                string(credentialsId: 'sentinels-demo-token', variable: 'DEMO_TOKEN'),
                string(credentialsId: 'sentinels-grafana-admin-password', variable: 'GRAFANA_ADMIN_PASSWORD')
            ]) {
                sh '''
                    docker compose logs --no-color || true
                    docker compose down --volumes --remove-orphans || true
                '''
            }
            sh 'rm -rf .venv'
        }
    }
}
