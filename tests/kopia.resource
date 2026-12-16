*** Variables ***
${KOPIA_IMAGE}    docker.io/kopia/kopia:0.23.1
# The node is its own client: a kopia container with the home of the enrolled machine
${CLIENT}    podman run --rm --network=host --add-host kopia.test.example.org:127.0.0.1 -e HOME=/home/u -e KOPIA_CONFIG_PATH=/home/u/.config/kopia/repository.config -e KOPIA_PERSIST_CREDENTIALS_ON_CONNECT=true -v /root/kopia-ci-home:/home/u:Z
# The S3 instance runs against a RustFS server on the node, kept until 90__uninstall for the restore suite
${S3_HOST}    kopia-s3.test.example.org
${RUSTFS}    podman run -d --replace --name ci-rustfs -p 19000:9000 -e RUSTFS_ACCESS_KEY=ciaccess -e RUSTFS_SECRET_KEY=cisecret123 docker.io/rustfs/rustfs:latest
${AWS}    podman run --rm --network=host -e AWS_ACCESS_KEY_ID=ciaccess -e AWS_SECRET_ACCESS_KEY=cisecret123 -e AWS_DEFAULT_REGION=us-east-1 docker.io/amazon/aws-cli --endpoint-url http://127.0.0.1:19000
${CLIENT_S3}    podman run --rm --network=host --add-host ${S3_HOST}:127.0.0.1 -e HOME=/home/u -e KOPIA_CONFIG_PATH=/home/u/.config/kopia/repository.config -e KOPIA_PERSIST_CREDENTIALS_ON_CONNECT=true -v /root/kopia-s3-home:/home/u:Z
