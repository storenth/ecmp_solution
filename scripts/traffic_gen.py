#!/usr/bin/env python3
"""
Generate traffic for ECMP hash validation testing
"""

import argparse
import logging
import random
import sys
import time
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from scapy.all import IP, TCP, UDP, ICMP, send, Raw
from scripts.utils import setup_logging, load_config


class TrafficGenerator:
    """Generate traffic for ECMP testing"""
    
    def __init__(self, config):
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Get traffic parameters
        self.source_ip = config['traffic']['source_ip']
        self.destination_ip = config['traffic']['destination_ip']
        self.source_port_range = config['traffic']['source_port_range']
        self.destination_port = config['traffic']['destination_port']
        self.iterations = config['test']['iterations']
        self.duration = config['test']['duration']
        
        # Get traffic types
        self.traffic_types = config['traffic']['types']
        
    def generate_tcp_traffic(self, traffic_config):
        """Generate TCP traffic"""
        self.logger.info(f"Generating TCP traffic: {traffic_config['rate']} pps")
        
        packet_size = traffic_config.get('packet_size', 1500)
        rate = traffic_config.get('rate', 1000)
        iterations = int(self.iterations * (rate / 1000))
        interval = 1.0 / rate
        
        for i in range(iterations):
            src_port = random.randint(*self.source_port_range)
            
            # Create TCP packet
            packet = IP(src=self.source_ip, dst=self.destination_ip) / \
                     TCP(sport=src_port, dport=self.destination_port)
            
            # Add payload if needed
            if packet_size > 54:  # IP + TCP header size
                payload_size = packet_size - 54
                packet = packet / Raw(b'X' * payload_size)
            
            send(packet, verbose=0)
            
            # Control rate
            if i % 100 == 0:
                time.sleep(interval * 100)
        
        self.logger.info(f"Generated {iterations} TCP packets")
    
    def generate_udp_traffic(self, traffic_config):
        """Generate UDP traffic"""
        self.logger.info(f"Generating UDP traffic: {traffic_config['rate']} pps")
        
        packet_size = traffic_config.get('packet_size', 1500)
        rate = traffic_config.get('rate', 1000)
        iterations = int(self.iterations * (rate / 1000))
        interval = 1.0 / rate
        
        for i in range(iterations):
            src_port = random.randint(*self.source_port_range)
            
            # Create UDP packet
            packet = IP(src=self.source_ip, dst=self.destination_ip) / \
                     UDP(sport=src_port, dport=self.destination_port)
            
            # Add payload if needed
            if packet_size > 28:  # IP + UDP header size
                payload_size = packet_size - 28
                packet = packet / Raw(b'X' * payload_size)
            
            send(packet, verbose=0)
            
            # Control rate
            if i % 100 == 0:
                time.sleep(interval * 100)
        
        self.logger.info(f"Generated {iterations} UDP packets")
    
    def generate_icmp_traffic(self, traffic_config):
        """Generate ICMP traffic"""
        self.logger.info(f"Generating ICMP traffic: {traffic_config['rate']} pps")
        
        packet_size = traffic_config.get('packet_size', 64)
        rate = traffic_config.get('rate', 500)
        iterations = int(self.iterations * (rate / 1000))
        interval = 1.0 / rate
        
        for i in range(iterations):
            # Create ICMP packet
            packet = IP(src=self.source_ip, dst=self.destination_ip) / ICMP()
            
            # Add payload if needed
            if packet_size > 28:  # IP + ICMP header size
                payload_size = packet_size - 28
                packet = packet / Raw(b'X' * payload_size)
            
            send(packet, verbose=0)
            
            # Control rate
            if i % 100 == 0:
                time.sleep(interval * 100)
        
        self.logger.info(f"Generated {iterations} ICMP packets")
    
    def generate_mixed_traffic(self):
        """Generate mixed traffic (TCP, UDP, ICMP)"""
        self.logger.info("Generating mixed traffic")
        
        total_packets = 0
        start_time = time.time()
        
        for traffic_type in self.traffic_types:
            if traffic_type['protocol'] == 'tcp':
                self.generate_tcp_traffic(traffic_type)
            elif traffic_type['protocol'] == 'udp':
                self.generate_udp_traffic(traffic_type)
            elif traffic_type['protocol'] == 'icmp':
                self.generate_icmp_traffic(traffic_type)
            
            total_packets += int(self.iterations * (traffic_type['rate'] / 1000))
        
        elapsed_time = time.time() - start_time
        self.logger.info(f"Generated {total_packets} total packets in {elapsed_time:.2f} seconds")
    
    def generate_traffic(self, traffic_type=None):
        """Generate traffic based on type"""
        if traffic_type:
            # Generate specific traffic type
            for t in self.traffic_types:
                if t['protocol'] == traffic_type:
                    if traffic_type == 'tcp':
                        self.generate_tcp_traffic(t)
                    elif traffic_type == 'udp':
                        self.generate_udp_traffic(t)
                    elif traffic_type == 'icmp':
                        self.generate_icmp_traffic(t)
                    return
            self.logger.error(f"Unknown traffic type: {traffic_type}")
        else:
            # Generate all traffic types
            self.generate_mixed_traffic()


def main():
    """Main function"""
    parser = argparse.ArgumentParser(description='Generate traffic for ECMP testing')
    parser.add_argument('--type', type=str, choices=['tcp', 'udp', 'icmp', 'mixed'],
                       default='mixed', help='Traffic type to generate (default: mixed)')
    parser.add_argument('--config', type=str, default='config/test_config.yaml',
                       help='Configuration file (default: config/test_config.yaml)')
    parser.add_argument('--verbose', action='store_true',
                       help='Enable verbose output')
    
    args = parser.parse_args()
    
    # Setup logging
    log_level = logging.DEBUG if args.verbose else logging.INFO
    setup_logging(log_level)
    
    # Load configuration
    config = load_config(args.config)
    
    # Create traffic generator
    generator = TrafficGenerator(config)
    
    # Generate traffic
    generator.generate_traffic(args.type)
    
    logging.info("Traffic generation completed")


if __name__ == '__main__':
    main()
