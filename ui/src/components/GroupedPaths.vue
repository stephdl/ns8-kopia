<!--
  Copyright (C) 2026 Nethesis S.r.l.
  SPDX-License-Identifier: GPL-3.0-or-later
-->
<template>
  <ul class="grouped-paths">
    <li
      v-for="group in groups"
      :key="group.dir + '|' + group.rest.join('|')"
      class="grouped-path"
    >
      <template v-if="group.rest.length === 1">{{
        group.dir + group.rest[0]
      }}</template>
      <template v-else>
        <span class="group-dir">{{ group.dir }}</span>
        <ul class="group-files">
          <li v-for="rest in group.rest" :key="rest">{{ rest }}</li>
        </ul>
      </template>
    </li>
    <slot />
  </ul>
</template>

<script>
import { groupPaths } from "@/lib/excludes";

export default {
  name: "GroupedPaths",
  props: {
    // Paths relative to the folder
    paths: { type: Array, default: () => [] },
    folder: { type: String, default: "" },
  },
  computed: {
    groups() {
      return groupPaths(this.paths, this.folder);
    },
  },
};
</script>

<style scoped lang="scss">
@import "../styles/carbon-utils";

// A long list scrolls inside, so what follows stays in sight
.grouped-paths {
  margin-top: $spacing-02;
  max-height: 12rem;
  overflow-y: auto;
  color: $text-02;
  font-size: 0.75rem;
  user-select: text;
}

.grouped-path {
  font-family: monospace;
  overflow-wrap: anywhere;
}

.group-dir {
  font-weight: 600;
}

.group-files {
  padding-left: $spacing-05;
}
</style>
