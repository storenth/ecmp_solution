#!/usr/bin/env python3
"""
Analyze captured traffic for ECMP hash validation
"""

import argparse
import json
import logging
import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

import numpy as np
from scipy.stats import chisquare
import pyshark

from scripts.utils import setup_logging, load_config


class TrafficAnalyzer:
    """Analyze captured traffic for ECMP validation"""
    
    def __init__(self, config):
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Get analysis parameters
        self.metrics = config['analysis']['metrics']
        self.output_formats = config['analysis']['output_formats']
        self.output_dir = Path('results/analysis')
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Get thresholds
        self.thresholds = config['thresholds']
        
        # Get number of paths
        self.num_paths = config['topology']['num_paths']
        
        # Get capture directory
        self.capture_dir = Path(config['capture']['output_dir'])
        
    def count_packets(self, pcap_file):
        """Count packets in PCAP file"""
        self.logger.info(f"Counting packets in {pcap_file}")
        
        try:
            cap = pyshark.FileCapture(str(pcap_file))
            count = sum(1 for _ in cap)
            cap.close()
            return count
        except Exception as e:
            self.logger.error(f"Error counting packets: {e}")
            return 0
    
    def sum_bytes(self, pcap_file):
        """Sum bytes in PCAP file"""
        self.logger.info(f"Summing bytes in {pcap_file}")
        
        try:
            cap = pyshark.FileCapture(str(pcap_file))
            total_bytes = sum(int(packet.length) for packet in cap)
            cap.close()
            return total_bytes
        except Exception as e:
            self.logger.error(f"Error summing bytes: {e}")
            return 0
    
    def calculate_distribution(self, packet_counts):
        """Calculate distribution percentages"""
        total = sum(packet_counts.values())
        distribution = {}
        
        for path, count in packet_counts.items():
            percentage = (count / total) * 100 if total > 0 else 0
            distribution[path] = percentage
        
        return distribution
    
    def calculate_deviation(self, distribution):
        """Calculate deviation from expected distribution"""
        expected = 100.0 / self.num_paths
        deviations = {}
        
        for path, percentage in distribution.items():
            deviation = abs(percentage - expected)
            deviations[path] = deviation
        
        return deviations
    
    def chi_square_test(self, packet_counts):
        """Perform chi-square test for distribution"""
        self.logger.info("Performing chi-square test")
        
        total = sum(packet_counts.values())
        expected = total / self.num_paths
        
        observed = list(packet_counts.values())
        expected_values = [expected] * self.num_paths
        
        try:
            statistic, p_value = chisquare(observed, f_exp=expected_values)
            return {
                'statistic': statistic,
                'p_value': p_value,
                'pass': p_value > self.thresholds['max_p_value']
            }
        except Exception as e:
            self.logger.error(f"Error performing chi-square test: {e}")
            return None
    
    def calculate_entropy(self, packet_counts):
        """Calculate Shannon entropy"""
        self.logger.info("Calculating entropy")
        
        total = sum(packet_counts.values())
        probabilities = [count / total for count in packet_counts.values()]
        
        entropy = -sum(p * np.log2(p) for p in probabilities if p > 0)
        max_entropy = np.log2(self.num_paths)
        
        return {
            'entropy': entropy,
            'max_entropy': max_entropy,
            'pass': entropy > (0.9 * max_entropy)
        }
    
    def analyze_captures(self):
        """Analyze all captured traffic"""
        self.logger.info("Analyzing captured traffic")
        
        results = {
            'packet_counts': {},
            'byte_counts': {},
            'distribution': {},
            'deviations': {},
            'chi_square': None,
            'entropy': None,
            'overall_status': 'PASS'
        }
        
        # Count packets and bytes on each path
        for i in range(1, self.num_paths + 1):
            pcap_file = self.capture_dir / f"path{i}.pcap"
            
            if not pcap_file.exists():
                self.logger.error(f"Capture file not found: {pcap_file}")
                results['overall_status'] = 'FAIL'
                continue
            
            packet_count = self.count_packets(pcap_file)
            byte_count = self.sum_bytes(pcap_file)
            
            results['packet_counts'][f'path{i}'] = packet_count
            results['byte_counts'][f'path{i}'] = byte_count
        
        # Calculate distribution
        results['distribution'] = self.calculate_distribution(results['packet_counts'])
        
        # Calculate deviations
        results['deviations'] = self.calculate_deviation(results['distribution'])
        
        # Check minimum packets per path
        for path, count in results['packet_counts'].items():
            if count < self.thresholds['min_packets_per_path']:
                self.logger.warning(f"Path {path} has less than minimum packets: {count}")
                results['overall_status'] = 'FAIL'
        
        # Check distribution deviation
        for path, deviation in results['deviations'].items():
            if deviation > self.thresholds['distribution_deviation']:
                self.logger.warning(f"Path {path} deviation exceeds threshold: {deviation}%")
                results['overall_status'] = 'FAIL'
        
        # Perform chi-square test
        results['chi_square'] = self.chi_square_test(results['packet_counts'])
        if results['chi_square'] and not results['chi_square']['pass']:
            self.logger.warning("Chi-square test failed")
            results['overall_status'] = 'FAIL'
        
        # Calculate entropy
        results['entropy'] = self.calculate_entropy(results['packet_counts'])
        if results['entropy'] and not results['entropy']['pass']:
            self.logger.warning("Entropy test failed")
            results['overall_status'] = 'FAIL'
        
        return results
    
    def save_results(self, results):
        """Save analysis results to file"""
        self.logger.info("Saving analysis results")
        
        # Save as JSON
        if 'json' in self.output_formats:
            json_file = self.output_dir / 'results.json'
            with open(json_file, 'w') as f:
                json.dump(results, f, indent=2)
            self.logger.info(f"Saved results to {json_file}")
        
        # Save as CSV
        if 'csv' in self.output_formats:
            csv_file = self.output_dir / 'results.csv'
            with open(csv_file, 'w') as f:
                f.write('Path,Packets,Bytes,Percentage,Deviation\n')
                for i in range(1, self.num_paths + 1):
                    path = f'path{i}'
                    packets = results['packet_counts'].get(path, 0)
                    bytes_count = results['byte_counts'].get(path, 0)
                    percentage = results['distribution'].get(path, 0)
                    deviation = results['deviations'].get(path, 0)
                    f.write(f"{path},{packets},{bytes_count},{percentage:.2f},{deviation:.2f}\n")
            self.logger.info(f"Saved results to {csv_file}")
        
        # Save summary
        summary_file = self.output_dir / 'summary.txt'
        with open(summary_file, 'w') as f:
            f.write("ECMP Hash Validation Analysis Results\n")
            f.write("=" * 50 + "\n\n")
            
            f.write("Packet Counts:\n")
            for i in range(1, self.num_paths + 1):
                path = f'path{i}'
                packets = results['packet_counts'].get(path, 0)
                percentage = results['distribution'].get(path, 0)
                f.write(f"  {path}: {packets} packets ({percentage:.2f}%)\n")
            
            f.write("\nByte Counts:\n")
            for i in range(1, self.num_paths + 1):
                path = f'path{i}'
                bytes_count = results['byte_counts'].get(path, 0)
                f.write(f"  {path}: {bytes_count} bytes\n")
            
            f.write("\nDeviations:\n")
            for i in range(1, self.num_paths + 1):
                path = f'path{i}'
                deviation = results['deviations'].get(path, 0)
                f.write(f"  {path}: {deviation:.2f}%\n")
            
            if results['chi_square']:
                f.write("\nChi-Square Test:\n")
                f.write(f"  Statistic: {results['chi_square']['statistic']:.4f}\n")
                f.write(f"  p-value: {results['chi_square']['p_value']:.4f}\n")
                f.write(f"  Status: {'PASS' if results['chi_square']['pass'] else 'FAIL'}\n")
            
            if results['entropy']:
                f.write("\nEntropy:\n")
                f.write(f"  Entropy: {results['entropy']['entropy']:.4f} bits\n")
                f.write(f"  Max Entropy: {results['entropy']['max_entropy']:.4f} bits\n")
                f.write(f"  Status: {'PASS' if results['entropy']['pass'] else 'FAIL'}\n")
            
            f.write(f"\nOverall Status: {results['overall_status']}\n")
        
        self.logger.info(f"Saved summary to {summary_file}")


def main():
    """Main function"""
    parser = argparse.ArgumentParser(description='Analyze captured traffic for ECMP testing')
    parser.add_argument('--capture-dir', type=str,
                       help='Directory containing capture files (overrides config)')
    parser.add_argument('--output-dir', type=str,
                       help='Output directory for analysis results (overrides config)')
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
    
    # Override config with command-line arguments
    if args.capture_dir:
        config['capture']['output_dir'] = args.capture_dir
    if args.output_dir:
        config['analysis']['output_dir'] = args.output_dir
    
    # Create traffic analyzer
    analyzer = TrafficAnalyzer(config)
    
    # Analyze captures
    results = analyzer.analyze_captures()
    
    # Save results
    analyzer.save_results(results)
    
    # Print summary
    logging.info("Analysis completed")
    logging.info(f"Overall status: {results['overall_status']}")
    
    # Exit with appropriate code
    sys.exit(0 if results['overall_status'] == 'PASS' else 1)


if __name__ == '__main__':
    main()
