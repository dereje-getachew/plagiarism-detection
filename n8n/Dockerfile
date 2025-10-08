FROM n8nio/n8n:latest

USER root

# install system Python and libmagic (Debian/Ubuntu based image)
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
      python3 \
      python3-pip \
      libmagic1 \
      ca-certificates && \
    rm -rf /var/lib/apt/lists/*

# install node packages used by Function nodes
RUN npm install -g pdf-parse mammoth --unsafe-perm=true --allow-root

# install Python packages required by "Code in Python (Beta)" node
RUN python3 -m pip install --upgrade pip setuptools && \
    python3 -m pip install PyPDF2 python-magic --no-cache-dir

# switch back to node user
USER node
