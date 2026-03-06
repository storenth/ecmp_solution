#!/bin/bash
set -e

# Start FRR services
echo "Starting FRR services..."
service frr start

# Configure sysctl for ECMP hash policy
echo "Configuring kernel hash policy..."
sysctl -w net.ipv4.fib_multipath_hash_policy=1
sysctl -w net.ipv6.fib_multipath_hash_policy=1

# Wait for FRR to be ready
echo "Waiting for FRR to be ready..."
sleep 5

# Execute the provided command or start bash
if [ $# -gt 0 ]; then
    exec "$@"
else
    exec bash
fi
