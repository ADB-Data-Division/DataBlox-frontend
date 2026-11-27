# Variables
IMAGE_NAME = datablox-frontend
TAG ?= sha-$(shell git rev-parse HEAD)
REGISTRY = ghcr.io
GITHUB_USERNAME = adb-data-division
FULL_IMAGE_NAME = $(REGISTRY)/$(GITHUB_USERNAME)/$(IMAGE_NAME):$(TAG)

# Build the Docker image
build:
	docker build -t $(IMAGE_NAME):$(TAG) .

# Tag the image for GHCR
tag: build
	docker tag $(IMAGE_NAME):$(TAG) $(FULL_IMAGE_NAME)

# Push the image to GHCR
push: tag
	docker push $(FULL_IMAGE_NAME)

# Clean up local images
clean:
	docker rmi $(IMAGE_NAME):$(TAG) $(FULL_IMAGE_NAME) || true

# All-in-one command to build, tag, and push
all: build tag push

deploy:
	@bash ./ansible/deployments/deploy-app.sh $(TAG)

.PHONY: build tag push clean all
