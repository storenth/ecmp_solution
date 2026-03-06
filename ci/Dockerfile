FROM ubuntu:22.04

# Install dependencies
RUN apt-get update && apt-get install -y \
    containerlab \
    frr \
    python3 \
    python3-pip \
    tcpdump \
    iproute2 \
    iputils-ping \
    net-tools \
    curl \
    git \
    jq \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt /tmp/
RUN pip3 install --no-cache-dir -r /tmp/requirements.txt

# Copy scripts
COPY scripts/ /opt/scripts/
RUN chmod +x /opt/scripts/*.py

# Copy entrypoint
COPY ci/entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh

# Set working directory
WORKDIR /workspace

# Expose ports for FRR
EXPOSE 179 2601 2605

# Set entrypoint
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["bash"]
