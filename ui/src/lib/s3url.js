// Copyright (C) 2026 Nethesis S.r.l.
// SPDX-License-Identifier: GPL-3.0-or-later

// One field holds the endpoint, the bucket and the prefix, like the S3 form of the cluster
// backup: host[:port]/bucket/prefix, with http:// only for a local server without TLS.
// The configure-module action keeps them as three settings.

const S3_URL =
  /^((?:https?:\/\/)?[A-Za-z0-9.-]+(?::[0-9]{1,5})?)\/([a-z0-9][a-z0-9.-]{1,61}[a-z0-9])(?:\/([A-Za-z0-9._/-]*))?$/;

export const S3_URL_PARTS = ["s3_endpoint", "s3_bucket", "s3_prefix"];

export function splitS3Url(url) {
  const match = S3_URL.exec(url || "");
  if (!match) {
    return null;
  }
  // Kopia treats the prefix as a folder only with the trailing slash
  const prefix = (match[3] || "").replace(/^\/+|\/+$/g, "");
  return {
    s3_endpoint: match[1],
    s3_bucket: match[2],
    s3_prefix: prefix ? prefix + "/" : "",
  };
}

export function joinS3Url(endpoint, bucket, prefix) {
  if (!endpoint || !bucket) {
    return "";
  }
  const folder = prefix.replace(/\/+$/, "");
  return [endpoint.replace(/\/+$/, ""), bucket, folder]
    .filter(Boolean)
    .join("/");
}
