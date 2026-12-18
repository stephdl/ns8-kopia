//
// Copyright (C) 2026 Nethesis S.r.l.
// SPDX-License-Identifier: GPL-3.0-or-later
//

// The server escapes gitignore characters of a path with a backslash
export function escapeRule(text) {
  return text
    .replace(/[\\[\]*?]/g, "\\$&")
    .replace(/^[#!]/, "\\$&")
    .replace(/ $/, "\\ ");
}

// The parts of a relative path, without the empty ones the server also drops
export function pathParts(path) {
  return path.split(/[\\/]+/).filter((p) => p);
}

// The rule the server stores for a path exclusion, to match it against the stored list
export function pathRule(path) {
  return "/" + pathParts(path).map(escapeRule).join("/");
}

// The server refuses a path that is empty or goes through . or ..
export function excludablePath(path) {
  const parts = pathParts(path);
  return parts.length > 0 && !parts.some((p) => p === "." || p === "..");
}

// A pattern without gitignore characters matches one exact name, so the UI can match it safely
export function plainName(text) {
  return (
    !!text &&
    text.trim() === text &&
    !/[\\/[\]*?]/.test(text) &&
    !/^[#!]/.test(text)
  );
}

// A path rule skips the path and everything under it, a name skips any part of that name, as in the server
export function pathExcluded(path, rules, names = []) {
  if (!excludablePath(path)) {
    return false;
  }
  const parts = pathParts(path);
  return parts.some(
    (part, i) =>
      names.includes(part) ||
      rules.includes(pathRule(parts.slice(0, i + 1).join("/")))
  );
}

const WINDOWS_FOLDER = [/^[A-Za-z]:\\/, /^\\\\/];

// The separator the machine writes in the paths of this folder
function folderSep(folder) {
  return WINDOWS_FOLDER.some((p) => p.test(folder)) ? "\\" : "/";
}

// One group per top folder, with the parts all its paths share written once
export function groupPaths(paths, folder) {
  const sep = folderSep(folder);
  const prefix = folder.replace(/[\\/]+$/, "") + sep;
  const byTop = new Map();
  for (const path of paths) {
    const parts = pathParts(path);
    const top = parts.length > 1 ? parts[0] : "";
    if (!byTop.has(top)) {
      byTop.set(top, []);
    }
    byTop.get(top).push(parts);
  }
  return [...byTop.values()].map((list) => {
    // Keep the file name out of the shared part, so a single path still shows it
    let shared = list[0].length - 1;
    for (const parts of list.slice(1)) {
      shared = Math.min(shared, parts.length - 1);
      for (let i = 0; i < shared; i++) {
        if (parts[i] !== list[0][i]) {
          shared = i;
          break;
        }
      }
    }
    const dir = list[0].slice(0, shared);
    return {
      dir: prefix + dir.map((p) => p + sep).join(""),
      rest: list.map((parts) => parts.slice(shared).join(sep)),
    };
  });
}
