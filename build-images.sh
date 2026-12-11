#!/bin/bash

#
# Copyright (C) 2023 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

# Terminate on error
set -e

# Prepare variables for later use
images=()
# The image will be pushed to GitHub container registry
repobase="${REPOBASE:-ghcr.io/nethserver}"
# Configure the image name
reponame="kopia"
kopia_image="docker.io/kopia/kopia:0.23.1"
# Node.js 25+ no longer ships Corepack, install it from npm
# renovate: datasource=npm packageName=corepack
corepack_version=0.37.0

# Create a new empty container image
container=$(buildah from scratch)

# Reuse existing nodebuilder-kopia container, to speed up builds
if ! buildah containers --format "{{.ContainerName}}" | grep -q nodebuilder-kopia; then
    echo "Pulling NodeJS runtime..."
    buildah from --name nodebuilder-kopia -v "${PWD}:/usr/src:Z" docker.io/library/node:26.14.0-slim
    buildah run nodebuilder-kopia sh -c "npm install -g corepack@${corepack_version} && corepack enable"
fi

# The About page shows the upstream version: take it from the image tag, restore the file on exit
cp ui/public/metadata.json ui/public/metadata.json.orig
trap 'mv -f ui/public/metadata.json.orig ui/public/metadata.json' EXIT
jq --arg v "${kopia_image##*:}" '.upstream_name |= gsub("version set automatically"; $v)' \
    ui/public/metadata.json.orig > ui/public/metadata.json

echo "Build static UI files with node..."
buildah run \
    --workingdir=/usr/src/ui \
    --env="NODE_OPTIONS=--openssl-legacy-provider" \
    nodebuilder-kopia \
    sh -c "yarn install && yarn build"

# Add imageroot directory to the container image
buildah add "${container}" imageroot /imageroot
buildah add "${container}" ui/dist /ui
# The enrollment command downloads the scripts of the tag of a release, or of the commit of any other
# build: a branch moves and is deleted after the merge
if [ "${GITHUB_REF_TYPE:-}" = tag ]; then
    git_ref="${GITHUB_REF_NAME}"
else
    git_ref="${GITHUB_SHA:-$(git rev-parse HEAD 2>/dev/null || true)}"
fi
git_ref_file="$(mktemp)"
printf '%s\n' "${git_ref}" > "${git_ref_file}"
buildah add --chmod 0644 "${container}" "${git_ref_file}" /imageroot/pypkg/git-ref
rm -f "${git_ref_file}"
# The client port is a setting of the module, so no port is taken from the node allocator
buildah config --entrypoint=/ \
    --label="org.nethserver.authorizations=traefik@node:routeadm node:fwadm" \
    --label="org.nethserver.tcp-ports-demand=0" \
    --label="org.nethserver.rootfull=0" \
    --label="org.nethserver.volumes=kopia-repository" \
    --label="org.nethserver.images=${kopia_image}" \
    "${container}"
# Commit the image
buildah commit "${container}" "${repobase}/${reponame}"

# Append the image URL to the images array
images+=("${repobase}/${reponame}")

#
# NOTICE:
#
# It is possible to build and publish multiple images.
#
# 1. create another buildah container
# 2. add things to it and commit it
# 3. append the image url to the images array
#

#
# Setup CI when pushing to Github. 
# Warning! docker::// protocol expects lowercase letters (,,)
if [[ -n "${CI}" ]]; then
    # Set output value for Github Actions
    printf "images=%s\n" "${images[*],,}" >> "${GITHUB_OUTPUT}"
else
    # Just print info for manual push
    printf "Publish the images with:\n\n"
    for image in "${images[@],,}"; do printf "  buildah push %s docker://%s:%s\n" "${image}" "${image}" "${IMAGETAG:-latest}" ; done
    printf "\n"
fi
