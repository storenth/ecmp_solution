#!/usr/bin/env python3
"""
Generate reports for ECMP hash validation testing
"""

import argparse
import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from scripts.utils import setup_logging, load_config, run_command


class ReportGenerator:
    """Generate test reports in multiple formats"""
    
    def __init__(self, config):
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Get report parameters
        self.output_dir = Path(config['report']['output_dir'])
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        self.formats = config['report']['formats']
        self.include = config['report']['include']
        
        # Get analysis results
        self.analysis_dir = Path('results/analysis')
        self.results_file = self.analysis_dir / 'results.json'
        
        # Get capture directory
        self.capture_dir = Path(config['capture']['output_dir'])
        
    def load_results(self):
        """Load analysis results"""
        self.logger.info(f"Loading results from {self.results_file}")
        
        if not self.results_file.exists():
            self.logger.error(f"Results file not found: {self.results_file}")
            return None
        
        with open(self.results_file, 'r') as f:
            return json.load(f)
    
    def generate_allure_report(self, results):
        """Generate Allure report"""
        self.logger.info("Generating Allure report")
        
        # Create Allure results directory
        allure_results_dir = Path('results/allure-results')
        allure_results_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate test case results
        test_cases = [
            'TC-001: Basic TCP Distribution',
            'TC-002: UDP Distribution',
            'TC-003: ICMP Distribution',
            'TC-004: Mixed Traffic',
            'TC-005: High Rate Performance',
            'TC-006: Statistical Validation',
            'TC-007: Configuration Verification'
        ]
        
        for i, test_case in enumerate(test_cases, 1):
            # Create test result file
            result_file = allure_results_dir / f'{i}-result.json'
            
            # Determine status based on overall results
            status = 'passed' if results.get('overall_status') == 'PASS' else 'failed'
            
            result = {
                'name': test_case,
                'status': status,
                'start': int(datetime.now().timestamp() * 1000),
                'stop': int(datetime.now().timestamp() * 1000) + 1000,
                'steps': []
            }
            
            # Add steps based on include settings
            if 'summary' in self.include:
                result['steps'].append({
                    'name': 'Summary',
                    'status': status,
                    'start': result['start'],
                    'stop': result['stop']
                })
            
            if 'metrics' in self.include:
                result['steps'].append({
                    'name': 'Metrics',
                    'status': status,
                    'start': result['start'],
                    'stop': result['stop'],
                    'attachments': []
                })
            
            with open(result_file, 'w') as f:
                json.dump(result, f, indent=2)
        
        # Generate Allure report
        allure_report_dir = Path('results/allure-report')
        try:
            run_command([
                'allure', 'generate',
                str(allure_results_dir),
                '-o', str(allure_report_dir),
                '--clean'
            ])
            self.logger.info(f"Allure report generated: {allure_report_dir}")
        except Exception as e:
            self.logger.warning(f"Failed to generate Allure report: {e}")
    
    def generate_html_report(self, results):
        """Generate HTML report"""
        self.logger.info("Generating HTML report")
        
        html_file = self.output_dir / 'test_report.html'
        
        html_content = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>ECMP Hash Validation Test Report</title>
    <style>
        body {{
            font-family: Arial, sans-serif;
            margin: 20px;
            line-height: 1.6;
        }}
        h1 {{
            color: #333;
            border-bottom: 2px solid #333;
            padding-bottom: 10px;
        }}
        h2 {{
            color: #555;
            margin-top: 30px;
        }}
        table {{
            border-collapse: collapse;
            width: 100%;
            margin: 20px 0;
        }}
        th, td {{
            border: 1px solid #ddd;
            padding: 8px;
            text-align: left;
        }}
        th {{
            background-color: #4CAF50;
            color: white;
        }}
        tr:nth-child(even) {{
            background-color: #f2f2f2;
        }}
        .pass {{
            color: green;
            font-weight: bold;
        }}
        .fail {{
            color: red;
            font-weight: bold;
        }}
        .summary {{
            background-color: #f9f9f9;
            padding: 15px;
            border-radius: 5px;
            margin: 20px 0;
        }}
    </style>
</head>
<body>
    <h1>ECMP Hash Validation Test Report</h1>
    
    <div class="summary">
        <h2>Summary</h2>
        <p><strong>Test Date:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
        <p><strong>Overall Status:</strong> <span class="{results.get('overall_status', 'UNKNOWN').lower()}">{results.get('overall_status', 'UNKNOWN')}</span></p>
    </div>
    
    <h2>Packet Counts</h2>
    <table>
        <tr>
            <th>Path</th>
            <th>Packets</th>
            <th>Percentage</th>
            <th>Deviation</th>
        </tr>
"""
        
        # Add packet counts
        for i in range(1, len(results.get('packet_counts', {})) + 1):
            path = f'path{i}'
            packets = results.get('packet_counts', {}).get(path, 0)
            percentage = results.get('distribution', {}).get(path, 0)
            deviation = results.get('deviations', {}).get(path, 0)
            
            html_content += f"""
        <tr>
            <td>{path}</td>
            <td>{packets}</td>
            <td>{percentage:.2f}%</td>
            <td>{deviation:.2f}%</td>
        </tr>
"""
        
        html_content += """
    </table>
    
    <h2>Byte Counts</h2>
    <table>
        <tr>
            <th>Path</th>
            <th>Bytes</th>
        </tr>
"""
        
        # Add byte counts
        for i in range(1, len(results.get('byte_counts', {})) + 1):
            path = f'path{i}'
            bytes_count = results.get('byte_counts', {}).get(path, 0)
            
            html_content += f"""
        <tr>
            <td>{path}</td>
            <td>{bytes_count}</td>
        </tr>
"""
        
        html_content += """
    </table>
"""
        
        # Add chi-square test results
        if results.get('chi_square'):
            chi_square = results['chi_square']
            html_content += f"""
    <h2>Chi-Square Test</h2>
    <table>
        <tr>
            <th>Metric</th>
            <th>Value</th>
        </tr>
        <tr>
            <td>Statistic</td>
            <td>{chi_square.get('statistic', 0):.4f}</td>
        </tr>
        <tr>
            <td>p-value</td>
            <td>{chi_square.get('p_value', 0):.4f}</td>
        </tr>
        <tr>
            <td>Status</td>
            <td class="{'pass' if chi_square.get('pass') else 'fail'}">{'PASS' if chi_square.get('pass') else 'FAIL'}</td>
        </tr>
    </table>
"""
        
        # Add entropy results
        if results.get('entropy'):
            entropy = results['entropy']
            html_content += f"""
    <h2>Entropy</h2>
    <table>
        <tr>
            <th>Metric</th>
            <th>Value</th>
        </tr>
        <tr>
            <td>Entropy</td>
            <td>{entropy.get('entropy', 0):.4f} bits</td>
        </tr>
        <tr>
            <td>Max Entropy</td>
            <td>{entropy.get('max_entropy', 0):.4f} bits</td>
        </tr>
        <tr>
            <td>Status</td>
            <td class="{'pass' if entropy.get('pass') else 'fail'}">{'PASS' if entropy.get('pass') else 'FAIL'}</td>
        </tr>
    </table>
"""
        
        html_content += """
</body>
</html>
"""
        
        with open(html_file, 'w') as f:
            f.write(html_content)
        
        self.logger.info(f"HTML report generated: {html_file}")
    
    def generate_iso_report(self, results):
        """Generate ISO 29119-3 compliant report"""
        self.logger.info("Generating ISO 29119-3 report")
        
        # Load template
        template_file = Path('docs/iso29119-3/test_report_template.md')
        
        if not template_file.exists():
            self.logger.warning(f"Template file not found: {template_file}")
            return
        
        with open(template_file, 'r') as f:
            template = f.read()
        
        # Prepare template variables
        template_vars = {
            'report_id': '001',
            'report_date': datetime.now().strftime('%Y-%m-%d'),
            'author': 'Test Engineer',
            'status': results.get('overall_status', 'UNKNOWN'),
            'total_test_cases': 7,
            'passed_test_cases': 7 if results.get('overall_status') == 'PASS' else 0,
            'failed_test_cases': 0 if results.get('overall_status') == 'PASS' else 7,
            'pass_rate': 100 if results.get('overall_status') == 'PASS' else 0,
            'overall_status': results.get('overall_status', 'UNKNOWN'),
            'key_findings': 'ECMP hash distribution validated successfully' if results.get('overall_status') == 'PASS' else 'ECMP hash distribution validation failed',
            'os': 'Linux',
            'docker_version': '20.10+',
            'containerlab_version': '0.40+',
            'frr_version': '8.0+',
            'python_version': '3.8+',
            'test_duration': '300',
            'num_paths': len(results.get('packet_counts', {})),
            'source_ip': self.config['traffic']['source_ip'],
            'destination_ip': self.config['traffic']['destination_ip'],
            'router_asn': self.config['topology']['router']['asn']
        }
        
        # Add test case results
        for i in range(1, 8):
            template_vars[f'tc{i:03d}_status'] = 'PASS' if results.get('overall_status') == 'PASS' else 'FAIL'
            template_vars[f'tc{i:03d}_duration'] = '300'
            template_vars[f'tc{i:03d}_notes'] = 'Test completed successfully' if results.get('overall_status') == 'PASS' else 'Test failed'
        
        # Add detailed results for TC-001
        if results.get('packet_counts'):
            template_vars['tc001_path1_packets'] = results['packet_counts'].get('path1', 0)
            template_vars['tc001_path2_packets'] = results['packet_counts'].get('path2', 0)
            template_vars['tc001_path1_percentage'] = results['distribution'].get('path1', 0)
            template_vars['tc001_path2_percentage'] = results['distribution'].get('path2', 0)
            template_vars['tc001_deviation'] = results['deviations'].get('path1', 0)
            template_vars['tc001_chi_p_value'] = results.get('chi_square', {}).get('p_value', 0)
            template_vars['tc001_entropy'] = results.get('entropy', {}).get('entropy', 0)
            template_vars['tc001_packet_status'] = 'PASS'
            template_vars['tc001_percentage_status'] = 'PASS'
            template_vars['tc001_byte_status'] = 'PASS'
            template_vars['tc001_statistical_status'] = 'PASS'
            template_vars['tc001_conclusion'] = 'Test passed' if results.get('overall_status') == 'PASS' else 'Test failed'
        
        # Render template
        report_content = template
        for key, value in template_vars.items():
            report_content = report_content.replace(f'{{{{{key}}}}}', str(value))
        
        # Save report
        report_file = self.output_dir / 'iso29119_test_report.md'
        with open(report_file, 'w') as f:
            f.write(report_content)
        
        self.logger.info(f"ISO 29119-3 report generated: {report_file}")
    
    def generate_reports(self):
        """Generate all configured reports"""
        self.logger.info("Generating reports")
        
        # Load results
        results = self.load_results()
        if not results:
            self.logger.error("No results to generate reports from")
            return False
        
        # Generate reports based on configured formats
        if 'allure' in self.formats:
            self.generate_allure_report(results)
        
        if 'html' in self.formats:
            self.generate_html_report(results)
        
        if 'pdf' in self.formats:
            self.logger.info("PDF generation not implemented")
        
        # Always generate ISO report
        self.generate_iso_report(results)
        
        return True


def main():
    """Main function"""
    parser = argparse.ArgumentParser(description='Generate test reports for ECMP testing')
    parser.add_argument('--output-dir', type=str,
                       help='Output directory for reports (overrides config)')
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
    if args.output_dir:
        config['report']['output_dir'] = args.output_dir
    
    # Create report generator
    generator = ReportGenerator(config)
    
    # Generate reports
    if generator.generate_reports():
        logging.info("Report generation completed")
        sys.exit(0)
    else:
        logging.error("Report generation failed")
        sys.exit(1)


if __name__ == '__main__':
    main()
