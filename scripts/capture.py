#!/usr/bin/env python3
"""
Capture traffic for ECMP hash validation testing
"""

import argparse
import logging
import os
import subprocess
import sys
import time
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from scripts.utils import setup_logging, load_config, run_command


class TrafficCapture:
    """Capture traffic on ECMP paths"""
    
    def __init__(self, config):
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Get capture parameters
        self.interface = config['capture']['interface']
        self.filter = config['capture']['filter']
        self.duration = config['capture']['duration']
        self.output_dir = Path(config['capture']['output_dir'])
        
        # Create output directory
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Get number of paths
        self.num_paths = config['topology']['num_paths']
        
    def start_capture(self, path_num):
        """Start tcpdump capture on a specific path"""
        interface = f"eth{path_num}"
        output_file = self.output_dir / f"path{path_num}.pcap"
        
        self.logger.info(f"Starting capture on {interface} to {output_file}")
        
        # Build tcpdump command
        cmd = [
            'tcpdump',
            '-i', interface,
            '-w', str(output_file),
            self.filter
        ]
        
        # Start tcpdump in background
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        
        return process
    
    def stop_capture(self, process):
        """Stop tcpdump capture"""
        self.logger.info("Stopping capture")
        process.terminate()
        process.wait(timeout=10)
    
    def capture_all_paths(self):
        """Capture traffic on all paths"""
        self.logger.info(f"Capturing traffic on {self.num_paths} paths for {self.duration} seconds")
        
        # Start captures on all paths
        processes = []
        for i in range(1, self.num_paths + 1):
            process = self.start_capture(i)
            processes.append(process)
            time.sleep(1)  # Give tcpdump time to start
        
        # Wait for specified duration
        self.logger.info(f"Capturing for {self.duration} seconds...")
        time.sleep(self.duration)
        
        # Stop all captures
        for process in processes:
            self.stop_capture(process)
        
        self.logger.info("Capture completed")
    
    def verify_captures(self):
        """Verify that captures were successful"""
        self.logger.info("Verifying captures")
        
        for i in range(1, self.num_paths + 1):
            pcap_file = self.output_dir / f"path{i}.pcap"
            
            if not pcap_file.exists():
                self.logger.error(f"Capture file not found: {pcap_file}")
                return False
            
            # Check file size
            file_size = pcap_file.stat().st_size
            if file_size == 0:
                self.logger.error(f"Capture file is empty: {pcap_file}")
                return False
            
            self.logger.info(f"Capture file {pcap_file}: {file_size} bytes")
        
        return True
    
    def get_capture_stats(self):
        """Get statistics from capture files"""
        stats = {}
        
        for i in range(1, self.num_paths + 1):
            pcap_file = self.output_dir / f"path{i}.pcap"
            
            # Use tcpdump to count packets
            cmd = ['tcpdump', '-r', str(pcap_file), '-c', '0']
            result = run_command(cmd)
            
            # Parse output to get packet count
            lines = result.stderr.split('\n')
            for line in lines:
                if 'packets captured' in line:
                    packet_count = int(line.split()[0])
                    stats[f'path{i}'] = packet_count
                    break
            
            # Get file size
            stats[f'path{i}_bytes'] = pcap_file.stat().st_size
        
        return stats


def main():
    """Main function"""
    parser = argparse.ArgumentParser(description='Capture traffic for ECMP testing')
    parser.add_argument('--duration', type=int,
                       help='Capture duration in seconds (overrides config)')
    parser.add_argument('--interface', type=str,
                       help='Interface to capture on (overrides config)')
    parser.add_argument('--filter', type=str,
                       help='BPF filter (overrides config)')
    parser.add_argument('--output-dir', type=str,
                       help='Output directory for captures (overrides config)')
    parser.add_argument('--config', type=str, default='config/test_config.yaml',
                       help='Configuration file (default: config/test_config.yaml)')
    parser.add_argument('--verify', action='store_true',
                       help='Verify captures after capturing')
    parser.add_argument('--stats', action='store_true',
                       help='Show capture statistics')
    parser.add_argument('--verbose', action='store_true',
                       help='Enable verbose output')
    
    args = parser.parse_args()
    
    # Setup logging
    log_level = logging.DEBUG if args.verbose else logging.INFO
    setup_logging(log_level)
    
    # Load configuration
    config = load_config(args.config)
    
    # Override config with command-line arguments
    if args.duration:
        config['capture']['duration'] = args.duration
    if args.interface:
        config['capture']['interface'] = args.interface
    if args.filter:
        config['capture']['filter'] = args.filter
    if args.output_dir:
        config['capture']['output_dir'] = args.output_dir
    
    # Create traffic capture
    capture = TrafficCapture(config)
    
    # Capture traffic
    capture.capture_all_paths()
    
    # Verify captures if requested
    if args.verify:
        if not capture.verify_captures():
            logging.error("Capture verification failed")
            sys.exit(1)
    
    # Show statistics if requested
    if args.stats:
        stats = capture.get_capture_stats()
        logging.info("Capture statistics:")
        for path, count in stats.items():
            logging.info(f"  {path}: {count}")
    
    logging.info("Traffic capture completed")


if __name__ == '__main__':
    main()
