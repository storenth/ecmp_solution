#!/usr/bin/env python3
"""
Deploy ECMP topology using Containerlab
"""

import argparse
import logging
import os
import subprocess
import sys
import yaml
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from scripts.utils import setup_logging, load_config, run_command


def generate_topology(num_paths, config):
    """Generate topology file for N paths"""
    from jinja2 import Environment, FileSystemLoader
    
    # Load template
    env = Environment(loader=FileSystemLoader('topology'))
    template = env.get_template('topology.n-paths.yaml.j2')
    
    # Prepare template variables
    template_vars = {
        'num_paths': num_paths,
        'frr_version': '8.5',
        'router_asn': config['topology']['router']['asn'],
        'router_id': '1.1.1.1',
        'source_network': config['topology']['base_network'],
        'destination_network': '192.168.200.0/24',
        'source_ip': '192.168.1.1',
        'source_prefix': 24,
        'paths': []
    }
    
    # Generate path configurations
    for i in range(num_paths):
        path = {
            'network': f'10.0.{i+1}.0/24',
            'gateway': f'10.0.{i+1}.2',
            'router_ip': f'10.0.{i+1}.1',
            'prefix': 24,
            'asn': 65001 + i + 1
        }
        template_vars['paths'].append(path)
    
    # Render template
    topology_content = template.render(**template_vars)
    
    # Write to file
    output_file = f'topology/topology-{num_paths}-paths.yaml'
    with open(output_file, 'w') as f:
        f.write(topology_content)
    
    logging.info(f"Generated topology file: {output_file}")
    return output_file


def generate_frr_config(num_paths, config):
    """Generate FRR configuration"""
    from jinja2 import Environment, FileSystemLoader
    
    # Load template
    env = Environment(loader=FileSystemLoader('topology/frr'))
    template = env.get_template('ecmp-router.conf.j2')
    
    # Prepare template variables
    template_vars = {
        'frr_version': '8.5',
        'router_asn': config['topology']['router']['asn'],
        'router_id': '1.1.1.1',
        'source_network': config['topology']['base_network'],
        'destination_network': '192.168.200.0/24',
        'source_ip': '192.168.1.1',
        'source_prefix': 24,
        'paths': []
    }
    
    # Generate path configurations
    for i in range(num_paths):
        path = {
            'network': f'10.0.{i+1}.0/24',
            'gateway': f'10.0.{i+1}.2',
            'router_ip': f'10.0.{i+1}.1',
            'prefix': 24,
            'asn': 65001 + i + 1
        }
        template_vars['paths'].append(path)
    
    # Render template
    frr_content = template.render(**template_vars)
    
    # Write to file
    output_file = 'topology/frr/ecmp-router.conf'
    with open(output_file, 'w') as f:
        f.write(frr_content)
    
    logging.info(f"Generated FRR configuration: {output_file}")
    return output_file


def deploy_topology(topology_file, config):
    """Deploy topology using Containerlab"""
    logging.info(f"Deploying topology from {topology_file}")
    
    # Check if containerlab is installed
    try:
        result = run_command(['containerlab', 'version'])
        logging.info(f"Containerlab version: {result.stdout.strip()}")
    except subprocess.CalledProcessError:
        logging.error("Containerlab is not installed")
        sys.exit(1)
    
    # Deploy topology
    try:
        result = run_command([
            'containerlab', 'deploy',
            '-t', topology_file,
            '--reconfigure'
        ])
        logging.info("Topology deployed successfully")
    except subprocess.CalledProcessError as e:
        logging.error(f"Failed to deploy topology: {e}")
        sys.exit(1)


def verify_deployment(config):
    """Verify that topology is deployed correctly"""
    logging.info("Verifying deployment")
    
    # Check if containers are running
    try:
        result = run_command(['docker', 'ps', '--format', '{{.Names}}'])
        containers = result.stdout.strip().split('\n')
        
        expected_containers = ['clab-ecmp-2-paths-source', 
                              'clab-ecmp-2-paths-ecmp-router',
                              'clab-ecmp-2-paths-path1-router',
                              'clab-ecmp-2-paths-path2-router',
                              'clab-ecmp-2-paths-destination']
        
        for container in expected_containers:
            if container not in containers:
                logging.warning(f"Container {container} not found")
            else:
                logging.info(f"Container {container} is running")
    except subprocess.CalledProcessError as e:
        logging.error(f"Failed to check containers: {e}")
        sys.exit(1)
    
    # Check routing table on ECMP router
    try:
        result = run_command([
            'docker', 'exec', 'clab-ecmp-2-paths-ecmp-router',
            'vtysh', '-c', 'show ip route'
        ])
        logging.info("Routing table verified")
    except subprocess.CalledProcessError as e:
        logging.error(f"Failed to check routing table: {e}")
        sys.exit(1)
    
    # Check kernel hash policy
    try:
        result = run_command([
            'docker', 'exec', 'clab-ecmp-2-paths-ecmp-router',
            'sysctl', 'net.ipv4.fib_multipath_hash_policy'
        ])
        hash_policy = result.stdout.strip().split('=')[1].strip()
        logging.info(f"Kernel hash policy: {hash_policy}")
        
        if hash_policy != '1':
            logging.warning("Kernel hash policy is not set to 1 (L4 hashing)")
    except subprocess.CalledProcessError as e:
        logging.error(f"Failed to check kernel hash policy: {e}")
        sys.exit(1)


def main():
    """Main function"""
    parser = argparse.ArgumentParser(description='Deploy ECMP topology')
    parser.add_argument('--num-paths', type=int, default=2,
                       help='Number of ECMP paths (default: 2)')
    parser.add_argument('--topology', type=str,
                       help='Topology file to use (default: auto-generated)')
    parser.add_argument('--config', type=str, default='config/test_config.yaml',
                       help='Configuration file (default: config/test_config.yaml)')
    parser.add_argument('--verify', action='store_true',
                       help='Verify deployment after deploying')
    parser.add_argument('--verbose', action='store_true',
                       help='Enable verbose output')
    
    args = parser.parse_args()
    
    # Setup logging
    log_level = logging.DEBUG if args.verbose else logging.INFO
    setup_logging(log_level)
    
    # Load configuration
    config = load_config(args.config)
    
    # Generate topology file if not provided
    if args.topology:
        topology_file = args.topology
    else:
        topology_file = generate_topology(args.num_paths, config)
    
    # Generate FRR configuration
    generate_frr_config(args.num_paths, config)
    
    # Deploy topology
    deploy_topology(topology_file, config)
    
    # Verify deployment if requested
    if args.verify:
        verify_deployment(config)
    
    logging.info("Deployment completed successfully")


if __name__ == '__main__':
    main()
