#!/usr/bin/env python3
"""
Utility functions for ECMP hash validation testing
"""

import logging
import subprocess
import sys
import yaml
from pathlib import Path


def setup_logging(level=logging.INFO):
    """Setup logging configuration"""
    # Ensure log directory exists
    log_dir = Path('results/logs')
    log_dir.mkdir(parents=True, exist_ok=True)
    
    logging.basicConfig(
        level=level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler('results/logs/test.log')
        ]
    )


def load_config(config_file):
    """Load configuration from YAML file"""
    config_path = Path(config_file)
    
    if not config_path.exists():
        logging.error(f"Configuration file not found: {config_file}")
        sys.exit(1)
    
    with open(config_path, 'r') as f:
        config = yaml.safe_load(f)
    
    logging.info(f"Loaded configuration from {config_file}")
    return config


def run_command(cmd, check=True, capture_output=True):
    """Run a shell command and return the result"""
    logging.debug(f"Running command: {' '.join(cmd)}")
    
    try:
        result = subprocess.run(
            cmd,
            check=check,
            capture_output=capture_output,
            text=True
        )
        return result
    except subprocess.CalledProcessError as e:
        logging.error(f"Command failed: {' '.join(cmd)}")
        logging.error(f"Error: {e.stderr}")
        raise


def ensure_directory(directory):
    """Ensure a directory exists, create if it doesn't"""
    dir_path = Path(directory)
    dir_path.mkdir(parents=True, exist_ok=True)
    return dir_path


def get_container_ip(container_name, interface='eth0'):
    """Get IP address of a container interface"""
    cmd = [
        'docker', 'exec', container_name,
        'ip', '-4', 'addr', 'show', interface
    ]
    
    result = run_command(cmd)
    
    # Parse IP address from output
    for line in result.stdout.split('\n'):
        if 'inet ' in line:
            ip = line.split()[1].split('/')[0]
            return ip
    
    return None


def check_container_running(container_name):
    """Check if a container is running"""
    cmd = ['docker', 'inspect', '-f', '{{.State.Running}}', container_name]
    
    try:
        result = run_command(cmd)
        return result.stdout.strip() == 'true'
    except subprocess.CalledProcessError:
        return False


def wait_for_container(container_name, timeout=60):
    """Wait for a container to be running"""
    import time
    
    for i in range(timeout):
        if check_container_running(container_name):
            logging.info(f"Container {container_name} is running")
            return True
        time.sleep(1)
    
    logging.error(f"Timeout waiting for container {container_name}")
    return False


def get_container_logs(container_name, tail=100):
    """Get logs from a container"""
    cmd = ['docker', 'logs', '--tail', str(tail), container_name]
    
    try:
        result = run_command(cmd)
        return result.stdout
    except subprocess.CalledProcessError as e:
        logging.error(f"Failed to get logs from {container_name}: {e}")
        return None


def execute_in_container(container_name, command):
    """Execute a command inside a container"""
    cmd = ['docker', 'exec', container_name] + command.split()
    
    try:
        result = run_command(cmd)
        return result.stdout
    except subprocess.CalledProcessError as e:
        logging.error(f"Failed to execute command in {container_name}: {e}")
        return None


def ping_test(source_container, destination_ip, count=5):
    """Perform ping test from source to destination"""
    cmd = [
        'docker', 'exec', source_container,
        'ping', '-c', str(count), destination_ip
    ]
    
    try:
        result = run_command(cmd)
        return 'packets transmitted' in result.stdout
    except subprocess.CalledProcessError:
        return False


def get_routing_table(container_name):
    """Get routing table from a container"""
    cmd = ['docker', 'exec', container_name, 'ip', 'route']
    
    try:
        result = run_command(cmd)
        return result.stdout
    except subprocess.CalledProcessError as e:
        logging.error(f"Failed to get routing table from {container_name}: {e}")
        return None


def check_ecmp_paths(container_name, expected_paths):
    """Check if ECMP paths are configured correctly"""
    routing_table = get_routing_table(container_name)
    
    if not routing_table:
        return False
    
    # Count number of equal-cost paths
    path_count = routing_table.count('nexthop')
    
    return path_count == expected_paths


def format_bytes(bytes_value):
    """Format bytes to human-readable format"""
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if bytes_value < 1024.0:
            return f"{bytes_value:.2f} {unit}"
        bytes_value /= 1024.0
    return f"{bytes_value:.2f} PB"


def format_duration(seconds):
    """Format seconds to human-readable duration"""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    
    if hours > 0:
        return f"{hours}h {minutes}m {secs}s"
    elif minutes > 0:
        return f"{minutes}m {secs}s"
    else:
        return f"{secs}s"


def calculate_percentage(value, total):
    """Calculate percentage"""
    if total == 0:
        return 0.0
    return (value / total) * 100


def validate_config(config):
    """Validate configuration"""
    required_sections = ['test', 'topology', 'traffic', 'thresholds', 'capture', 'analysis', 'report']
    
    for section in required_sections:
        if section not in config:
            logging.error(f"Missing required configuration section: {section}")
            return False
    
    # Validate topology
    if 'num_paths' not in config['topology']:
        logging.error("Missing num_paths in topology configuration")
        return False
    
    if config['topology']['num_paths'] < 2:
        logging.error("Number of paths must be at least 2")
        return False
    
    # Validate traffic
    if 'source_ip' not in config['traffic'] or 'destination_ip' not in config['traffic']:
        logging.error("Missing source_ip or destination_ip in traffic configuration")
        return False
    
    # Validate thresholds
    if 'distribution_deviation' not in config['thresholds']:
        logging.error("Missing distribution_deviation in thresholds")
        return False
    
    logging.info("Configuration validation passed")
    return True


def cleanup_containers(prefix='clab-ecmp'):
    """Cleanup containers with specific prefix"""
    cmd = ['docker', 'ps', '-a', '--format', '{{.Names}}']
    
    try:
        result = run_command(cmd)
        containers = result.stdout.strip().split('\n')
        
        for container in containers:
            if container.startswith(prefix):
                logging.info(f"Removing container: {container}")
                run_command(['docker', 'rm', '-f', container], check=False)
    except subprocess.CalledProcessError as e:
        logging.error(f"Failed to cleanup containers: {e}")


def get_system_info():
    """Get system information"""
    import platform
    
    info = {
        'os': platform.system(),
        'os_version': platform.release(),
        'python_version': platform.python_version(),
        'hostname': platform.node()
    }
    
    # Get Docker version
    try:
        result = run_command(['docker', '--version'])
        info['docker_version'] = result.stdout.strip()
    except subprocess.CalledProcessError:
        info['docker_version'] = 'Not installed'
    
    # Get Containerlab version
    try:
        result = run_command(['containerlab', 'version'])
        info['containerlab_version'] = result.stdout.strip()
    except subprocess.CalledProcessError:
        info['containerlab_version'] = 'Not installed'
    
    return info


def print_system_info():
    """Print system information"""
    info = get_system_info()
    
    logging.info("System Information:")
    logging.info(f"  OS: {info['os']} {info['os_version']}")
    logging.info(f"  Python: {info['python_version']}")
    logging.info(f"  Docker: {info['docker_version']}")
    logging.info(f"  Containerlab: {info['containerlab_version']}")
    logging.info(f"  Hostname: {info['hostname']}")


if __name__ == '__main__':
    # Test utility functions
    setup_logging(logging.DEBUG)
    
    print_system_info()
    
    # Test config loading
    config = load_config('config/test_config.yaml')
    validate_config(config)
