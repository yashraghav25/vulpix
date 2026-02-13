# Deploying Vulpix to Google Cloud Platform (GCP)

This guide describes how to deploy the Vulpix stack to a single GCP Compute Engine instance (VM).

## Prerequisites

1.  **GCP Project**: A Google Cloud Project with billing enabled.
2.  **Domain**: A domain name (`vulpix.genuitydata.com`) pointing to your VM's external IP.
3.  **Service Account**: A GCP Service Account with `Storage Object Admin` role (or specific bucket permissions) and its JSON key file.

## Step 1: Provision a VM

1.  Go to **Compute Engine** > **VM instances**.
2.  Click **Create Instance**.
3.  **Machine Type**: `e2-standard-4` (4 vCPU, 16 GB memory) or larger recommended for all services.
4.  **Boot Disk**: Ubuntu 22.04 LTS, at least 50GB size.
5.  **Firewall**: Allow HTTP and HTTPS traffic.
6.  Create the instance.

## Step 2: Configure Setup on VM

SSH into your VM and install Docker & Docker Compose:

```bash
# Update and install Docker
sudo apt-get update
sudo apt-get install -y ca-certificates curl gnupg
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg

echo \
  "deb [arch="$(dpkg --print-architecture)" signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu \
  "$(. /etc/os-release && echo "$VERSION_CODENAME")" stable" | \
  sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

# Verify installation
sudo docker run hello-world
```

## Step 3: Deployment

1.  **Clone/Copy Code**: Clone your repository or copy the project files to the VM (e.g., `~/vulpix`).
2.  **Secrets setup**:
    *   Create a `secrets` directory in project root: `mkdir secrets`
    *   Place your Google Service Account JSON key as `secrets/gcs-key.json`.
    *   Create a `.env` file with your production keys:
        ```env
        OPENAI_API_KEY=your_key_here
        GEMINI_API_KEY=your_key_here
        GENUITY_LICENSE_KEY=your_key_here
        GCS_BUCKET=genuity-vulpix-prod  # Your production bucket name
        ```

3.  **Build Base Image**:
    The services depend on a shared base image that must be built locally first:
    ```bash
    sudo docker build -t vulpix/python-genuity-runtime:latest ./docker/python-genuity-runtime
    ```

4.  **Run with Production Config**:

    ```bash
    sudo docker compose -f docker-compose.prod.yml up -d --build
    ```

## Step 4: Verification

1.  Wait for services to become healthy (`sudo docker compose -f docker-compose.prod.yml ps`).
2.  Visit `https://vulpix.genuitydata.com`.
3.  Caddy should automatically acquire a valid SSL certificate.
4.  Test logging in and uploading a file (check that it appears in your real GCS bucket).

## Troubleshooting

-   **Logs**: `sudo docker compose -f docker-compose.prod.yml logs -f vulpix-backend`
-   **Caddy Logs**: `sudo docker compose -f docker-compose.prod.yml logs -f caddy`
-   **SSL Issues**: Ensure port 80/443 are open and DNS is fully propagated.
